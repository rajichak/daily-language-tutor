"""Meko-backed, checkpointed tutor workflow. Checkpoints contain no API keys."""
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import time
import uuid
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from meko_service import checked_result, handle_windows_pipe_shutdown, result_text
from tutor_agents import Assessment, AssessmentAgent, LessonPlannerAgent, LearningAgent, item_key

JOB_DIR = Path(__file__).resolve().parent / '.tutor-data' / 'workflows'
AGENT = 'language-tutor'


def write_job(job):
    JOB_DIR.mkdir(parents=True, exist_ok=True)
    path = JOB_DIR / (str(uuid.UUID(job['id'])) + '.json')
    temp = path.with_suffix('.' + uuid.uuid4().hex + '.tmp')
    temp.write_text(json.dumps(job, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)


def read_job(job_id):
    return json.loads((JOB_DIR / (str(uuid.UUID(job_id)) + '.json')).read_text(encoding='utf-8'))


def list_jobs():
    if not JOB_DIR.exists():
        return []
    return [json.loads(path.read_text(encoding='utf-8')) for path in JOB_DIR.glob('*.json')]


def create_job(rows, history, answers, target, lesson, direction, scope, review):
    job = {'id': str(uuid.uuid4()), 'lesson': lesson, 'direction': direction,
           'scope': scope, 'rows': [list(row[:3]) for row in rows],
           'history': list(history), 'answers': list(answers), 'target': target,
           'review': review, 'next': 'retrieve', 'conversation_id': None, 'checkpoint': None}
    write_job(job)
    return job['id']


@asynccontextmanager
async def connect(pack_override=None):
    handle_windows_pipe_shutdown()
    key = os.getenv('MEKO_API_KEY', '').strip()
    pack = pack_override or os.getenv('MEKO_DATAPACK_ID', '').strip()
    if not key or not pack:
        raise RuntimeError('Meko configuration is missing.')
    url = os.getenv('MEKO_MCP_URL', 'https://mcp.mekodata.ai/mcp')
    async with streamablehttp_client(url, headers={'Authorization': 'Bearer ' + key,
                                                 'User-Agent': 'language-tutor/1.0'}) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            async def call(tool, **args):
                result = checked_result(await session.call_tool(tool, args))
                raw = result_text(result)
                try:
                    return json.loads(raw)
                except ValueError:
                    return raw
            yield call, pack


def checkpoint_bytes(job):
    return json.dumps(job, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


async def checkpoint(call, pack, job):
    # The pointer is kept locally. The state itself is retrieved from Meko on resume.
    snapshot = dict(job, checkpoint=None)
    content = checkpoint_bytes(snapshot)
    digest = hashlib.sha256(content).hexdigest()
    await call('artifact_put', agent_id=AGENT, datapack_id=pack,
               conversation_id=job['conversation_id'], filename=f"checkpoint-{job['id']}-{job['next']}.json",
               content_type='application/json', content_base64=base64.b64encode(content).decode())
    job['checkpoint'] = digest
    write_job(job)


async def restore(call, pack, local):
    result = await call('artifact_get', agent_id=AGENT, datapack_id=pack,
                        conversation_id=local['conversation_id'], content_hash=local['checkpoint'])
    content = base64.b64decode(result['content_base64'], validate=True)
    if hashlib.sha256(content).hexdigest() != local['checkpoint']:
        raise RuntimeError('Checkpoint integrity check failed.')
    job = json.loads(content)
    if job['id'] != local['id'] or job['conversation_id'] != local['conversation_id']:
        raise RuntimeError('Checkpoint does not match this workflow.')
    job['checkpoint'] = local['checkpoint']
    return job


def replay_snapshot(job):
    """Recompute the completed decisions without changing Meko or learner memory."""
    if not all(key in job for key in ('planned', 'assessment', 'active')):
        raise ValueError('Resume this workflow before replaying its decisions.')
    assessment = AssessmentAgent().assess(job['planned'], job['answers'], job['target'])
    active = LearningAgent().update(job['history'], job['planned'], job['answers'], job['target'])
    actual = {'score': assessment.score, 'total': assessment.total, 'missed': assessment.missed}
    return {'assessment_matches': actual == job['assessment'],
            'learning_matches': active == job['active'], 'score': assessment.score,
            'total': assessment.total, 'active': active}


async def replay_job(job_id, connector=connect):
    local = read_job(job_id)
    if not local.get('checkpoint'):
        raise ValueError('No Meko checkpoint is available yet.')
    async with connector() as (call, pack):
        return replay_snapshot(await restore(call, pack, local))


def replay_workflow(job_id):
    return asyncio.run(asyncio.wait_for(replay_job(job_id), timeout=90))


async def log_step(call, pack, job, stage, inputs, output, reason, started, tools):
    elapsed = round((time.perf_counter() - started) * 1000, 2)
    await call('conversation_add_message', agent_id=AGENT, datapack_id=pack,
               conversation_id=job['conversation_id'],
               input=json.dumps(inputs, ensure_ascii=False),
               output=json.dumps(output, ensure_ascii=False), reasoning=reason,
               plan=[f'Run {stage} agent', 'Record the result and checkpoint'],
               metadata=json.dumps({'workflow_id': job['id'], 'agent': stage,
                                    'tools': tools, 'elapsed_ms': elapsed}),
               seed=str(uuid.uuid5(uuid.UUID(job['id']), stage)))


async def execute_job(job_id, connector=connect, stop_after=None):
    local = read_job(job_id)
    async with connector() as (call, pack):
        if local.get('checkpoint'):
            job = await restore(call, pack, local)
        else:
            job = local
        if not job.get('conversation_id'):
            created = await call('conversation_create', agent_id=AGENT, datapack_id=pack,
                                 session_id=job['id'], run_id=job['id'],
                                 title='Language Tutor · ' + job['lesson'],
                                 metadata=json.dumps({'workflow_id': job['id'], 'scope': job['scope']}))
            # conversation_id_from expects an MCP result, while call returns parsed content.
            job['conversation_id'] = str(uuid.UUID(created.get('id') or created.get('conversation_id')))
            write_job(job)
            await checkpoint(call, pack, job)

        while job['next'] != 'done':
            stage = job['next']
            started = time.perf_counter()
            if stage == 'retrieve':
                found = await call('memory_search', agent_id=AGENT, datapack_id=pack,
                                   conversation_id=job['conversation_id'], limit=50,
                                   query='Language tutor learning record v1 scope=' + job['scope'])
                recalled = LearningAgent().recall(json.dumps(found), job['scope'])
                inputs = {'scope': job['scope']}
                output = {'matches_snapshot': recalled == job['history'], 'history_used': job['history']}
                reason = 'Retrieved Meko history and retained the snapshot used to display this quiz.'
                following, tools = 'planner', ['memory_search']
            elif stage == 'planner':
                planned = (LessonPlannerAgent().plan(job['rows'], job['history'])
                           if job['review'] else job['rows'])
                job['planned'] = planned
                output = [item_key(row) for row in planned]
                inputs = {'history': job['history'], 'review': job['review'], 'lesson': job['lesson']}
                reason = 'Prioritised prior mistakes.' if job['review'] else 'Selected items in lesson order.'
                following, tools = 'assessment', []
            elif stage == 'assessment':
                assessment = AssessmentAgent().assess(job['planned'], job['answers'], job['target'])
                job['assessment'] = {'score': assessment.score, 'total': assessment.total, 'missed': assessment.missed}
                output = job['assessment']
                inputs = {'answers': job['answers'], 'target_column': job['target']}
                reason = 'Compared each answer with its lesson translation.'
                following, tools = 'learning', []
            elif stage == 'learning':
                job['active'] = LearningAgent().update(job['history'], job['planned'], job['answers'], job['target'])
                output = {'active': job['active']}
                inputs = {'previous_mistakes': job['history'], 'missed': job['assessment']['missed']}
                reason = 'Added incorrect items and cleared correct retries.'
                following, tools = 'save', []
            elif stage == 'save':
                # Search for the unique marker before retrying an uncertain write.
                args = {'agent_id': AGENT, 'datapack_id': pack, 'conversation_id': job['conversation_id']}
                marker = 'Tutor workflow ' + job['id']
                found = await call('memory_search', **args, query=marker, limit=50)
                tools = ['memory_search']
                if marker not in json.dumps(found):
                    assessment = Assessment(**job['assessment'])
                    record = LearningAgent().record(job['scope'], job['active'], assessment, job['rows'])
                    await call('memory_add', **args, run_id=job['id'], text=marker + ' ' + record)
                    tools.append('memory_add')
                output = {'saved': True}
                inputs = {'scope': job['scope'], 'active': job['active']}
                reason = 'Checked for an existing workflow memory and saved the learning result.'
                following = 'done'
            else:
                raise RuntimeError('Unknown checkpoint stage.')
            await log_step(call, pack, job, stage, inputs, output, reason, started, tools)
            job['next'] = following
            await checkpoint(call, pack, job)
            if stop_after == stage:
                return job
        return job


def run_job(job_id):
    return asyncio.run(asyncio.wait_for(execute_job(job_id), timeout=180))

"""Generate and verify 12 synthetic Meko workflows in the dedicated demo pack.

Re-running resumes the same batch. No learner data or private datapack is used.
"""
import asyncio
import base64
import hashlib
import json
from pathlib import Path
import uuid

from dotenv import dotenv_values
import traced_workflow as workflow
from tutor_agents import LessonPlannerAgent, item_key

ROOT = Path(__file__).resolve().parent
DIRECTORY = ROOT / '.tutor-data' / 'demo-trace-batch'
MANIFEST = DIRECTORY / 'manifest.json'
STAGES = {'retrieve', 'planner', 'assessment', 'learning', 'save'}


def write_json(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def prepare():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    workflow.JOB_DIR = DIRECTORY / 'workflows'
    lessons = json.loads((ROOT / 'public-review-site/dist/lessons.json').read_text(encoding='utf-8'))
    manifest = (json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.exists()
                else {'batch_id': str(uuid.uuid4()), 'jobs': []})
    batch_id = manifest['batch_id']
    for i, lesson in enumerate(lessons[:12]):
        if i < len(manifest['jobs']):
            continue
        source, target = [(0, 1), (0, 2), (2, 1), (1, 2)][i % 4]
        rows = [row[:3] for row in lesson['words'][:6]]
        if len(rows) < 2:
            raise ValueError('Each synthetic lesson needs at least two items.')
        review = bool(i % 2)
        history = [item_key(rows[-1])] if review else []
        planned = LessonPlannerAgent().plan(rows, history) if review else rows
        answers = [row[target] for row in planned]
        # Rotate mistakes to exercise different learning outcomes.
        wrong_index = i % len(planned)
        answers[wrong_index] = next(row[target] for row in planned if row[target] != answers[wrong_index])
        names = ['English → Tamil', 'English → Telugu', 'Telugu → Tamil', 'Tamil → Telugu']
        job_id = workflow.create_job(rows, history, answers, target, lesson['name'], names[i % 4],
                                     f'synthetic-trace-{batch_id}-{i:02}', review)
        manifest['jobs'].append({'id': job_id, 'lesson': lesson['name']})
        write_json(MANIFEST, manifest)
    return manifest


async def verify(job_id, connector):
    job = workflow.read_job(job_id)
    if job['next'] != 'done':
        job = await workflow.execute_job(job_id, connector)
    replay = await workflow.replay_job(job_id, connector)
    if not replay['assessment_matches'] or not replay['learning_matches']:
        raise RuntimeError('Replay mismatch.')
    async with connector() as (call, pack):
        for attempt in range(6):
            conversation = await call('conversation_get', agent_id=workflow.AGENT, datapack_id=pack,
                                      conversation_id=job['conversation_id'], include_messages=True)
            messages = conversation.get('messages', [])
            stages = {m.get('metadata', {}).get('agent') for m in messages
                      if isinstance(m.get('metadata'), dict) and m.get('reasoning')
                      and m.get('input') is not None and m.get('output') is not None}
            if STAGES <= stages:
                return {'workflow_id': job_id, 'conversation_id': job['conversation_id'],
                        'checkpoint_hash': job['checkpoint'], 'lesson': job['lesson'],
                        'direction': job['direction'], 'replay': replay, 'messages': messages}
            await asyncio.sleep(2 ** attempt)
    raise RuntimeError('Meko conversation messages are incomplete.')


async def main():
    config = dotenv_values(ROOT / '.env.public-demo')
    pack = config.get('MEKO_DEMO_DATAPACK_ID')
    if not pack:
        raise RuntimeError('Dedicated demo datapack is not configured.')
    connector = lambda: workflow.connect(pack_override=pack)
    manifest = prepare()
    if len(manifest['jobs']) != 12:
        raise RuntimeError('Batch preparation is incomplete. Inspect the local manifest.')
    semaphore = asyncio.Semaphore(2)
    results = {}

    async def run(entry):
        async with semaphore:
            for attempt in range(3):
                try:
                    result = await verify(entry['id'], connector)
                    results[entry['id']] = result
                    print('Verified', entry['lesson'], flush=True)
                    return
                except Exception as exc:
                    print('Retry', entry['lesson'], type(exc).__name__, flush=True)
                    await asyncio.sleep(5 * (attempt + 1))
            print('Pending', entry['lesson'], flush=True)

    await asyncio.gather(*(run(entry) for entry in manifest['jobs']))
    if len(results) != 12:
        raise RuntimeError(f'{len(results)}/12 verified. Run again to resume.')
    ordered = [results[entry['id']] for entry in manifest['jobs']]
    write_json(DIRECTORY / 'verified-traces.json', ordered)
    lines = ['# Language Tutor — verified Meko decision traces', '',
             '12 synthetic workflows. Each conversation contains retrieval, planning,',
             'assessment, learning and save turns. Checkpoints were retrieved and replayed.', '']
    for trace in ordered:
        lines += [f"## {trace['lesson']} · {trace['direction']}", '',
                  f"Conversation: {trace['conversation_id']}",
                  f"Checkpoint SHA-256: {trace['checkpoint_hash']}",
                  f"Score: {trace['replay']['score']}/{trace['replay']['total']}", '']
        for message in trace['messages']:
            meta = message.get('metadata') or {}
            lines.append(f"- **{meta.get('agent', 'step')}** — {message.get('reasoning', '')} "
                         f"({meta.get('elapsed_ms', 0)} ms)")
        lines.append('')
    report = '\n'.join(lines)
    (DIRECTORY / 'audit-report.md').write_text(report, encoding='utf-8')
    # Publish the generated evidence as immutable artifacts in the synthetic pack.
    cid = ordered[0]['conversation_id']
    async with connector() as (call, actual_pack):
        for filename, mime in [('verified-traces.json', 'application/json'), ('audit-report.md', 'text/markdown')]:
            content = (DIRECTORY / filename).read_bytes()
            await call('artifact_put', agent_id=workflow.AGENT, datapack_id=actual_pack,
                       conversation_id=cid, filename=filename, content_type=mime,
                       content_base64=base64.b64encode(content).decode())
            print('Saved', filename, hashlib.sha256(content).hexdigest(), flush=True)
    print('All 12 Meko conversations and replay checkpoints verified.', flush=True)


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as exc:
        print('Batch stopped:', type(exc).__name__, str(exc) if type(exc) is RuntimeError else '', flush=True)
        raise SystemExit(1)

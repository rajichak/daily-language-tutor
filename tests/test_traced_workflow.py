import asyncio
import base64
from contextlib import asynccontextmanager
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

import traced_workflow as workflow


class WorkflowTest(unittest.TestCase):
    def test_checkpoint_resume_and_read_only_replay(self):
        artifacts, messages, memories = {}, {}, []

        async def call(tool, **args):
            if tool == 'conversation_create':
                return {'id': str(uuid.uuid4())}
            if tool == 'artifact_put':
                data = base64.b64decode(args['content_base64'])
                artifacts[hashlib.sha256(data).hexdigest()] = data
                return {}
            if tool == 'artifact_get':
                return {'content_base64': base64.b64encode(artifacts[args['content_hash']]).decode()}
            if tool == 'conversation_add_message':
                messages[args['seed']] = args
                return {}
            if tool == 'memory_search':
                return {'results': [{'memory': m} for m in memories if args['query'] in m]}
            if tool == 'memory_add':
                memories.append(args['text'])
                return {}
            raise AssertionError(tool)

        @asynccontextmanager
        async def connector():
            yield call, 'test-pack'

        async def scenario():
            job = workflow.create_job([('Hello', 'வணக்கம்', 'నమస్కారం'),
                                       ('Thanks', 'நன்றி', 'ధన్యవాదాలు')],
                                      [], ['நன்றி', 'நன்றி'], 1, 'Greetings', 'English → Tamil', 'scope', False)
            paused = await workflow.execute_job(job, connector, stop_after='assessment')
            self.assertEqual(paused['next'], 'learning')
            done = await workflow.execute_job(job, connector)
            self.assertEqual(done['next'], 'done')
            self.assertEqual(len(messages), 5)
            self.assertEqual(len(memories), 1)
            replay = await workflow.replay_job(job, connector)
            self.assertTrue(replay['assessment_matches'] and replay['learning_matches'])
            self.assertEqual(replay['score'], 1)
            await workflow.execute_job(job, connector)
            self.assertEqual(len(memories), 1)
            artifacts[done['checkpoint']] = b'corrupted'
            with self.assertRaisesRegex(RuntimeError, 'integrity'):
                await workflow.replay_job(job, connector)

        with tempfile.TemporaryDirectory() as directory, patch.object(workflow, 'JOB_DIR', Path(directory)):
            asyncio.run(scenario())

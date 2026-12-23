"""Explicit live test using synthetic data in the dedicated public-demo datapack."""
import asyncio
import json
from pathlib import Path

from dotenv import dotenv_values, set_key
from traced_workflow import AGENT, connect, create_job, execute_job, replay_job


async def main():
    config = Path(__file__).with_name('.env.public-demo')
    pack = dotenv_values(config).get('MEKO_DEMO_DATAPACK_ID')
    if not pack:
        raise RuntimeError('Dedicated synthetic demo datapack is not configured.')
    connector = lambda: connect(pack_override=pack)
    rows = [('Good morning', 'காலை வணக்கம்', 'శుభోదయం'),
            ('Thank you', 'நன்றி', 'ధన్యవాదాలు')]
    job_id = create_job(rows, [], ['காலை வணக்கம்', 'காலை వணக்கம்'], 1,
                        'Synthetic replay demo', 'English → Tamil', 'synthetic-replay-demo', False)
    paused = await execute_job(job_id, connector, stop_after='assessment')
    assert paused['next'] == 'learning'
    paused_hash = paused['checkpoint']
    finished = await execute_job(job_id, connector)
    assert finished['next'] == 'done'
    replay = await replay_job(job_id, connector)
    assert replay['assessment_matches'] and replay['learning_matches'] and replay['score'] == 1
    async with connector() as (call, actual_pack):
        conversation = await call('conversation_get', agent_id=AGENT, datapack_id=actual_pack,
                                  conversation_id=finished['conversation_id'], include_messages=True)
    text = json.dumps(conversation)
    assert 'Compared each answer' in text and 'Prioritised' not in text
    set_key(str(config), 'MEKO_DEMO_REPLAY_HASH', paused_hash)
    set_key(str(config), 'MEKO_DEMO_REPLAY_CONVERSATION_ID', finished['conversation_id'])
    print('Live Meko checkpoint, resume, conversation trace and replay verified.')


if __name__ == '__main__':
    try:
        asyncio.run(asyncio.wait_for(main(), timeout=240))
    except Exception as exc:
        print('Live verification failed:', type(exc).__name__, str(exc)[:200] if type(exc) is RuntimeError else '')
        raise SystemExit(1)

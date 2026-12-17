"""Optional live check. Creates a clearly labelled synthetic Meko record."""
import asyncio
import json
import os
import uuid

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from meko_service import checked_result, conversation_id_from, result_text
from tutor_agents import Assessment, LearningAgent, scope_key


async def main():
    key = os.environ.get('MEKO_API_KEY', '')
    pack = os.environ.get('MEKO_DATAPACK_ID', '')
    url = os.environ.get('MEKO_MCP_URL', 'https://mcp.mekodata.ai/mcp')
    if not key or not pack:
        print('Meko configuration missing.')
        return
    unique = str(uuid.uuid4())
    scope = scope_key('synthetic-test-' + unique, 'test', 'test', 'test')
    agent = LearningAgent()
    record = agent.record(scope, ['synthetic-item'], Assessment(0, 1, ['synthetic-item']),
                          [('Synthetic test', 'Test Tamil', 'Test Telugu')])
    async with streamablehttp_client(url, headers={'Authorization': 'Bearer ' + key}) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            created = checked_result(await session.call_tool('conversation_create', {
                'agent_id': 'language-tutor', 'datapack_id': pack,
                'session_id': unique, 'title': 'Synthetic tutor integration check'}))
            cid = conversation_id_from(created)
            args = {'agent_id': 'language-tutor', 'datapack_id': pack, 'conversation_id': cid}
            checked_result(await session.call_tool('memory_add', {**args, 'text': record}))
            print('Synthetic memory submitted.', flush=True)
            for attempt in range(3):
                await asyncio.sleep(3)
                result = checked_result(await session.call_tool('memory_search', {
                    **args, 'query': f'Language tutor learning record v1 scope={scope}', 'limit': 50}))
                raw = result_text(result)
                if agent.recall(raw, scope) == ['synthetic-item']:
                    print('Synthetic memory recalled successfully.', flush=True)
                    break
            else:
                print('Synthetic memory was not recalled in time.', flush=True)


if __name__ == '__main__':
    try:
        asyncio.run(asyncio.wait_for(main(), timeout=75))
    except Exception as exc:
        print('Live check failed:', type(exc).__name__)

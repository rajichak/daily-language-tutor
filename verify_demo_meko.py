import asyncio
import json
import os
from dotenv import dotenv_values
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from meko_service import checked_result, result_text


async def main():
    cfg = dotenv_values('.env.public-demo')
    async with streamablehttp_client(os.getenv('MEKO_MCP_URL', 'https://mcp.mekodata.ai/mcp'),
            headers={'Authorization': 'Bearer ' + os.environ['MEKO_API_KEY']}) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = checked_result(await session.call_tool('artifact_get', {
                'agent_id': 'language-tutor-public-demo',
                'datapack_id': cfg['MEKO_DEMO_DATAPACK_ID'],
                'conversation_id': cfg['MEKO_DEMO_CONVERSATION_ID'],
                'content_hash': cfg['MEKO_DEMO_REPORT_HASH']}))
            try:
                payload = json.loads(result_text(result))
                print('Artifact retrieved. Response fields:', list(payload) if isinstance(payload, dict) else type(payload).__name__)
            except ValueError:
                print('Artifact retrieved as text. Length:', len(result_text(result)))


if __name__ == '__main__':
    asyncio.run(asyncio.wait_for(main(), 60))

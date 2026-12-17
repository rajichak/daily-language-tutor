import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from meko_service import result_text


async def main():
    key = os.environ['MEKO_API_KEY']
    url = os.getenv('MEKO_MCP_URL', 'https://mcp.mekodata.ai/mcp')
    async with streamablehttp_client(url, headers={'Authorization': 'Bearer ' + key}) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            print('Relevant tools:', [t.name for t in result.tools if t.name.startswith(('datapack_', 'artifact_', 'conversation_'))])


if __name__ == '__main__':
    asyncio.run(asyncio.wait_for(main(), 45))

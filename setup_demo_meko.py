"""Provision a dedicated synthetic-only Meko demo. Run explicitly once."""
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import uuid

from dotenv import dotenv_values, set_key
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from meko_service import checked_result, conversation_id_from

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / '.env.public-demo'


def find_id(result):
    def walk(value):
        if isinstance(value, dict):
            for key in ('datapack_id', 'id'):
                if isinstance(value.get(key), str):
                    try:
                        return str(uuid.UUID(value[key]))
                    except ValueError:
                        pass
            for child in value.values():
                found = walk(child)
                if found:
                    return found
    for item in result.content:
        try:
            found = walk(json.loads(item.text))
            if found:
                return found
        except (AttributeError, ValueError):
            pass
    raise RuntimeError('Meko did not return an ID.')


async def main():
    key = os.environ['MEKO_API_KEY']
    url = os.getenv('MEKO_MCP_URL', 'https://mcp.mekodata.ai/mcp')
    config = dotenv_values(CONFIG) if CONFIG.exists() else {}
    async with streamablehttp_client(url, headers={'Authorization': 'Bearer ' + key}) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            pack = config.get('MEKO_DEMO_DATAPACK_ID')
            if not pack:
                bootstrap = config.get('MEKO_DEMO_BOOTSTRAP_ID')
                if not bootstrap:
                    result = checked_result(await session.call_tool('conversation_create', {
                        'agent_id': 'language-tutor', 'datapack_id': os.environ['MEKO_DATAPACK_ID'],
                        'session_id': str(uuid.uuid4()), 'title': 'Public demo setup'}))
                    bootstrap = conversation_id_from(result)
                    CONFIG.touch(exist_ok=True)
                    set_key(str(CONFIG), 'MEKO_DEMO_BOOTSTRAP_ID', bootstrap)
                result = checked_result(await session.call_tool('datapack_create', {
                    'name': 'Language Tutor Public Demo ' + uuid.uuid4().hex[:8],
                    'conversation_id': bootstrap,
                    'description': 'Synthetic public language tutor audit examples only.'}))
                pack = find_id(result)
                CONFIG.touch(exist_ok=True)
                set_key(str(CONFIG), 'MEKO_DEMO_DATAPACK_ID', pack)
            cid = config.get('MEKO_DEMO_CONVERSATION_ID')
            if not cid:
                result = checked_result(await session.call_tool('conversation_create', {
                    'agent_id': 'language-tutor-public-demo', 'datapack_id': pack,
                    'session_id': str(uuid.uuid4()), 'title': 'Public synthetic tutor audit'}))
                cid = conversation_id_from(result)
                set_key(str(CONFIG), 'MEKO_DEMO_CONVERSATION_ID', cid)
            args = {'agent_id': 'language-tutor-public-demo', 'datapack_id': pack, 'conversation_id': cid}
            for filename, content_type, variable in (
                ('decision-audit.md', 'text/markdown', 'MEKO_DEMO_REPORT_HASH'),
                ('decision-examples.json', 'application/json', 'MEKO_DEMO_TRACE_HASH')):
                content = (ROOT / 'public-review-site' / 'dist' / filename).read_bytes()
                digest = hashlib.sha256(content).hexdigest()
                if config.get(variable) != digest:
                    checked_result(await session.call_tool('artifact_put', {**args, 'filename': filename,
                        'content_type': content_type, 'content_base64': base64.b64encode(content).decode()}))
                    set_key(str(CONFIG), variable, digest)
            print('Synthetic demo datapack and artifacts are ready.')


if __name__ == '__main__':
    asyncio.run(asyncio.wait_for(main(), 120))

"""Shared Meko connection and result display for the tutor apps."""
import asyncio
import base64
import json
import os
import re
import sys
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv(Path(__file__).with_name('.env'), override=True)


def handle_windows_pipe_shutdown():
    """Ignore only Windows' peer-reset warning during pipe transport cleanup."""
    if sys.platform != 'win32':
        return
    loop = asyncio.get_running_loop()
    previous = loop.get_exception_handler()

    def handler(event_loop, context):
        error = context.get('exception')
        callback = getattr(context.get('handle'), '_callback', None)
        if (isinstance(error, ConnectionResetError)
                and getattr(error, 'winerror', None) == 10054
                and getattr(callback, '__name__', '') == '_call_connection_lost'):
            return
        if previous:
            previous(event_loop, context)
        else:
            event_loop.default_exception_handler(context)

    loop.set_exception_handler(handler)


def result_text(result):
    return '\n'.join(item.text for item in result.content if getattr(item, 'text', None))


def checked_result(result):
    if getattr(result, 'isError', False) or getattr(result, 'is_error', False):
        raise RuntimeError('Meko rejected the request. Check your key and datapack ID.')
    for item in result.content:
        try:
            payload = json.loads(getattr(item, 'text', ''))
        except (TypeError, ValueError):
            continue
        if isinstance(payload, dict) and payload.get('error'):
            raise RuntimeError('Meko returned an error. Check the connection and datapack access.')
    return result


def conversation_id_from(result):
    """Read the conversation ID from Meko's structured or text response."""
    payloads = [getattr(result, 'structuredContent', None)]
    for item in result.content:
        try:
            payloads.append(json.loads(item.text))
        except (AttributeError, TypeError, ValueError):
            pass

    def find_id(value):
        if isinstance(value, dict):
            for key in ('conversation_id', 'conversationId', 'id'):
                candidate = value.get(key)
                if isinstance(candidate, str):
                    try:
                        return str(uuid.UUID(candidate))
                    except ValueError:
                        pass
            for child in value.values():
                found = find_id(child)
                if found:
                    return found
        return None

    for payload in payloads:
        found = find_id(payload)
        if found:
            return found
    raise RuntimeError('Meko did not return a conversation ID.')


async def meko_action(action, text, conversation_id, session_id):
    handle_windows_pipe_shutdown()
    key = os.getenv('MEKO_API_KEY', '').strip()
    datapack = os.getenv('MEKO_DATAPACK_ID', '').strip()
    url = os.getenv('MEKO_MCP_URL', 'https://mcp.mekodata.ai/mcp').strip()
    if not key or not datapack:
        raise RuntimeError('Set MEKO_API_KEY and MEKO_DATAPACK_ID in .env first.')
    try:
        uuid.UUID(datapack)
    except ValueError as exc:
        raise RuntimeError('MEKO_DATAPACK_ID must be a UUID.') from exc
    headers = {'Authorization': f'Bearer {key}', 'User-Agent': 'language-tutor/1.0'}
    async with streamablehttp_client(url, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            if not conversation_id:
                created = checked_result(await session.call_tool('conversation_create', {
                    'agent_id': 'language-tutor', 'datapack_id': datapack,
                    'session_id': session_id, 'title': 'Language tutor',
                }))
                conversation_id = conversation_id_from(created)
            args = {'agent_id': 'language-tutor', 'datapack_id': datapack,
                    'conversation_id': conversation_id}
            if action in ('artifact', 'artifact_json'):
                tool = 'artifact_put'
                args.update({
                    'filename': 'language-tutor-audit.json' if action == 'artifact_json' else 'language-tutor-audit.md',
                    'content_type': 'application/json' if action == 'artifact_json' else 'text/markdown',
                    'content_base64': base64.b64encode(text.encode('utf-8')).decode('ascii'),
                })
            elif action == 'save':
                args['text'] = text
                tool = 'memory_add'
            else:
                args['query'] = text
                tool = 'knowledgebase_search' if action == 'knowledge' else 'memory_search'
                if action == 'memory':
                    args['limit'] = 50
            result = checked_result(await session.call_tool(tool, args))
            return conversation_id, result_text(result)


def call_meko(action, text):
    try:
        with st.spinner('Connecting to Meko…'):
            cid, result = asyncio.run(asyncio.wait_for(meko_action(action, text,
                st.session_state.get('meko_conversation_id'), st.session_state.meko_session_id), timeout=75))
        st.session_state.meko_conversation_id = cid
        return result
    except Exception as exc:
        # Do not display request headers or API keys in error messages.
        message = str(exc).replace(os.getenv('MEKO_API_KEY', '') or '\0', '[redacted]')
        st.error(f'Meko request failed. Check your .env, internet connection and datapack access. {message[:250]}')
        return None


def show_knowledge_results(raw, language, lesson):
    """Show lesson passages without the search engine's internal fields."""
    try:
        payload = json.loads(raw)
        if isinstance(payload, dict) and isinstance(payload.get('data'), dict):
            payload = payload['data']
        results = payload.get('results', []) if isinstance(payload, dict) else payload
        if not isinstance(results, list):
            raise ValueError('Unexpected search response')
    except (TypeError, ValueError):
        st.warning('Meko returned an unrecognized search response.')
        return

    passages = []
    for item in results:
        if not isinstance(item, dict) or not isinstance(item.get('chunk_text'), str):
            continue
        heading, _, body = item['chunk_text'].partition('\n\n')
        passages.append((heading, body or heading))
    if not passages:
        st.info('No matching lessons found in Meko.')
        return

    language_matches = [p for p in passages if language.lower() in p[0].lower()]
    if language_matches:
        passages = language_matches
    lesson_matches = [p for p in passages if lesson.lower() in p[0].lower()]
    if lesson_matches:
        passages = lesson_matches
    st.caption(f'Showing {len(passages)} matching passage(s)')
    for index, (heading, body) in enumerate(passages):
        title = heading.rsplit(' > ', 1)[-1].removeprefix('Section: ')
        with st.expander(title, expanded=(index == 0)):
            # Some indexed documents join adjacent lines after a pronunciation.
            body = re.sub(r'(?<=\))(?=[A-Za-z0-9])', '\n', body)
            for line in body.splitlines():
                if line.strip():
                    st.write(line.strip())



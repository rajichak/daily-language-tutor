"""Create seekable recordings for the public lesson cards."""
import asyncio
import hashlib
import json
import unicodedata
from pathlib import Path

import edge_tts

DIST = Path(__file__).resolve().parent / 'dist'
VOICES = ('en-IN-NeerjaNeural', 'ta-IN-PallaviNeural', 'te-IN-ShrutiNeural')


def normalized(text):
    return ''.join(c.casefold() for c in text if unicodedata.category(c)[0] in 'LMN')


async def main():
    lessons = json.loads((DIST / 'lessons.json').read_text(encoding='utf-8'))
    rows = [row for topic in lessons for row in topic['words'] + topic['sentences']]
    out = DIST / 'audio-batches'
    out.mkdir(exist_ok=True)
    semaphore = asyncio.Semaphore(6)

    async def batch(texts, voice):
        digest = hashlib.sha256((voice + repr(texts)).encode()).hexdigest()[:24]
        filename = digest + '.mp3'
        meta = out / (digest + '.json')
        audio = out / filename
        if meta.exists() and audio.exists():
            return json.loads(meta.read_text(encoding='utf-8'))
        spoken = [t if t[-1:] in '.!?।' else t + '.' for t in texts]
        for attempt in range(2):
            try:
                async with semaphore:
                    stream = edge_tts.Communicate(' '.join(spoken), voice,
                        rate='-10%', boundary='SentenceBoundary',
                        connect_timeout=10, receive_timeout=20)
                    data, events = bytearray(), []
                    async for item in stream.stream():
                        if item['type'] == 'audio':
                            data.extend(item['data'])
                        else:
                            events.append(item)
                if not data:
                    raise ValueError('Empty audio')
                if len(texts) == 1:
                    segments = [{'src': 'audio-batches/' + filename}]
                else:
                    expected = ''.join(normalized(t) for t in texts)
                    actual = ''.join(normalized(e['text']) for e in events)
                    if expected != actual:
                        raise ValueError('Speech timing mismatch')
                    segments, pos, event_index = [], 0, 0
                    for text in texts:
                        end = pos + len(normalized(text))
                        first = last = None
                        consumed = 0
                        while event_index < len(events) and pos < end:
                            event = events[event_index]
                            first = event if first is None else first
                            last = event
                            consumed += len(normalized(event['text']))
                            pos += len(normalized(event['text']))
                            event_index += 1
                        if pos != end or first is None:
                            raise ValueError('Sentence boundary mismatch')
                        segments.append({'src': 'audio-batches/' + filename,
                            'start': max(0, first['offset'] / 10000000 - 0.04),
                            'end': (last['offset'] + last['duration']) / 10000000 + 0.12})
                audio.write_bytes(data)
                meta.write_text(json.dumps(segments), encoding='utf-8')
                return segments
            except Exception:
                await asyncio.sleep(1)
        if len(texts) == 1:
            raise RuntimeError('Speech service unavailable')
        middle = len(texts) // 2
        return (await batch(texts[:middle], voice)) + (await batch(texts[middle:], voice))

    async def language(index, voice):
        unique = list(dict.fromkeys(row[index] for row in rows))
        result = {}
        async def group_result(group):
            result.update(zip(group, await batch(group, voice)))
        await asyncio.gather(*(group_result(unique[offset:offset + 10])
                               for offset in range(0, len(unique), 10)))
        print(f'{voice}: {len(unique)}/{len(unique)}', flush=True)
        return result

    maps = await asyncio.gather(*(language(i, voice) for i, voice in enumerate(VOICES)))
    for row in rows:
        del row[6:]
        row.extend(maps[i][row[i]] for i in range(3))
    (DIST / 'lessons.json').write_text(json.dumps(lessons, ensure_ascii=False), encoding='utf-8')
    old_audio = DIST / 'audio'
    if old_audio.is_dir():
        for file in old_audio.iterdir():
            if file.is_file() and file.suffix in ('.mp3', '.tmp'):
                file.unlink()


if __name__ == '__main__':
    asyncio.run(main())

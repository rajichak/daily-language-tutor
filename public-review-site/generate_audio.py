"""Generate public lesson recordings using Edge's online speech service."""
import asyncio
import hashlib
import json
from pathlib import Path

import edge_tts

DIST = Path(__file__).resolve().parent / 'dist'
VOICES = ('en-IN-NeerjaNeural', 'ta-IN-PallaviNeural', 'te-IN-ShrutiNeural')


async def main():
    lessons_path = DIST / 'lessons.json'
    lessons = json.loads(lessons_path.read_text(encoding='utf-8'))
    audio_dir = DIST / 'audio'
    audio_dir.mkdir(exist_ok=True)
    jobs = {}
    for topic in lessons:
        for row in topic['words'] + topic['sentences']:
            del row[6:]
            paths = []
            for index, voice in enumerate(VOICES):
                digest = hashlib.sha256((voice + ':' + row[index]).encode()).hexdigest()[:24]
                filename = digest + '.mp3'
                paths.append('audio/' + filename)
                jobs[filename] = (row[index], voice)
            row.extend(paths)
    sem = asyncio.Semaphore(15)
    failures = []
    count = 0

    async def generate(filename, text, voice):
        nonlocal count
        path = audio_dir / filename
        if path.exists() and path.stat().st_size > 100:
            return
        async with sem:
            for attempt in range(3):
                try:
                    temp = path.with_suffix('.tmp')
                    await edge_tts.Communicate(text, voice, rate='-10%').save(str(temp))
                    if temp.stat().st_size <= 100:
                        raise ValueError('Empty audio')
                    temp.replace(path)
                    count += 1
                    if count % 50 == 0:
                        print(f'Generated {count}/{len(jobs)}', flush=True)
                    return
                except Exception as exc:
                    if attempt == 2:
                        failures.append((filename, type(exc).__name__))
                    else:
                        await asyncio.sleep(2 ** attempt)

    await asyncio.gather(*(generate(name, *job) for name, job in jobs.items()))
    if failures:
        print(f'{len(failures)} recordings failed. First failures: {failures[:3]}', flush=True)
        raise SystemExit(1)
    lessons_path.write_text(json.dumps(lessons, ensure_ascii=False), encoding='utf-8')
    print(f'All {len(jobs)} recordings ready.', flush=True)


if __name__ == '__main__':
    asyncio.run(main())

import asyncio
import edge_tts

async def main():
    for boundary in ('WordBoundary', 'SentenceBoundary'):
        c = edge_tts.Communicate('Good morning. See you later. Thank you for your help.', 'en-IN-NeerjaNeural', boundary=boundary)
        events = []
        size = 0
        async for item in c.stream():
            if item['type'] == 'audio':
                size += len(item['data'])
            else:
                events.append(item)
        print(boundary, size, events[:12], flush=True)

asyncio.run(main())

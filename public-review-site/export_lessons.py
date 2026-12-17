"""Export lesson content only for the public review site."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from multilingual_tutor import LESSONS, SENTENCES, TELUGU_TAMIL_SOUND, telugu_in_tamil

topics = []
for name, words in LESSONS.items():
    def public_row(row):
        return [*row[:5], TELUGU_TAMIL_SOUND.get(row[2], telugu_in_tamil(row[2]))]
    topics.append({'name': name, 'words': [public_row(r) for r in words],
                   'sentences': [public_row(r) for r in SENTENCES[name]]})
output = Path(__file__).resolve().parent / 'dist' / 'lessons.json'
output.write_text(json.dumps(topics, ensure_ascii=False), encoding='utf-8')

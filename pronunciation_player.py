"""Browser speech playback for the local Streamlit tutor."""
from html import escape
from pathlib import Path
from functools import lru_cache
import base64
import json

import streamlit as st

RECORDINGS = Path(__file__).parent / 'public-review-site' / 'dist'


@lru_cache(maxsize=1)
def recording_index():
    try:
        topics = json.loads((RECORDINGS / 'lessons.json').read_text(encoding='utf-8'))
        return {(i, row[i]): row[6 + i]
                for topic in topics for row in topic['words'] + topic['sentences']
                if len(row) >= 9 for i in range(3)}
    except (OSError, ValueError):
        return {}


def show_pronunciation_cards(rows, source, target, pronunciation):
    cards = []
    recordings = {}
    index = recording_index()
    for row in rows:
        buttons = ''
        for language, label in ((target, 'Listen to translation'), (source, 'Listen to original')):
            clip = index.get((language, row[language]))
            if isinstance(clip, dict):
                name = clip['src']
                if name not in recordings:
                    try:
                        audio = (RECORDINGS / name).read_bytes()
                        recordings[name] = 'data:audio/mpeg;base64,' + base64.b64encode(audio).decode('ascii')
                    except OSError:
                        clip = None
            encoded = escape(json.dumps(clip or {}), quote=True)
            buttons += (f'<button type="button" data-language="{language}" '
                        f'data-text="{escape(row[language], quote=True)}" data-clip="{encoded}">'
                        f'🔊 {label}</button>')
        cards.append(
            f'<article><p class="original">{escape(row[source])}</p>'
            f'<p class="translation">{escape(row[target])}</p>'
            f'<p class="pron">{escape(row[pronunciation])}</p><div>{buttons}</div></article>'
        )
    markup = """<!doctype html><html><head><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;color:inherit}
    main{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}
    article{border:1px solid #9caeaa66;border-radius:12px;padding:14px}
    p{margin:0 0 7px;overflow-wrap:anywhere}.translation{font-size:1.22rem;font-weight:650}
    .pron,.original{opacity:.8}.pron{font-size:.88rem}button{cursor:pointer;border:1px solid #9caeaa88;
    border-radius:20px;padding:6px 10px;margin:3px 4px 0 0;background:#e5f1e8;color:#164332}
    </style></head><body><main>""" + ''.join(cards) + """</main><p id="status" role="status"></p>
    <script>const recordings = """ + json.dumps(recordings).replace('<', r'\u003c') + """;
    let currentAudio;
    const languages = ['en-IN','ta-IN','te-IN'];
    document.querySelectorAll('button[data-text]').forEach(button => {
      button.addEventListener('click', () => {
        const status = document.getElementById('status');
        const clip = JSON.parse(button.dataset.clip);
        if (currentAudio) { currentAudio.pause(); currentAudio = null; }
        if (clip.src && recordings[clip.src]) {
          const audio = currentAudio = new Audio(recordings[clip.src]);
          if (clip.start !== undefined) {
            audio.currentTime = clip.start;
            const stop = () => {
              if (audio.paused || currentAudio !== audio) return;
              if (audio.currentTime >= clip.end) { audio.pause(); return; }
              requestAnimationFrame(stop);
            };
            audio.addEventListener('playing', () => requestAnimationFrame(stop), {once:true});
          }
          audio.play().catch(() => { status.textContent = 'Audio playback failed.'; });
          return;
        }
        if (!('speechSynthesis' in window)) {
          status.textContent = 'Speech unavailable. Try Chrome or Edge.'; return;
        }
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(button.dataset.text);
        utterance.lang = languages[Number(button.dataset.language)];
        const voices = window.speechSynthesis.getVoices();
        const voice = voices.find(v => v.lang.replace('_','-').toLowerCase() === utterance.lang.toLowerCase())
          || voices.find(v => v.lang.toLowerCase().startsWith(utterance.lang.slice(0,2)));
        if (voice) utterance.voice = voice;
        utterance.rate = 0.85;
        utterance.onerror = event => {
          if (!['canceled','interrupted'].includes(event.error))
            status.textContent = 'Playback failed. Check that a voice for this language is installed.';
        };
        status.textContent = '';
        window.speechSynthesis.speak(utterance);
      });
    });
    </script></body></html>"""
    st.iframe(markup, height=min(620, max(175, ((len(rows) + 1) // 2) * 160 + 35)),
              alt='Pronunciation cards and audio controls')

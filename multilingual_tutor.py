"""Learn English, Tamil and Telugu in four directions with Meko progress."""
import json
import uuid

import streamlit as st
from meko_service import call_meko, show_knowledge_results
from pronunciation_player import show_pronunciation_cards
from adaptive_practice import show_adaptive_practice
from audit_view import show_audit
from daily_lessons import DAILY_TOPICS, rows as lesson_rows, telugu_in_tamil
from conversation_lessons import CONVERSATION_TOPICS


# English, Tamil, Telugu, Tamil pronunciation, Telugu pronunciation.
LESSONS = {
    'Greetings': [
        ('Hello', 'வணக்கம்', 'నమస్కారం', 'vanakkam', 'namaskaram'),
        ('Thank you', 'நன்றி', 'ధన్యవాదాలు', 'nandri', 'dhanyavaadaalu'),
        ('Sorry', 'மன்னிக்கவும்', 'క్షమించండి', 'mannikkavum', 'kshaminchandi'),
        ('Okay', 'சரி', 'సరే', 'sari', 'sare'),
    ],
    'Numbers': [
        ('One', 'ஒன்று', 'ఒకటి', 'onru', 'okati'),
        ('Two', 'இரண்டு', 'రెండు', 'irandu', 'rendu'),
        ('Three', 'மூன்று', 'మూడు', 'moondru', 'moodu'),
        ('Four', 'நான்கு', 'నాలుగు', 'naangu', 'naalugu'),
        ('Five', 'ஐந்து', 'ఐదు', 'ainthu', 'aidu'),
    ],
    'Family': [
        ('Mother', 'அம்மா', 'అమ్మ', 'ammaa', 'amma'),
        ('Father', 'அப்பா', 'నాన్న', 'appaa', 'naanna'),
        ('Elder brother', 'அண்ணன்', 'అన్న', 'annan', 'anna'),
        ('Elder sister', 'அக்கா', 'అక్క', 'akkaa', 'akka'),
    ],
    'Colours': [
        ('Red', 'சிவப்பு', 'ఎరుపు', 'sivappu', 'erupu'),
        ('Blue', 'நீலம்', 'నీలం', 'neelam', 'neelam'),
        ('Green', 'பச்சை', 'ఆకుపచ్చ', 'pachai', 'aakupachcha'),
        ('Yellow', 'மஞ்சள்', 'పసుపు', 'manjal', 'pasupu'),
    ],
    'Food and drink': [
        ('Water', 'தண்ணீர்', 'నీళ్లు', 'thanneer', 'neellu'),
        ('Food', 'உணவு', 'భోజనం', 'unavu', 'bhojanam'),
        ('Milk', 'பால்', 'పాలు', 'paal', 'paalu'),
        ('Fruit', 'பழம்', 'పండు', 'pazham', 'pandu'),
    ],
}

MODES = {
    'English → Tamil': (0, 1, 3, 'Tamil'),
    'English → Telugu': (0, 2, 4, 'Telugu'),
    'Telugu → Tamil': (2, 1, 3, 'Telugu'),
    'Tamil → Telugu': (1, 2, 4, 'Telugu'),
}

TELUGU_TAMIL_SOUND = {
    'నమస్కారం': 'நமஸ்காரம்', 'ధన్యవాదాలు': 'தன்யவாதாலு', 'క్షమించండి': 'க்ஷமிஞ்சண்டி', 'సరే': 'சரே',
    'ఒకటి': 'ஒகடி', 'రెండు': 'ரெண்டு', 'మూడు': 'மூடு', 'నాలుగు': 'நாலுகு', 'ఐదు': 'ஐது',
    'అమ్మ': 'அம்மா', 'నాన్న': 'நான்னா', 'అన్న': 'அன்ன', 'అక్క': 'அக்கா',
    'ఎరుపు': 'எருபு', 'నీలం': 'நீலம்', 'ఆకుపచ్చ': 'ஆகுபச்சா', 'పసుపు': 'பஸுபு',
    'నీళ్లు': 'நீள்ளு', 'భోజనం': 'போஜனம்', 'పాలు': 'பாலு', 'పండు': 'பண்டு',
}

# English, Tamil, Telugu, Tamil pronunciation, Telugu pronunciation.
EXAMPLES = {
    'Greetings': ('How are you?', 'நீங்கள் எப்படி இருக்கிறீர்கள்?', 'మీరు ఎలా ఉన్నారు?', 'neengal eppadi irukkireergal', 'meeru ela unnaru'),
    'Numbers': ('I have two books.', 'என்னிடம் இரண்டு புத்தகங்கள் உள்ளன.', 'నాకు రెండు పుస్తకాలు ఉన్నాయి.', 'ennidam irandu puththagangal ullana', 'naaku rendu pustakaalu unnaayi'),
    'Family': ('She is my elder sister.', 'அவர் என் அக்கா.', 'ఆమె నా అక్క.', 'avar en akkaa', 'aame naa akka'),
    'Colours': ('The flower is red.', 'பூ சிவப்பாக உள்ளது.', 'పువ్వు ఎర్రగా ఉంది.', 'poo sivappaaga ulladhu', 'puvvu erragaa undi'),
    'Food and drink': ('I need water.', 'எனக்குத் தண்ணீர் வேண்டும்.', 'నాకు నీళ్లు కావాలి.', 'enakkuth thanneer vendum', 'naaku neellu kaavaali'),
}

# Add useful everyday material to the starter topics and include new situations.
SENTENCES = {topic: [EXAMPLES[topic]] for topic in EXAMPLES}
for topic_name, topic_data in {**DAILY_TOPICS, **CONVERSATION_TOPICS}.items():
    existing_words = LESSONS.setdefault(topic_name, [])
    known_words = {row[0] for row in existing_words}
    existing_words.extend(row for row in lesson_rows(topic_data['words']) if row[0] not in known_words)
    topic_sentences = lesson_rows(topic_data['sentences'])
    if topic_name not in SENTENCES:
        SENTENCES[topic_name] = []
        EXAMPLES[topic_name] = topic_sentences[0]
    known_sentences = {row[0] for row in SENTENCES[topic_name]}
    SENTENCES[topic_name].extend(row for row in topic_sentences if row[0] not in known_sentences)

# Put conversation lessons first in the lesson picker.
LESSONS = {topic: LESSONS[topic] for topic in dict.fromkeys([*CONVERSATION_TOPICS, *LESSONS])}
WORDS_LABEL = 'Words & phrases / சொற்கள், சொற்றொடர்கள்'
SENTENCES_LABEL = 'Sentences / வாக்கியங்கள்'


def show_progress(raw):
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get('data'), dict):
            data = data['data']
        rows = data.get('results', []) if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError('Unexpected response')
    except (TypeError, ValueError):
        st.warning('Could not read the Meko progress response.')
        return
    found = False
    for row in rows:
        if isinstance(row, dict):
            fact = row.get('memory') or row.get('text') or row.get('content')
            if isinstance(fact, str):
                st.write(fact)
                found = True
    if not found:
        st.info('No matching progress found yet.')


def lesson_export():
    lines = ['# Everyday English, Tamil and Telugu',
             '', 'Pronunciations are approximate Latin transliterations.', '']
    for topic, words in LESSONS.items():
        lines.extend([f'## {topic}', '', '### Words', '',
                      '| English | Tamil | Telugu | Tamil pronunciation | Telugu pronunciation |',
                      '|---|---|---|---|---|'])
        lines.extend(f'| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} |' for row in words)
        lines.extend(['', '### Sentences', '',
                      '| English | Tamil | Telugu | Tamil pronunciation | Telugu pronunciation |',
                      '|---|---|---|---|---|'])
        lines.extend(f'| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} |'
                     for row in SENTENCES[topic])
        lines.append('')
    return '\n'.join(lines)


def main():
    st.set_page_config(page_title='Language Learning Tutor', page_icon='📚', initial_sidebar_state='collapsed')
    st.title('Language Learning Tutor')
    st.caption('Choose a direction and lesson, then open Practice to answer questions.')
    if 'meko_session_id' not in st.session_state:
        st.session_state.meko_session_id = str(uuid.uuid4())

    mode = st.selectbox('Learning direction / கற்கும் திசை', list(MODES))
    lesson = st.selectbox('Lesson / பாடம்', list(LESSONS))
    learner = st.text_input('Learner nickname / புனைப்பெயர்', 'learner').strip() or 'learner'
    source, target, pronunciation, search_language = MODES[mode]
    words = LESSONS[lesson]
    view = st.radio('Open / பகுதி', ['Learn', 'Practice', 'Meko', 'Audit'], horizontal=True)

    st.header(f'{mode} · {lesson}')
    if view == 'Learn':
        study_type = st.radio('Study / படிக்கவும்', [WORDS_LABEL, SENTENCES_LABEL], horizontal=True)
        search_text = st.text_input('Find a word or sentence / சொல் அல்லது வாக்கியத்தைத் தேடுங்கள்').strip().casefold()
        source_rows = [row for topic_rows in LESSONS.values() for row in topic_rows]
        sentence_rows = [row for topic_rows in SENTENCES.values() for row in topic_rows]
        if search_text:
            found_rows = [row for row in source_rows + sentence_rows
                          if any(search_text in row[index].casefold() for index in (0, 1, 2))]
            st.caption(f'{len(found_rows)} matching result(s)')
            if found_rows:
                show_pronunciation_cards(found_rows, source, target, pronunciation)
            else:
                st.info('No matching word or sentence found.')
        elif study_type == WORDS_LABEL:
            st.subheader(f'Vocabulary and phrases ({len(words)})')
            vocabulary = []
            for row in words:
                entry = {'From': row[source], 'To': row[target], 'Pronunciation (approx.)': row[pronunciation]}
                if source == 1 and target == 2:
                    entry['தமிழ் உச்சரிப்பு'] = TELUGU_TAMIL_SOUND.get(row[2], telugu_in_tamil(row[2]))
                vocabulary.append(entry)
            show_pronunciation_cards(words, source, target, pronunciation)
        else:
            st.subheader(f'Sentences / வாக்கியங்கள் ({len(SENTENCES[lesson])} sentences)')
            sentence_table = []
            for row in SENTENCES[lesson]:
                entry = {'From': row[source], 'To': row[target], 'Pronunciation (approx.)': row[pronunciation]}
                if source == 1 and target == 2:
                    entry['தமிழ் உச்சரிப்பு'] = telugu_in_tamil(row[2])
                sentence_table.append(entry)
            show_pronunciation_cards(SENTENCES[lesson], source, target, pronunciation)

        if not search_text and study_type == WORDS_LABEL:
            st.subheader('Example sentences / எடுத்துக்காட்டு வாக்கியங்கள்')
            for sentence in SENTENCES[lesson]:
                st.write(f'**{sentence[source]}** → {sentence[target]}')
                st.caption(f'Pronunciation (approx.) — {sentence[pronunciation]}')
        st.info('Choose Practice above to practise words or sentences.')

    quiz_key = f'multi:{learner}:{mode}:{lesson}'
    if view == 'Practice':
        practice_type = st.radio('Practice / பயிற்சி', [WORDS_LABEL, SENTENCES_LABEL], horizontal=True)
        quiz_rows = words if practice_type == WORDS_LABEL else SENTENCES[lesson]
        show_adaptive_practice(learner, mode, lesson, practice_type, quiz_rows, source, target)

    if view == 'Meko':
        st.subheader('Meko')
        st.download_button('Download all words and sentences for Meko',
                           data=lesson_export(), file_name='daily_usage_lessons.md',
                           mime='text/markdown')
        st.caption('Upload this file to your Meko datapack to search the full expanded lesson set.')
        if st.button('Find previous progress'):
            result = call_meko('memory', f'Multilingual tutor learner {learner} direction {mode} progress')
            if result is not None:
                show_progress(result)
        if st.button('Search uploaded lessons in Meko'):
            result = call_meko('knowledge', f'{search_language} {lesson} beginner lesson')
            if result is not None:
                show_knowledge_results(result, search_language, lesson)
    if view == 'Audit':
        show_audit(LESSONS)


if __name__ == '__main__':
    main()

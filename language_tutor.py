"""Tamil and Telugu lessons with optional Meko knowledge and progress storage."""
import uuid

import streamlit as st
from meko_service import call_meko, show_knowledge_results

# Each entry contains the English meaning, native spelling, and pronunciation.
LESSONS = {
    'Tamil': {
        'Greetings': [('Hello', 'வணக்கம்', 'vanakkam'), ('Thank you', 'நன்றி', 'nandri'), ('Sorry', 'மன்னிக்கவும்', 'mannikkavum'), ('OK', 'சரி', 'sari')],
        'Numbers': [('One', 'ஒன்று', 'onru'), ('Two', 'இரண்டு', 'irandu'), ('Three', 'மூன்று', 'moondru'), ('Four', 'நான்கு', 'naangu')],
        'Family': [('Mother', 'அம்மா', 'amma'), ('Father', 'அப்பா', 'appa'), ('Elder brother', 'அண்ணன்', 'annan'), ('Elder sister', 'அக்கா', 'akka')],
        'Colours': [('Red', 'சிவப்பு', 'sivappu'), ('Blue', 'நீலம்', 'neelam'), ('Green', 'பச்சை', 'pachai'), ('Yellow', 'மஞ்சள்', 'manjal')],
    },
    'Telugu': {
        'Greetings': [('Hello', 'నమస్కారం', 'namaskaram'), ('Thank you', 'ధన్యవాదాలు', 'dhanyavaadaalu'), ('Sorry', 'క్షమించండి', 'kshaminchandi'), ('OK', 'సరే', 'sare')],
        'Numbers': [('One', 'ఒకటి', 'okati'), ('Two', 'రెండు', 'rendu'), ('Three', 'మూడు', 'moodu'), ('Four', 'నాలుగు', 'naalugu')],
        'Family': [('Mother', 'అమ్మ', 'amma'), ('Father', 'నాన్న', 'naanna'), ('Elder brother', 'అన్న', 'anna'), ('Elder sister', 'అక్క', 'akka')],
        'Colours': [('Red', 'ఎరుపు', 'erupu'), ('Blue', 'నీలం', 'neelam'), ('Green', 'ఆకుపచ్చ', 'aakupachcha'), ('Yellow', 'పసుపు', 'pasupu')],
    },
}


st.set_page_config(page_title='Tamil & Telugu Tutor', page_icon='📚')
st.title('Tamil & Telugu Tutor')
st.caption('Study local lessons and save quiz progress to Meko. No Claude API is needed.')
if 'meko_session_id' not in st.session_state:
    st.session_state.meko_session_id = str(uuid.uuid4())

learner = st.sidebar.text_input('Learner nickname', 'learner').strip() or 'learner'
language = st.sidebar.selectbox('Language', list(LESSONS))
lesson = st.sidebar.selectbox('Lesson', list(LESSONS[language]))
words = LESSONS[language][lesson]

st.header(f'{language} · {lesson}')
for meaning, spelling, pronunciation in words:
    st.write(f'**{meaning}** — {spelling} ({pronunciation})')

st.subheader('Practice quiz')
quiz_key = f'{language}:{lesson}:{learner}'
with st.form(f'quiz:{quiz_key}'):
    answers = []
    for meaning, spelling, _ in words:
        answers.append(st.radio(f'Which word means “{meaning}”?',
            [word[1] for word in words], index=None, key=f'{quiz_key}:{meaning}'))
    submitted = st.form_submit_button('Check answers')

if submitted:
    if any(answer is None for answer in answers):
        st.warning('Choose an answer for every question.')
    else:
        score = sum(answer == word[1] for answer, word in zip(answers, words))
        missed = [word[0] for answer, word in zip(answers, words) if answer != word[1]]
        st.session_state[f'score:{quiz_key}'] = (score, missed)

score_info = st.session_state.get(f'score:{quiz_key}')
if score_info:
    score, missed = score_info
    st.success(f'Score: {score}/{len(words)}')
    if missed:
        st.write('Review: ' + ', '.join(missed))
    if st.button('Save this score to Meko'):
        fact = (f'Language tutor learner {learner}; language {language}; lesson {lesson}; '
                f'score {score}/{len(words)}; review {", ".join(missed) or "none"}.')
        if call_meko('save', fact) is not None:
            st.success('Progress sent to Meko.')

st.subheader('Meko')
if st.button('Find previous progress'):
    result = call_meko('memory', f'Language tutor learner {learner} {language} quiz progress')
    if result is not None:
        st.write(result or 'No matching progress found.')
if st.button('Search uploaded lessons in Meko'):
    result = call_meko('knowledge', f'{language} {lesson} beginner lesson')
    if result is not None:
        st.session_state[f'knowledge:{language}:{lesson}'] = result
knowledge_result = st.session_state.get(f'knowledge:{language}:{lesson}')
if knowledge_result is not None:
    show_knowledge_results(knowledge_result, language, lesson)

"""Streamlit interface for the cooperating tutor agents."""
import streamlit as st

from meko_service import call_meko
from tutor_agents import AssessmentAgent, LessonPlannerAgent, LearningAgent, scope_key
from decision_trace import append_trace, make_trace
from traced_workflow import create_job, run_job


def resume_workflow(job_id):
    try:
        with st.spinner('Saving the workflow to Meko…'):
            return run_job(job_id)['next'] == 'done'
    except Exception:
        st.warning('Meko could not finish this workflow. Its checkpoint is kept locally for retry.')
        return False


def show_adaptive_practice(learner, direction, lesson, kind, rows, source, target):
    scope = scope_key(learner, direction, lesson, kind)
    key = f'tutor-learning:{scope}'
    if key not in st.session_state:
        st.session_state[key] = {'active': [], 'round': 0, 'loaded': False}
    state = st.session_state[key]
    learning = LearningAgent()

    def load_history():
        raw = call_meko('memory', f'Language tutor learning record v1 scope={scope}')
        state['loaded'] = True
        if raw is not None:
            recalled = learning.recall(raw, scope)
            if recalled is not None and 'pending' not in state:
                state['active'] = recalled
        return raw is not None

    if not state['loaded']:
        state['connected'] = load_history()
    if not state.get('connected'):
        st.warning('Meko history is unavailable. Practice still works in this session.')
        if st.button('Retry Meko history', key=key + ':reload'):
            state['connected'] = load_history()
            st.rerun()

    st.caption('The learning agent automatically saves quiz results and mistakes to your Meko datapack.')
    history_key = f"{key}:round-history:{state['round']}"
    if history_key not in st.session_state:
        st.session_state[history_key] = list(state['active'])
    round_history = st.session_state[history_key]
    review = False
    if round_history:
        review = st.checkbox('Prioritise previous mistakes', value=True,
                             key=f"{key}:review:{state['round']}")
        if review:
            st.info('The planner puts previously missed items first in this review.')
    round_key = f"{key}:{state['round']}:{review}"
    if round_key + ':rows' not in st.session_state:
        planned = LessonPlannerAgent().plan(rows, round_history) if review else list(rows)
        st.session_state[round_key + ':rows'] = planned
    quiz_rows = st.session_state[round_key + ':rows']
    st.subheader(f'{kind} · {len(quiz_rows)} questions')
    with st.form(round_key):
        answers = []
        for index, row in enumerate(quiz_rows):
            options = list(dict.fromkeys(word[target] for word in rows))
            answers.append(st.radio(f'{row[source]} → ?', options, index=None,
                                    key=f'{round_key}:answer:{index}'))
        submitted = st.form_submit_button('Check answers')

    if submitted:
        if any(answer is None for answer in answers):
            st.warning('Please answer every question.')
        else:
            assessment = AssessmentAgent().assess(quiz_rows, answers, target)
            state['active'] = learning.update(state['active'], quiz_rows, answers, target)
            trace = make_trace(quiz_rows, round_history, answers, target, lesson, direction,
                               assessment, state['active'], review)
            append_trace(trace)
            state['trace'] = trace
            job_id = create_job(rows, round_history, answers, target, lesson, direction, scope, review)
            # The visible quiz may include all rows; the review planner limits its own selection.
            state['pending'] = job_id
            state['saved'] = resume_workflow(job_id)
            if state['saved']:
                state.pop('pending', None)
            state[round_key + ':result'] = (assessment.score, assessment.total, assessment.missed)

    result = state.get(round_key + ':result')
    if result:
        score, total, missed = result
        st.success(f'Score · {score}/{total}')
        if state.get('trace'):
            with st.expander('Explain this decision'):
                for step in state['trace']['steps']:
                    st.write(f"**{step['agent']}** — {step['reason']}")
        if missed:
            from tutor_agents import item_key
            st.write('Review these items')
            for row in rows:
                if item_key(row) in missed:
                    st.write(f'{row[source]} → {row[target]}')
        if state.get('saved'):
            st.caption('Saved automatically to Meko.')
        elif state.get('pending'):
            st.warning('Progress is kept in this session until Meko saves successfully.')
            if st.button('Retry saving to Meko', key=round_key + ':retry'):
                if resume_workflow(state['pending']):
                    state['saved'] = True
                    state.pop('pending', None)
                    st.rerun()
        if st.button('Start next practice', key=round_key + ':next'):
            state['round'] += 1
            st.rerun()

"""Audit workspace for local tutor decisions."""
import streamlit as st

from decision_trace import append_trace, audit_report, read_traces, synthetic_traces, trace_json
from meko_service import call_meko
from traced_workflow import list_jobs, run_job, replay_workflow


def show_audit(lessons):
    st.subheader('Decision audit')
    st.markdown('### Meko workflow checkpoints')
    jobs = list_jobs()
    if jobs:
        selected_job = st.selectbox('Select a local workflow', jobs,
            format_func=lambda job: f"{job['lesson']} · {job['id'][:8]} · {job['next']}")
        if selected_job['next'] != 'done':
            if st.button('Resume workflow'):
                try:
                    with st.spinner('Restoring the Meko checkpoint…'):
                        run_job(selected_job['id'])
                    st.success('Workflow completed.')
                    st.rerun()
                except Exception:
                    st.warning('Could not resume. Check your Meko connection and retry.')
        if st.button('Replay decisions'):
            try:
                result = replay_workflow(selected_job['id'])
                st.json(result)
                st.caption('Read-only replay of the saved decisions.')
            except Exception:
                st.warning('Replay requires a reachable checkpoint with completed decisions.')
    else:
        st.info('Complete a practice round to create a Meko workflow checkpoint.')
    st.caption('Decision records are stored locally in .tutor-data. Synthetic examples contain no learner data.')
    if st.button('Run 12 synthetic decisions'):
        for trace in synthetic_traces(lessons):
            append_trace(trace)
        st.success('12 decisions recorded.')
    traces = read_traces()
    if not traces:
        st.info('Complete a practice round or run the synthetic decisions to create traces.')
        return
    st.write(f'{len(traces)} recorded decisions')
    selected = st.selectbox('Inspect decision', list(range(len(traces))),
        format_func=lambda i: f"{traces[i]['lesson']} · {traces[i]['time']}")
    for step in traces[selected]['steps']:
        st.write(f"**{step['agent']}** — {step['reason']}")
    report, data = audit_report(traces), trace_json(traces)
    st.download_button('Download audit report', report, 'language-tutor-audit.md', 'text/markdown')
    st.download_button('Download trace JSON', data, 'language-tutor-audit.json', 'application/json')
    if st.button('Save audit report to Meko'):
        if call_meko('artifact', report) is not None:
            st.success('Audit report saved as a Meko artifact.')
    if st.button('Save trace JSON to Meko'):
        if call_meko('artifact_json', data) is not None:
            st.success('Trace JSON saved as a Meko artifact.')

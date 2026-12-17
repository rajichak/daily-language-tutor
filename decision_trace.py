"""Readable, replayable records for the rule-based tutor agents."""
from datetime import datetime, timezone
import json
import uuid
from pathlib import Path
from threading import Lock

from tutor_agents import AssessmentAgent, LessonPlannerAgent, LearningAgent, item_key

TRACE_FILE = Path(__file__).resolve().parent / '.tutor-data' / 'decisions.jsonl'
_lock = Lock()


def run_decision(rows, history, answers, target, lesson, direction):
    planner, assessor, learner = LessonPlannerAgent(), AssessmentAgent(), LearningAgent()
    planned = planner.plan(rows, history)
    if len(answers) != len(planned):
        raise ValueError('Provide one answer per planned item.')
    assessment = assessor.assess(planned, answers, target)
    active = learner.update(history, planned, answers, target)
    return make_trace(planned, history, answers, target, lesson, direction, assessment, active, True)


def make_trace(planned, history, answers, target, lesson, direction, assessment, active, prioritised_mode):
    prioritised = [item_key(row) for row in planned if item_key(row) in set(history)]
    return {
        'id': str(uuid.uuid4()), 'time': datetime.now(timezone.utc).isoformat(),
        'lesson': lesson, 'direction': direction,
        'input': {'previous_mistakes': list(history), 'answers': list(answers),
                  'target_column': target},
        'planned_items': [list(row[:3]) for row in planned],
        'steps': [
            {'agent': 'Planner', 'action': 'Select practice items',
             'reason': (f'Included {len(prioritised)} previously missed item(s) first.'
                        if prioritised_mode and prioritised else 'Selected available items in lesson order.'),
             'item_ids': [item_key(row) for row in planned]},
            {'agent': 'Assessment', 'action': 'Check answers',
             'reason': f'{assessment.score} of {assessment.total} answers matched the lesson.',
             'missed': assessment.missed},
            {'agent': 'Learning', 'action': 'Update review list',
             'reason': 'Added incorrect answers and cleared correctly retried items.',
             'active_mistakes': active},
        ],
        'output': {'score': assessment.score, 'total': assessment.total, 'active': active},
    }


def append_trace(trace):
    TRACE_FILE.parent.mkdir(exist_ok=True)
    with _lock, TRACE_FILE.open('a', encoding='utf-8') as file:
        file.write(json.dumps(trace, ensure_ascii=False) + '\n')


def read_traces():
    if not TRACE_FILE.exists():
        return []
    with _lock, TRACE_FILE.open(encoding='utf-8') as file:
        return [json.loads(line) for line in file if line.strip()]


def synthetic_traces(lessons):
    """Execute twelve real agent decisions with synthetic answers."""
    traces = []
    for index, (topic, rows) in enumerate(list(lessons.items())[:12]):
        history = [item_key(rows[-1])] if index % 2 else []
        planned = LessonPlannerAgent().plan(rows, history)
        answers = [row[1] for row in planned]
        if len(answers) > 1:
            answers[0] = planned[1][1]
        traces.append(run_decision(rows, history, answers, 1, topic, 'English → Tamil'))
    return traces


def audit_report(traces):
    lines = ['# Language Tutor Decision Audit', '',
             f'Decisions recorded: {len(traces)}', '',
             'Records show the inputs, agent actions and outcomes of the rule-based workflow.', '']
    for trace in traces:
        lines.extend([f"## {trace['lesson']} · {trace['direction']}",
                      f"ID: {trace['id']}  ", f"Time: {trace['time']}", ''])
        for step in trace['steps']:
            lines.append(f"- **{step['agent']}** — {step['action']}. {step['reason']}")
        lines.extend(['', 'Planned items: ' + ', '.join(row[0] for row in trace['planned_items']), ''])
    return '\n'.join(lines)


def trace_json(traces):
    return json.dumps(traces, ensure_ascii=False, indent=2)

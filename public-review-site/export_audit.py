"""Generate public examples by actually executing the tutor agents."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from multilingual_tutor import LESSONS
from decision_trace import synthetic_traces, audit_report, trace_json

dist = Path(__file__).resolve().parent / 'dist'
traces = synthetic_traces(LESSONS)
(dist / 'decision-examples.json').write_text(trace_json(traces), encoding='utf-8')
(dist / 'decision-audit.md').write_text(audit_report(traces), encoding='utf-8')

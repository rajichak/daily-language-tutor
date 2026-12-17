"""Rule-based tutor agents. No model API is required."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json

RECORD_PREFIX = 'Language tutor learning record v1'


def scope_key(learner, direction, lesson, kind):
    # A stable pseudonymous key keeps different learners and lessons separate.
    value = json.dumps([learner.strip().casefold(), direction, lesson, kind], ensure_ascii=False)
    return hashlib.sha256(value.encode('utf-8')).hexdigest()[:24]


def item_key(row):
    return hashlib.sha256(json.dumps(list(row[:3]), ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


@dataclass
class Assessment:
    score: int
    total: int
    missed: list


class AssessmentAgent:
    def assess(self, rows, answers, target):
        if len(rows) != len(answers) or any(answer is None for answer in answers):
            raise ValueError('Answer every question first.')
        missed = [item_key(row) for row, answer in zip(rows, answers) if answer != row[target]]
        return Assessment(len(rows) - len(missed), len(rows), missed)


class LessonPlannerAgent:
    def plan(self, rows, history, limit=10):
        # Prioritise previously missed items, then introduce other items.
        review = set(history)
        ordered = sorted(rows, key=lambda row: item_key(row) not in review)
        return ordered[:limit]


class LearningAgent:
    def update(self, previous, rows, answers, target):
        # A correct retry clears the mistake; an incorrect retry keeps it active.
        active = dict.fromkeys(previous)
        for row, answer in zip(rows, answers):
            key = item_key(row)
            if answer == row[target]:
                active.pop(key, None)
            else:
                active[key] = None
        return list(active)

    def record(self, scope, active, assessment, rows):
        labels = {item_key(row): list(row[:3]) for row in rows}
        payload = {'scope': scope, 'active': active, 'score': assessment.score,
                   'total': assessment.total, 'time': datetime.now(timezone.utc).isoformat(),
                   'items': [labels[key] for key in active if key in labels]}
        return f'{RECORD_PREFIX} scope={scope} ' + json.dumps(payload, separators=(',', ':'))

    def recall(self, raw, scope):
        """Read the most recent matching Meko record, ignoring other learners."""
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            return None
        if isinstance(data, dict) and 'data' in data:
            data = data['data']
        if isinstance(data, dict):
            data = data.get('results', data.get('memories', []))
        if not isinstance(data, list):
            return None
        candidates = []
        for entry in data:
            if isinstance(entry, dict):
                text = entry.get('memory') or entry.get('text') or entry.get('content') or ''
                date = entry.get('created_at') or entry.get('updated_at') or ''
            else:
                text, date = entry, ''
            if not isinstance(text, str) or f'{RECORD_PREFIX} scope={scope} ' not in text:
                continue
            try:
                payload, _ = json.JSONDecoder().raw_decode(text[text.index('{'):])
                if payload.get('scope') == scope and isinstance(payload.get('active'), list):
                    candidates.append((str(payload.get('time') or date), payload['active']))
            except (ValueError, TypeError):
                continue
        return max(candidates, key=lambda item: item[0])[1] if candidates else None

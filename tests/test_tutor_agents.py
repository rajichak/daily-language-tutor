import json
import unittest

from tutor_agents import AssessmentAgent, LessonPlannerAgent, LearningAgent, item_key, scope_key


class TutorAgentTests(unittest.TestCase):
    def setUp(self):
        self.rows = [('Hello', 'வணக்கம்', 'నమస్కారం'), ('Thanks', 'நன்றி', 'ధన్యవాదాలు')]
        self.learning = LearningAgent()
        self.scope = scope_key('Raji', 'English → Tamil', 'Greetings', 'words')

    def test_mistake_drives_next_plan_and_correct_retry_clears_it(self):
        answers = ['நன்றி', 'நன்றி']
        assessment = AssessmentAgent().assess(self.rows, answers, 1)
        self.assertEqual(assessment.score, 1)
        active = self.learning.update([], self.rows, answers, 1)
        self.assertEqual(active, [item_key(self.rows[0])])
        self.assertEqual(LessonPlannerAgent().plan(self.rows[::-1], active)[0], self.rows[0])
        active = self.learning.update(active, [self.rows[0]], ['வணக்கம்'], 1)
        self.assertEqual(active, [])

    def test_record_recall_and_learner_isolation(self):
        assessment = AssessmentAgent().assess(self.rows, ['நன்றி', 'நன்றி'], 1)
        active = assessment.missed
        record = self.learning.record(self.scope, active, assessment, self.rows)
        raw = json.dumps({'results': [{'memory': record}]}, ensure_ascii=False)
        self.assertEqual(self.learning.recall(raw, self.scope), active)
        self.assertIsNone(self.learning.recall(raw, scope_key('Other', 'English → Tamil', 'Greetings', 'words')))

    def test_incomplete_quiz_is_rejected(self):
        with self.assertRaises(ValueError):
            AssessmentAgent().assess(self.rows, [None, 'நன்றி'], 1)


if __name__ == '__main__':
    unittest.main()

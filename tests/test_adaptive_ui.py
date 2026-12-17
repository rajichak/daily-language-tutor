import json
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class AdaptiveUITest(unittest.TestCase):
    def test_mistake_is_saved_and_recalled(self):
        records = []

        def fake_meko(action, text):
            if action == 'save':
                records.append({'memory': text})
                return 'saved'
            return json.dumps({'results': records})

        app = """
from adaptive_practice import show_adaptive_practice
rows = [('Hello', 'வணக்கம்', 'నమస్కారం'), ('Thanks', 'நன்றி', 'ధన్యవాదాలు')]
show_adaptive_practice('test learner', 'English → Tamil', 'Greetings', 'words', rows, 0, 1)
"""
        with patch('adaptive_practice.call_meko', side_effect=fake_meko):
            page = AppTest.from_string(app).run()
            self.assertFalse(page.exception)
            page.radio[0].set_value('நன்றி')
            page.radio[1].set_value('நன்றி')
            page.button[0].click().run()
            self.assertFalse(page.exception)
            self.assertEqual(len(records), 1)
            fresh = AppTest.from_string(app).run()
            self.assertFalse(fresh.exception)
            self.assertTrue(fresh.checkbox[0].value)
            self.assertTrue(fresh.info)


if __name__ == '__main__':
    unittest.main()

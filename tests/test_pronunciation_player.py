import unittest
from unittest.mock import patch

from pronunciation_player import show_pronunciation_cards


class PronunciationPlayerTest(unittest.TestCase):
    def test_uses_iframe_and_escapes_card_text(self):
        with patch('pronunciation_player.st.iframe') as iframe:
            show_pronunciation_cards(
                [('<script>alert(1)</script>', 'வணக்கம்', 'నమస్కారం', 'vanakkam')],
                0, 1, 3)
        markup = iframe.call_args.args[0]
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', markup)
        self.assertIn('speechSynthesis', markup)
        self.assertIn('alt', iframe.call_args.kwargs)

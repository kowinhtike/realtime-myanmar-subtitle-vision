"""Regression tests for English number verbalization (tts_nara, Nara Mini TTS wrapper)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tts_nara import _verbalize_english  # noqa: E402


class EnglishVerbalizeTests(unittest.TestCase):
    def test_clock_time(self):
        self.assertEqual(
            _verbalize_english("The train leaves at 6:45 tomorrow morning."),
            "The train leaves at six forty-five tomorrow morning.",
        )

    def test_integers(self):
        self.assertEqual(_verbalize_english("I have 3 kids and 2 dogs."), "I have three kids and two dogs.")

    def test_money_and_percent(self):
        self.assertIn("forty-two dollars and fifty cents", _verbalize_english("It costs $42.50, not 100 dollars."))
        self.assertIn("one hundred dollars", _verbalize_english("It costs $42.50, not 100 dollars."))
        self.assertIn("fifty percent", _verbalize_english("About 50% of them agreed."))

    def test_plain_text_unchanged(self):
        s = "I never thought it would end like this."
        self.assertEqual(_verbalize_english(s), s)


if __name__ == "__main__":
    unittest.main()

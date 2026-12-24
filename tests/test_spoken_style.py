"""Tests for spoken_style.py — the listening style applied to Burmese text right before TTS."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spoken_style import PLAIN_ENDING, POLITE_ENDING, SPOKEN_CHOICES, spoken_style  # noqa: E402


class SpokenStyleTests(unittest.TestCase):
    def test_choices_are_polite_and_plain(self):
        self.assertEqual(SPOKEN_CHOICES, ("ပါတယ်။", "တယ်။"))
        self.assertEqual(POLITE_ENDING, "ပါတယ်။")
        self.assertEqual(PLAIN_ENDING, "တယ်။")

    def test_literary_ending_takes_the_chosen_form(self):
        self.assertEqual(spoken_style("သူက သွားသည်။", chooser=lambda: "ပါတယ်။"), "သူက သွားပါတယ်။")
        self.assertEqual(spoken_style("သူက သွားသည်။", chooser=lambda: "တယ်။"), "သူက သွားတယ်။")

    def test_polite_stem_is_never_doubled(self):
        # "…ပါသည်။" already carries the polite ပါ -> always "…ပါတယ်။" (never "ပါပါတယ်။")
        self.assertEqual(spoken_style("ဖြစ်ပါသည်။", chooser=lambda: "တယ်။"), "ဖြစ်ပါတယ်။")
        self.assertEqual(spoken_style("ဖြစ်ပါသည်။", chooser=lambda: "ပါတယ်။"), "ဖြစ်ပါတယ်။")

    def test_every_sentence_ending_is_handled_separately(self):
        calls = iter(["ပါတယ်။", "တယ်။"])
        out = spoken_style("သူက သွားသည်။ ငါက နေသည်။", chooser=lambda: next(calls))
        self.assertEqual(out, "သူက သွားပါတယ်။ ငါက နေတယ်။")

    def test_other_endings_are_left_alone(self):
        for line in ("ဘယ်ကိုသွားမှာလဲ။", "အဲဒါ မမှန်ပါဘူး။", "သူက ဆရာဝန်တစ်ယောက်ပါ။",
                     "ပြန်လာမယ်လို့ ပြောခဲ့ပါတယ်။", "ရထားက ကိုးနာရီမှာ ရောက်တယ်။"):
            self.assertEqual(spoken_style(line), line)
        self.assertEqual(spoken_style(""), "")
        self.assertEqual(spoken_style("Hello world."), "Hello world.")

    def test_random_choice_uses_both_forms(self):
        seen = {spoken_style("သူက သွားသည်။") for _ in range(80)}
        self.assertEqual(seen, {"သူက သွားပါတယ်။", "သူက သွားတယ်။"})

    def test_polite_stem_is_always_polite_even_with_random_choice(self):
        seen = {spoken_style("ဖြစ်ပါသည်။") for _ in range(30)}
        self.assertEqual(seen, {"ဖြစ်ပါတယ်။"})


if __name__ == "__main__":
    unittest.main()

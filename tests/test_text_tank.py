"""Regression tests for TextTank (stdlib unittest; run: .venv/bin/python -m unittest discover -s tests -v)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from text_tank import TextTank  # noqa: E402


class TankTests(unittest.TestCase):
    def test_typewriter_line_held_until_stable_then_committed(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=18)
        self.assertIsNone(t.feed("မင်္ဂလာပါ"))  # first sighting -> pending only
        self.assertIsNone(t.feed("မင်္ဂလာပါ"))
        self.assertIsNone(t.feed("မင်္ဂလာပါ ခင်ဗျာ"))  # still typing (prefix continuation)
        self.assertEqual(t.snapshot()["pending"], "မင်္ဂလာပါ ခင်ဗျာ")
        self.assertEqual(t.snapshot()["stable"], 1)

    def test_movie_line_flushed_when_it_disappears(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=18)
        line = "ဒီညမှာ မိုးရွာမယ်လို့ သတင်းရတယ်"  # complete line, no end particle, no punctuation
        self.assertIsNone(t.feed(line))
        self.assertIsNone(t.feed(line))  # stable=2, but line still on screen
        out = t.feed("")  # subtitle vanished -> flush the held complete line
        self.assertEqual(out, line)
        self.assertEqual(t.snapshot()["pending"], "")

    def test_single_frame_flash_line_flushed_on_blank(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=18)
        line = "ငါ့မျက်လုံး"  # one confident frame, then blank
        self.assertIsNone(t.feed(line, [0.96]))
        out = t.feed("", [])
        self.assertEqual(out, line)

    def test_low_score_single_frame_is_not_flushed(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=18)
        line = "ငါ့မျက်လုံး"
        self.assertIsNone(t.feed(line, [0.55]))
        self.assertIsNone(t.feed("", []))
        self.assertEqual(t.snapshot()["pending"], "")

    def test_paused_line_not_read_twice(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=2)
        line = "ငါတို့သွားကြရအောင်"
        outs = []
        for _ in range(6):
            o = t.feed(line, [0.99])
            if o:
                outs.append(o)
        self.assertEqual(len(outs), 1)

    def test_repeat_is_suppressed(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=18, memory_ttl=60)
        line = "ငါတို့သွားကြရအောင်"
        t.feed(line, [0.99])
        t.feed(line, [0.99])
        self.assertEqual(t.feed("", []), line)  # spoken once
        # same line again shortly after -> duplicate, not queued again
        self.assertIsNone(t.feed(line, [0.99]))
        self.assertIsNone(t.feed(line, [0.99]))
        self.assertIsNone(t.feed("", []))
        self.assertEqual(t.queue_size(), 1)  # still only the first commit, repeat not queued
        self.assertEqual(t.take(), line)
        self.assertEqual(t.queue_size(), 0)

    def test_queue_cap_and_snapshot_keys(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=18, max_queue=2)
        for line in ("ခွေးက ဟောင်တယ်", "ကြောင်က အိပ်တယ်", "ငှက်က ပျံတယ်", "ငါးက ကူးတယ်", "နွားက စားတယ်"):
            t.feed(line, [0.99])
            t.feed(line, [0.99])
            t.feed("", [])
        snap = t.snapshot()
        self.assertEqual(len(snap["queue"]), 2)
        self.assertGreaterEqual(snap["dropped"], 3)
        self.assertEqual(set(snap), {"pending", "stable", "queue", "spoken", "dropped", "style"})
        self.assertEqual(snap["style"], "auto")
        first = t.take()
        self.assertEqual(first, snap["queue"][0])
        self.assertEqual(t.queue_size(), 1)

    def test_english_sentence_queued_on_first_sighting(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        line = "I never thought it would end like this."
        self.assertEqual(t.feed(line), line)  # '.' closes the sentence -> no waiting
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertIsNone(t.feed(line))  # same line again -> already read
        # one-frame flash lines are queued too (English mode trusts Vision's score)
        self.assertEqual(t.feed("Where were you last night?"), "Where were you last night?")
        self.assertEqual(t.feed("It's not what you think, okay?"), "It's not what you think, okay?")

    def test_english_two_line_block_queues_both_lines(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        block = "We don't have much time left.\nThe police will be here any second."
        out = t.feed(block)
        self.assertEqual(out, "We don't have much time left.\nThe police will be here any second.")
        self.assertEqual(t.snapshot()["queue"], ["We don't have much time left.", "The police will be here any second."])

    def test_english_unpunctuated_line_still_waits_for_blank(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        line = "I never thought it would end like this"
        self.assertIsNone(t.feed(line))
        self.assertEqual(t.feed(""), line)

    def test_translated_burmese_sentence_queued_at_once(self):
        # VoxNexus output for "Where are you going?" — ends with '။', so it is a finished line
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        line = "မင်း ဘယ်သွားနေတာလဲ။"
        self.assertEqual(t.feed(line, trusted=True), line)
        self.assertEqual(t.snapshot()["queue"], [line])

    def test_translated_line_with_currency_is_not_symbol_soup(self):
        # OCR garbage with '$' is dropped, but the same shape from the translator is real content
        line = "ကုန်ကျစရိတ်က $20 ဖြစ်ပါတယ်။"
        ocr = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        self.assertIsNone(ocr.feed(line))  # untrusted (OCR): symbol filter drops it
        mt = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        self.assertEqual(mt.feed(line, trusted=True), line)

    def test_translated_two_line_block_queues_both(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        block = "မင်း ဘယ်သွားနေတာလဲ။\nကျွန်တော်မသိဘူး။"
        self.assertEqual(t.feed(block, trusted=True), block)
        self.assertEqual(t.snapshot()["queue"], block.split("\n"))


class TankClearTests(unittest.TestCase):
    """"Latest Subtitle": clear() drops queued lines, the held tail and the repeat memory."""

    def test_clear_drops_queue_pending_and_transcript(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        self.assertEqual(t.feed("First line.", trusted=True), "First line.")
        self.assertIsNone(t.feed("Still typing"))  # held tail
        self.assertEqual(t.snapshot()["queue"], ["First line."])
        self.assertEqual(t.snapshot()["pending"], "Still typing")
        epoch = t.epoch()
        self.assertEqual(t.clear(), 2)  # 1 queued + 1 held tail
        self.assertEqual(t.epoch(), epoch + 1)
        snap = t.snapshot()
        self.assertEqual(snap["queue"], [])
        self.assertEqual(snap["pending"], "")
        self.assertEqual(snap["spoken"], [])
        self.assertEqual(snap["stable"], 0)

    def test_after_clear_the_same_line_can_be_read_again(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        self.assertEqual(t.feed("Hello there.", trusted=True), "Hello there.")
        self.assertIsNone(t.feed("Hello there.", trusted=True))  # repeat suppressed
        t.clear()
        self.assertEqual(t.feed("Hello there.", trusted=True), "Hello there.")  # fresh again

    def test_take_records_epoch_of_the_popped_line(self):
        t = TextTank(stable_frames=2, duplicate=0.85, tail_frames=24)
        t.feed("Run!", trusted=True)
        self.assertEqual(t.take(), "Run!")
        self.assertEqual(t.taken_epoch, t.epoch())
        t.clear()
        self.assertGreater(t.epoch(), t.taken_epoch)  # speaker can tell it was cleared meanwhile


if __name__ == "__main__":
    unittest.main()

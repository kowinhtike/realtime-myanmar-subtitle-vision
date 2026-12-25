"""Tests for the TextTank subtitle styles ("line" and "stream") and live style switching."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import text_tank  # noqa: E402
from text_tank import STYLES, TextTank, split_words  # noqa: E402


class StyleSwitchTests(unittest.TestCase):
    def test_default_is_auto_and_unknown_falls_back(self):
        self.assertEqual(TextTank().style(), "auto")
        self.assertEqual(TextTank(style="line").style(), "line")
        self.assertEqual(TextTank(style="stream").style(), "stream")
        self.assertEqual(TextTank(style="klingon").style(), "auto")
        self.assertEqual(STYLES, ("auto", "line", "stream"))

    def test_set_style_validates_and_reports_change(self):
        t = TextTank()
        self.assertTrue(t.set_style("line"))
        self.assertEqual(t.style(), "line")
        self.assertEqual(t.snapshot()["style"], "line")
        self.assertFalse(t.set_style("line"))  # unchanged
        self.assertFalse(t.set_style("klingon"))  # unknown -> ignored
        self.assertFalse(t.set_style(""))
        self.assertEqual(t.style(), "line")
        self.assertTrue(t.set_style("stream"))
        self.assertTrue(t.set_style("auto"))

    def test_set_style_keeps_queue_and_repeat_memory(self):
        t = TextTank(duplicate=0.85, memory_ttl=60)
        line = "I never thought it would end like this."
        self.assertEqual(t.feed(line), line)
        self.assertTrue(t.set_style("line"))
        self.assertEqual(t.queue_size(), 1)  # queued line kept
        self.assertIsNone(t.feed(line))  # already spoken -> not repeated in the new style
        self.assertIsNone(t.feed(line))
        self.assertEqual(t.take(), line)

    def test_set_style_drops_held_pending_text(self):
        t = TextTank(style="line")
        t.feed("Ugh, not again")  # pending (1 of 2 stable frames)
        self.assertEqual(t.snapshot()["pending"], "Ugh, not again")
        t.set_style("stream")
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertEqual(t.queue_size(), 0)

    def test_clear_resets_stream_state_and_counts_held_word(self):
        t = TextTank(style="stream")
        t.feed("Ugh,")  # held pending word
        self.assertEqual(t.snapshot()["pending"], "Ugh,")
        self.assertEqual(t.clear(), 1)
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertEqual(t.queue_size(), 0)
        # the same word can be spoken again after Latest Subtitle
        self.assertEqual(t.feed("Ugh, not"), "Ugh,")


class LineStyleTests(unittest.TestCase):
    def test_full_line_queued_after_two_stable_frames_without_punctuation(self):
        t = TextTank(style="line", stable_frames=2)
        line = "Ugh, not again"
        self.assertIsNone(t.feed(line, [0.95]))  # first sighting -> pending
        self.assertEqual(t.snapshot()["pending"], line)
        self.assertEqual(t.feed(line, [0.95]), line)  # second sighting -> queued, no 6 s wait
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertIsNone(t.feed(line, [0.95]))  # paused on the same line -> not repeated

    def test_sentence_ending_line_queued_on_first_confident_frame(self):
        t = TextTank(style="line")
        line = "ငါ ဒီမှာ ရှိတယ်။"
        self.assertEqual(t.feed(line, [0.95]), line)

    def test_low_score_sentence_needs_a_second_frame(self):
        t = TextTank(style="line")
        line = "ငါ ဒီမှာ ရှိတယ်။"
        self.assertIsNone(t.feed(line, [0.5]))  # low score, first sighting -> held
        self.assertEqual(t.feed(line, [0.5]), line)  # confirmed by the previous frame
        self.assertEqual(t.queue_size(), 1)

    def test_two_line_frame_is_one_subtitle_block(self):
        t = TextTank(style="line")
        block = "We don't have much time left\nThe police will be here any second."
        out = t.feed(block, [0.95, 0.95])
        self.assertEqual(out, "We don't have much time left The police will be here any second.")
        self.assertEqual(t.queue_size(), 1)

    def test_two_line_block_without_punctuation_queued_after_two_frames(self):
        t = TextTank(style="line")
        block = "ငါ ဒီမှာ\nရှိတယ်"
        self.assertIsNone(t.feed(block, [0.95, 0.95]))
        self.assertEqual(t.feed(block, [0.95, 0.95]), "ငါ ဒီမှာ ရှိတယ်")

    def test_replaced_line_is_flushed_then_new_line_queued(self):
        t = TextTank(style="line", stable_frames=3)
        a, b = "ငါ ဒီမှာ ရှိတယ်", "မင်း ဘယ်မှာလဲ"
        self.assertIsNone(t.feed(a, [0.95]))
        self.assertIsNone(t.feed(a, [0.95]))
        # replaced before 3 frames: a confident, sentence-like block is still flushed
        out = t.feed(b, [0.95])
        self.assertEqual(out, a)
        self.assertEqual(t.snapshot()["pending"], b)
        self.assertIsNone(t.feed(b, [0.95]))
        self.assertEqual(t.feed(b, [0.95]), b)
        self.assertEqual(t.snapshot()["queue"], [a, b])

    def test_blank_screen_flushes_held_block(self):
        t = TextTank(style="line", stable_frames=3)
        line = "ငါ ဒီမှာ ရှိတယ်"
        self.assertIsNone(t.feed(line, [0.95]))
        self.assertIsNone(t.feed(line, [0.95]))
        self.assertEqual(t.feed("", []), line)  # confident, sentence-like, stable 2 -> queued
        self.assertEqual(t.snapshot()["pending"], "")

    def test_low_score_one_frame_flash_is_dropped(self):
        t = TextTank(style="line")
        self.assertIsNone(t.feed("ငါ ဒီမှာ ရှိတယ်", [0.5]))
        self.assertIsNone(t.feed("", []))
        self.assertEqual(t.queue_size(), 0)

    def test_auto_style_keeps_its_six_second_stall_for_unpunctuated_lines(self):
        t = TextTank(style="auto", stable_frames=2, tail_frames=18)
        line = "ဒီညမှာ မိုးရွာမယ်လို့ သတင်းရတယ်"
        self.assertIsNone(t.feed(line, [0.95]))
        self.assertIsNone(t.feed(line, [0.95]))  # auto: still held on screen
        self.assertEqual(t.snapshot()["pending"], line)


class SplitWordsTests(unittest.TestCase):
    def test_splits_on_spaces_and_keeps_punctuation_with_its_word(self):
        self.assertEqual(split_words("Ugh, not again."), ["Ugh,", "not", "again."])
        self.assertEqual(split_words("ငါ ဒီမှာ ရှိတယ်။"), ["ငါ", "ဒီမှာ", "ရှိတယ်။"])

    def test_punctuation_only_tokens_stick_to_a_neighbour(self):
        self.assertEqual(split_words("… hello world"), ["… hello", "world"])
        self.assertEqual(split_words("well - ok"), ["well -", "ok"])
        self.assertEqual(split_words("hello …"), ["hello …"])
        self.assertEqual(split_words("   "), [])


class StreamStyleTests(unittest.TestCase):
    def test_each_word_is_queued_when_its_space_appears(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Ugh,"))  # only the first word: still being typed
        self.assertEqual(t.snapshot()["pending"], "Ugh,")
        self.assertEqual(t.feed("Ugh, not"), "Ugh,")  # space after "Ugh," -> read it now
        self.assertEqual(t.snapshot()["pending"], "not")
        self.assertEqual(t.feed("Ugh, not again"), "not")
        self.assertEqual(t.feed("Ugh, not again."), "again.")  # sentence end -> read at once
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertEqual(t.snapshot()["queue"], ["Ugh,", "not", "again."])
        self.assertEqual(t.snapshot()["spoken"], ["Ugh,", "not", "again."])

    def test_paused_caption_is_not_read_twice(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Ugh,"))
        self.assertEqual(t.feed("Ugh, not"), "Ugh,")
        for _ in range(4):
            self.assertIsNone(t.feed("Ugh, not"))  # nothing new -> nothing queued
        self.assertEqual(t.snapshot()["queue"], ["Ugh,"])

    def test_a_jumping_frame_queues_every_word_once(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        out = t.feed("Ugh, not again. I think")
        self.assertEqual(out, "Ugh, not again.\nI")  # sentence chunks, nothing skipped
        self.assertEqual(t.snapshot()["queue"], ["Ugh, not again.", "I"])
        self.assertEqual(t.snapshot()["pending"], "think")  # last word waits for its space
        self.assertEqual(t.feed("Ugh, not again. I think so."), "think so.")  # sentence end
        self.assertEqual(t.snapshot()["pending"], "")

    def test_low_score_first_frame_waits_for_confirmation(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Ugh, not", [0.5]))  # not confirmed yet -> whole text pending
        self.assertEqual(t.snapshot()["pending"], "Ugh, not")
        self.assertEqual(t.feed("Ugh, not", [0.5]), "Ugh,")  # confirmed by previous frame
        self.assertEqual(t.snapshot()["pending"], "not")

    def test_scrolled_window_keeps_overlap_and_reads_only_new_words(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Ugh,"))
        self.assertEqual(t.feed("Ugh, not"), "Ugh,")
        self.assertEqual(t.feed("Ugh, not again."), "not again.")
        # the caption scrolls: the finished line moves up, the next one starts below it
        self.assertIsNone(t.feed("not again. I"))
        self.assertEqual(t.feed("not again. I think"), "I")
        self.assertEqual(t.feed("I think so."), "think so.")
        self.assertEqual(t.snapshot()["queue"], ["Ugh,", "not again.", "I", "think so."])

    def test_blank_screen_flushes_the_pending_word(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Ugh,", [0.95]))
        self.assertEqual(t.feed("", []), "Ugh,")
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertIsNone(t.feed("", []))  # nothing left to flush

    def test_low_score_one_frame_word_is_dropped_on_blank(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Ugh,", [0.4]))
        self.assertIsNone(t.feed("", []))
        self.assertEqual(t.queue_size(), 0)

    def test_unrelated_caption_flushes_the_pending_word_first(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("Ugh, not"), "Ugh,")  # pending "not"
        out = t.feed("Something else entirely")
        self.assertEqual(out, "not\nSomething else")  # pending word first, then the new words
        self.assertEqual(t.snapshot()["queue"], ["Ugh,", "not", "Something else"])
        self.assertEqual(t.snapshot()["pending"], "entirely")

    def test_myanmar_words_are_queued_at_spaces_and_sentence_end(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("ငါ"))
        self.assertEqual(t.feed("ငါ ဒီမှာ"), "ငါ")
        self.assertEqual(t.feed("ငါ ဒီမှာ ရှိတယ်။"), "ဒီမှာ ရှိတယ်။")
        self.assertEqual(t.snapshot()["queue"], ["ငါ", "ဒီမှာ ရှိတယ်။"])

    def test_stall_timeout_queues_the_last_word(self):
        t = TextTank(style="stream", stream_stall_ms=800, stream_max_wait_ms=60000)
        with mock.patch.object(text_tank.time, "monotonic", return_value=100.0):
            self.assertIsNone(t.feed("Ugh,"))
        with mock.patch.object(text_tank.time, "monotonic", return_value=100.5):
            self.assertIsNone(t.feed("Ugh,"))  # only 0.5 s unchanged -> still waiting
        with mock.patch.object(text_tank.time, "monotonic", return_value=100.9):
            self.assertEqual(t.feed("Ugh,"), "Ugh,")  # 0.9 s unchanged -> the caption finished
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertIsNone(t.feed("Ugh,"))  # already spoken

    def test_growing_word_resets_the_stall_timer(self):
        t = TextTank(style="stream", stream_stall_ms=800, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("Ugh, n"), "Ugh,")  # "Ugh," finished, "n" held pending
        with mock.patch.object(text_tank.time, "monotonic", return_value=100.6):
            self.assertIsNone(t.feed("Ugh, no"))  # grew -> stall timer restarts
        with mock.patch.object(text_tank.time, "monotonic", return_value=101.0):
            self.assertIsNone(t.feed("Ugh, not"))  # only 0.4 s since it grew
        with mock.patch.object(text_tank.time, "monotonic", return_value=101.9):
            self.assertEqual(t.feed("Ugh, not"), "not")  # 0.9 s unchanged -> done

    def test_max_wait_caps_a_word_that_keeps_changing(self):
        t = TextTank(style="stream", stream_stall_ms=800, stream_max_wait_ms=1000)
        clock = [200.0]
        with mock.patch.object(text_tank.time, "monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(t.feed("Ugh, n"), "Ugh,")  # pending "n" since 200.0
            clock[0] = 200.3
            self.assertIsNone(t.feed("Ugh, nx"))  # grows
            clock[0] = 200.6
            self.assertIsNone(t.feed("Ugh, nxt"))  # grows
            clock[0] = 200.9
            self.assertIsNone(t.feed("Ugh, nxte"))  # grows
            clock[0] = 201.2
            self.assertEqual(t.feed("Ugh, nxtew"), "nxtew")  # 1.2 s > max wait -> queued anyway
        self.assertEqual(t.snapshot()["pending"], "")

    def test_english_apostrophes_and_contractions_stay_whole(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("We don't"), "We")  # "We" done, "don't" still held
        self.assertEqual(t.snapshot()["pending"], "don't")
        self.assertEqual(t.feed("We don't have"), "don't")  # contraction stays one word
        self.assertEqual(t.feed("We don't have much"), "have")
        self.assertEqual(t.snapshot()["queue"], ["We", "don't", "have"])
        self.assertEqual(t.snapshot()["pending"], "much")

    def test_switching_to_stream_mid_sentence_does_not_repeat(self):
        t = TextTank(duplicate=0.85, memory_ttl=60)
        line = "I never thought it would end like this."
        self.assertEqual(t.feed(line), line)  # auto style spoke the whole sentence
        self.assertTrue(t.set_style("stream"))
        self.assertIsNone(t.feed(line))  # same caption on screen -> not spoken again
        self.assertEqual(t.queue_size(), 1)


class StreamRobustnessTests(unittest.TestCase):
    """OCR misreads / repeated frames in word-by-word mode: no repeats, no garbled words."""

    def test_misread_pending_word_keeps_the_first_reading(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("Ugh, not"), "Ugh,")  # pending "not"
        self.assertIsNone(t.feed("Ugh, nat"))  # OCR misread the pending word: nothing new
        self.assertEqual(t.snapshot()["pending"], "not")  # first reading kept
        # the space after the word appears: speak "not" (not "nat"), then the next word
        self.assertEqual(t.feed("Ugh, nat again."), "not\nagain.")
        self.assertEqual(t.snapshot()["queue"], ["Ugh,", "not", "again."])
        self.assertEqual(t.snapshot()["pending"], "")

    def test_misread_word_in_overlap_does_not_repeat_committed_words(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("I think so."), "I think so.")
        # OCR misreads "think" -> "thlnk" while the sentence is still on screen: only the new word
        self.assertEqual(t.feed("I thlnk so. today we"), "today")
        self.assertEqual(t.feed("I thlnk so. today we go."), "we go.")
        self.assertEqual(t.snapshot()["queue"], ["I think so.", "today", "we go."])

    def test_fuzzy_overlap_without_spaces_keeps_myanmar_stream(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("ငါ ဒီမှာ ရှိတယ်။"), "ငါ ဒီမှာ ရှိတယ်။")
        # a misread character in the still-visible text must not queue the whole window again
        self.assertIsNone(t.feed("ငါ ဒီမာ ရှိတယ်။"))
        self.assertEqual(t.queue_size(), 1)

    def test_repeated_window_makes_a_low_score_pending_word_stable(self):
        t = TextTank(style="stream", stream_stall_ms=800, stream_max_wait_ms=60000)
        with mock.patch.object(text_tank.time, "monotonic", return_value=300.0):
            self.assertIsNone(t.feed("Ugh,", [0.5]))  # low score, 1 frame -> pending
        with mock.patch.object(text_tank.time, "monotonic", return_value=300.5):
            self.assertIsNone(t.feed("Ugh,", [0.5]))  # same window again -> stable (2), still < stall
        self.assertEqual(t.snapshot()["stable"], 2)
        with mock.patch.object(text_tank.time, "monotonic", return_value=300.9):
            self.assertEqual(t.feed("Ugh,", [0.5]), "Ugh,")  # stalled + stable -> queued

    def test_low_confidence_one_frame_word_replaced_by_new_caption_is_dropped(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Ugh,", [0.4]))  # one low-confidence frame: never confirmed
        self.assertEqual(t.feed("Something else", [0.95]), "Something")
        self.assertEqual(t.snapshot()["queue"], ["Something"])  # "Ugh," was not spoken
        self.assertEqual(t.snapshot()["pending"], "else")

    def test_slow_ocr_accepts_one_confident_frame(self):
        # at 1 fps waiting for a second frame costs a whole second: a good single frame counts
        slow = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000, frame_interval=1.0)
        self.assertEqual(slow.feed("We don't", [0.8]), "We")
        self.assertEqual(slow.snapshot()["pending"], "don't")
        normal = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000, frame_interval=0.5)
        self.assertIsNone(normal.feed("We don't", [0.8]))  # fast OCR: wait for the next frame
        self.assertEqual(normal.snapshot()["pending"], "We don't")

    def test_flushed_word_joins_the_stream_memory(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("Ugh, not"), "Ugh,")  # pending "not"
        # the caption jumps to a new line: "not" is flushed, then the new words are read
        self.assertEqual(t.feed("Something else entirely"), "not\nSomething else")
        self.assertEqual(t.snapshot()["queue"], ["Ugh,", "not", "Something else"])

    def test_short_word_repeated_later_in_the_stream_is_queued(self):
        t = TextTank(style="stream", duplicate=0.85, memory_ttl=60,
                     stream_stall_ms=5000, stream_max_wait_ms=60000)
        clock = [100.0]
        with mock.patch.object(text_tank.time, "monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(t.feed("We don't", [0.95]), "We")
            clock[0] = 103.0  # 3 s later the same short word is a new word
            self.assertEqual(t.feed("We don't have we go", [0.95]), "don't have we")
        self.assertEqual(t.snapshot()["queue"], ["We", "don't have we"])
        self.assertEqual(t.snapshot()["pending"], "go")


if __name__ == "__main__":
    unittest.main()

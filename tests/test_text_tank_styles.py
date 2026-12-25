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
from text_tank import STYLES, TextTank, split_phrases  # noqa: E402


class StyleSwitchTests(unittest.TestCase):
    def test_default_is_line_and_unknown_falls_back(self):
        self.assertEqual(TextTank().style(), "line")
        self.assertEqual(TextTank(style="line").style(), "line")
        self.assertEqual(TextTank(style="stream").style(), "stream")
        self.assertEqual(TextTank(style="klingon").style(), "line")
        self.assertEqual(TextTank(style="auto").style(), "line")  # the old default is gone -> Line
        self.assertEqual(STYLES, ("line", "stream"))

    def test_set_style_validates_and_reports_change(self):
        t = TextTank()
        self.assertEqual(t.style(), "line")
        self.assertEqual(t.snapshot()["style"], "line")
        self.assertFalse(t.set_style("line"))  # unchanged
        self.assertFalse(t.set_style("auto"))  # removed style -> ignored
        self.assertFalse(t.set_style("klingon"))  # unknown -> ignored
        self.assertFalse(t.set_style(""))
        self.assertEqual(t.style(), "line")
        self.assertTrue(t.set_style("stream"))
        self.assertEqual(t.style(), "stream")
        self.assertEqual(t.snapshot()["style"], "stream")
        self.assertTrue(t.set_style("line"))
        self.assertEqual(t.style(), "line")

    def test_set_style_keeps_queue_and_repeat_memory(self):
        t = TextTank(duplicate=0.85, memory_ttl=60)
        line = "I never thought it would end like this."
        self.assertEqual(t.feed(line), line)  # line style queued the whole sentence
        self.assertTrue(t.set_style("stream"))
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

    def test_clear_resets_stream_state_and_counts_held_phrase(self):
        t = TextTank(style="stream")
        t.feed("Ugh, not")  # held unfinished phrase (no punctuation yet)
        self.assertEqual(t.snapshot()["pending"], "Ugh, not")
        self.assertEqual(t.clear(), 1)
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertEqual(t.queue_size(), 0)
        # the same phrase can be spoken again after Latest Subtitle
        self.assertEqual(t.feed("Ugh, not again."), "Ugh, not again.")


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


class LineScreenMemoryTests(unittest.TestCase):
    """Line style: a block still on screen is never queued again, however long it stays."""

    def _run(self, t, clock, frames):
        """Feed (time, text) frames with a mocked monotonic clock; return queued lines."""
        queued = []
        with mock.patch.object(text_tank.time, "monotonic", side_effect=lambda: clock[0]):
            for at, text in frames:
                clock[0] = at
                out = t.feed(text, [0.95])
                if out:
                    queued.append(out)
        return queued

    def test_static_caption_read_once_over_thirty_seconds(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        line = "Stay right where you are."
        frames = [(float(sec), line) for sec in range(0, 31)]
        queued = self._run(t, [0.0], frames)
        self.assertEqual(queued, [line])  # read at t=0 only, not at t=11 / t=22

    def test_static_unpunctuated_caption_read_once_over_thirty_seconds(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        line = "ငါ ဒီမှာ ရှိတယ်"  # no closing punctuation -> queued after stable_frames (t=1)
        frames = [(float(sec), line) for sec in range(0, 31)]
        self.assertEqual(self._run(t, [0.0], frames), [line])

    def test_static_burmese_sentence_read_once_over_thirty_seconds(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        line = "ငါ ဒီမှာ ရှိတယ်။"  # sentence-ending -> queued on the first frame
        frames = [(float(sec), line) for sec in range(0, 31)]
        self.assertEqual(self._run(t, [0.0], frames), [line])

    def test_ocr_jitter_variant_of_visible_block_is_not_reread(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        clean = "Stay right where you are."
        jitter = "Stay right where you arc."  # one OCR character off
        frames = [(0.0, clean), (15.0, jitter), (20.0, clean), (25.0, jitter)]
        self.assertEqual(self._run(t, [0.0], frames), [clean])

    def test_single_blank_glitch_keeps_the_block(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        line = "Stay right where you are."
        frames = [(0.0, line), (15.0, ""), (16.0, line)]
        self.assertEqual(self._run(t, [0.0], frames), [line])

    def test_two_blank_frames_then_the_same_caption_is_read_again(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        line = "Stay right where you are."
        frames = [(0.0, line), (15.0, ""), (16.0, ""), (17.0, line), (18.0, line)]
        self.assertEqual(self._run(t, [0.0], frames), [line, line])

    def test_flushed_block_is_remembered_while_it_flickers(self):
        t = TextTank(style="line", stable_frames=3, duplicate=0.85, memory_ttl=10.0)
        line = "ဒီညမှာ မိုးရွာမယ်လို့ သတင်းရတယ်"  # unpunctuated: flushed when it vanishes
        frames = [(0.0, line), (1.0, line), (2.0, ""), (15.0, line)]
        self.assertEqual(self._run(t, [0.0], frames), [line])  # flush on blank, glitch re-show ignored

    def test_clear_allows_the_same_visible_block_to_be_read_again(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        line = "Stay right where you are."
        with mock.patch.object(text_tank.time, "monotonic", return_value=0.0):
            self.assertEqual(t.feed(line, [0.95]), line)
            t.clear()
            self.assertEqual(t.feed(line, [0.95]), line)  # READ off -> READ on: read again

    def test_style_switch_forgets_the_visible_block(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        line = "Stay right where you are."
        clock = [0.0]
        with mock.patch.object(text_tank.time, "monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(t.feed(line, [0.95]), line)
            clock[0] = 5.0
            t.set_style("stream")
            t.set_style("line")
            clock[0] = 15.0
            self.assertEqual(t.feed(line, [0.95]), line)

    def test_a_new_block_replaces_the_remembered_one(self):
        t = TextTank(style="line", duplicate=0.85, memory_ttl=10.0)
        a, b = "Stay right where you are.", "Open the door now."
        frames = [(0.0, a), (1.0, a), (2.0, b), (3.0, b), (15.0, b)]
        self.assertEqual(self._run(t, [0.0], frames), [a, b])

class PhraseSplitTests(unittest.TestCase):
    """Sentence boundaries of Phrase mode (English . ! ? … and Burmese ။ ၊)."""

    def test_english_sentence_cut_and_remainder(self):
        self.assertEqual(split_phrases("Ugh, not again. I think"),
                         (["Ugh, not again."], "I think"))
        self.assertEqual(split_phrases("I think so. We go now. And"),
                         (["I think so.", "We go now."], "And"))
        self.assertEqual(split_phrases("Run! Wait... What? ok"),
                         (["Run!", "Wait...", "What?"], "ok"))
        self.assertEqual(split_phrases("No punctuation here"), ([], "No punctuation here"))

    def test_decimals_and_abbreviations_are_not_cuts(self):
        self.assertEqual(split_phrases("It costs 3.5 dollars. Mr. Smith went home."),
                         (["It costs 3.5 dollars.", "Mr. Smith went home."], ""))
        self.assertEqual(split_phrases("The U.S. Army is here. Next"),
                         (["The U.S. Army is here."], "Next"))
        self.assertEqual(split_phrases("J. K. Rowling wrote it. Yes"),
                         (["J. K. Rowling wrote it."], "Yes"))
        self.assertEqual(split_phrases("I saw example.com today. Ok"),
                         (["I saw example.com today."], "Ok"))
        self.assertEqual(split_phrases("He said \"Stop.\" Then left."),
                         (["He said \"Stop.\"", "Then left."], ""))

    def test_burmese_cuts_at_sentence_and_clause_marks(self):
        self.assertEqual(
            split_phrases("ငါ ဒီမှာ ရှိတယ်။ မင်း ဘယ်မှာလဲ။ ငါ"),
            (["ငါ ဒီမှာ ရှိတယ်။", "မင်း ဘယ်မှာလဲ။"], "ငါ"),
        )
        self.assertEqual(
            split_phrases("ငါ ဒီမှာ၊ မင်း ဘယ်မှာ။"),
            (["ငါ ဒီမှာ၊", "မင်း ဘယ်မှာ။"], ""),
        )


class StreamStyleTests(unittest.TestCase):
    """Phrase mode (style "stream"): rolling captions are collected and read sentence by sentence."""

    def test_phrase_is_collected_until_a_sentence_ends(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("I think"))  # no punctuation yet: held in the buffer
        self.assertEqual(t.snapshot()["pending"], "I think")
        self.assertIsNone(t.feed("I think so"))  # phrase grew, still unfinished
        self.assertEqual(t.snapshot()["pending"], "I think so")
        self.assertEqual(t.feed("I think so. We"), "I think so.")  # cut at '.', "We" held
        self.assertEqual(t.snapshot()["pending"], "We")
        self.assertEqual(t.feed("I think so. We go now."), "We go now.")
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertEqual(t.snapshot()["queue"], ["I think so.", "We go now."])

    def test_several_sentences_in_one_window_are_queued_in_order(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        out = t.feed("First one. Second one! Third")
        self.assertEqual(out, "First one.\nSecond one!")
        self.assertEqual(t.snapshot()["pending"], "Third")
        self.assertEqual(t.snapshot()["queue"], ["First one.", "Second one!"])

    def test_scrolling_window_accumulates_the_whole_phrase(self):
        # YouTube rolling captions: the lower line fills up and scrolls to the top; the window
        # only shows part of the sentence, the buffer keeps the whole phrase
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("the quick brown"))
        self.assertIsNone(t.feed("the quick brown fox jumps"))
        self.assertIsNone(t.feed("brown fox jumps over the"))  # scrolled up, bottom fills
        self.assertEqual(t.snapshot()["pending"], "the quick brown fox jumps over the")
        self.assertIsNone(t.feed("fox jumps over the lazy dog"))
        self.assertEqual(t.snapshot()["pending"], "the quick brown fox jumps over the lazy dog")
        self.assertEqual(t.feed("the lazy dog."), "the quick brown fox jumps over the lazy dog.")
        self.assertEqual(t.snapshot()["pending"], "")

    def test_scrolled_window_past_queued_sentence_continues_pending_phrase(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("I think so. We go now"), "I think so.")
        # the window scrolls past the queued sentence; the unfinished phrase is still the same
        self.assertEqual(t.feed("We go now. Next part"), "We go now.")
        self.assertEqual(t.snapshot()["pending"], "Next part")
        self.assertEqual(t.snapshot()["queue"], ["I think so.", "We go now."])

    def test_burmese_phrases_cut_at_punctuation(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("ငါ ဒီမှာ ရှိတယ်။"), "ငါ ဒီမှာ ရှိတယ်။")
        self.assertIsNone(t.feed("ငါ ဒီမှာ ရှိတယ်။ မင်း ဘယ်မှာ"))
        self.assertEqual(t.snapshot()["pending"], "မင်း ဘယ်မှာ")
        self.assertEqual(t.feed("ငါ ဒီမှာ ရှိတယ်။ မင်း ဘယ်မှာလဲ။"), "မင်း ဘယ်မှာလဲ။")
        # a clause comma '၊' is also a cut
        t2 = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t2.feed("ငါ ဒီမှာ၊ မင်း ဘယ်မှာ။"), "ငါ ဒီမှာ၊\nမင်း ဘယ်မှာ။")

    def test_paused_caption_is_not_read_twice(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("Ugh, not again."), "Ugh, not again.")
        for _ in range(4):
            self.assertIsNone(t.feed("Ugh, not again."))  # nothing new -> nothing queued
        self.assertEqual(t.queue_size(), 1)

    def test_unpunctuated_phrase_flushes_on_blank(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Oh no", [0.95]))
        self.assertEqual(t.feed("", []), "Oh no")  # caption vanished without punctuation
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertIsNone(t.feed("", []))  # nothing left to flush

    def test_low_score_one_frame_phrase_is_dropped_on_blank(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Oh no", [0.4]))
        self.assertIsNone(t.feed("", []))
        self.assertEqual(t.queue_size(), 0)

    def test_unrelated_caption_flushes_phrase_then_starts_new(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Oh no", [0.95]))
        out = t.feed("Something else entirely", [0.95])
        self.assertEqual(out, "Oh no")  # old phrase first, new caption starts fresh
        self.assertEqual(t.snapshot()["pending"], "Something else entirely")
        self.assertEqual(t.feed("Something else entirely.", [0.95]), "Something else entirely.")
        self.assertEqual(t.snapshot()["queue"], ["Oh no", "Something else entirely."])

    def test_stall_timeout_flushes_an_unpunctuated_phrase(self):
        t = TextTank(style="stream", stream_stall_ms=800, stream_max_wait_ms=60000)
        with mock.patch.object(text_tank.time, "monotonic", return_value=100.0):
            self.assertIsNone(t.feed("Oh no"))
        with mock.patch.object(text_tank.time, "monotonic", return_value=100.5):
            self.assertIsNone(t.feed("Oh no"))  # only 0.5 s unchanged -> still waiting
        with mock.patch.object(text_tank.time, "monotonic", return_value=100.9):
            self.assertEqual(t.feed("Oh no"), "Oh no")  # 0.9 s unchanged -> caption finished
        self.assertEqual(t.snapshot()["pending"], "")
        self.assertIsNone(t.feed("Oh no"))  # already spoken

    def test_growing_phrase_resets_the_stall_timer(self):
        t = TextTank(style="stream", stream_stall_ms=800, stream_max_wait_ms=60000)
        clock = [100.0]
        with mock.patch.object(text_tank.time, "monotonic", side_effect=lambda: clock[0]):
            self.assertIsNone(t.feed("Oh"))
            clock[0] = 100.6
            self.assertIsNone(t.feed("Oh no"))  # grew -> stall timer restarts
            clock[0] = 101.0
            self.assertIsNone(t.feed("Oh no way"))  # only 0.4 s since it grew
            clock[0] = 101.9
            self.assertEqual(t.feed("Oh no way"), "Oh no way")  # 0.9 s unchanged -> done

    def test_long_unpunctuated_phrase_is_cut_at_word_limit_or_comma(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000,
                     phrase_max_words=6, phrase_max_chars=120)
        out = t.feed("one two three four five six seven eight")
        self.assertEqual(out, "one two three four five six")
        self.assertEqual(t.snapshot()["pending"], "seven eight")
        t2 = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000,
                      phrase_max_words=8, phrase_max_chars=40)
        self.assertEqual(t2.feed("this is a long phrase, and it keeps going on and on"),
                         "this is a long phrase,")
        self.assertEqual(t2.snapshot()["pending"], "and it keeps going on and on")

    def test_max_wait_caps_a_phrase_that_keeps_growing(self):
        t = TextTank(style="stream", stream_stall_ms=800, stream_max_wait_ms=1000)
        clock = [200.0]
        with mock.patch.object(text_tank.time, "monotonic", side_effect=lambda: clock[0]):
            self.assertIsNone(t.feed("Okay"))
            clock[0] = 200.4
            self.assertIsNone(t.feed("Okay then"))
            clock[0] = 200.8
            self.assertIsNone(t.feed("Okay then we"))
            clock[0] = 201.2
            self.assertEqual(t.feed("Okay then we go"), "Okay then we go")  # > 1 s open -> flushed
        self.assertEqual(t.snapshot()["pending"], "")

    def test_ocr_misread_is_corrected_while_the_phrase_is_still_visible(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("I thlnk so", [0.95]))
        self.assertEqual(t.snapshot()["pending"], "I thlnk so")
        # the next frame reads the same phrase correctly: the newest reading replaces it
        self.assertEqual(t.feed("I think so.", [0.95]), "I think so.")
        self.assertEqual(t.snapshot()["queue"], ["I think so."])

    def test_misread_word_in_scrolled_overlap_does_not_repeat_queued_sentence(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertEqual(t.feed("I think so. We go now."), "I think so.\nWe go now.")
        # OCR misreads "think" -> "thlnk" while the old sentence is still on screen
        self.assertIsNone(t.feed("I thlnk so. We go now."))
        self.assertEqual(t.feed("I thlnk so. We go now. Next."), "Next.")
        self.assertEqual(t.snapshot()["queue"], ["I think so.", "We go now.", "Next."])

    def test_switching_to_stream_mid_sentence_does_not_repeat(self):
        t = TextTank(duplicate=0.85, memory_ttl=60)
        line = "I never thought it would end like this."
        self.assertEqual(t.feed(line), line)  # line style spoke the whole sentence
        self.assertTrue(t.set_style("stream"))
        self.assertIsNone(t.feed(line))  # same caption on screen -> not spoken again
        self.assertEqual(t.queue_size(), 1)


class StreamRobustnessTests(unittest.TestCase):
    """Phrase mode edge cases: confirmation, slow OCR, low-confidence frames."""

    def test_slow_ocr_accepts_one_confident_frame(self):
        # at 1 fps waiting for a second frame costs a whole second: a good single frame counts
        slow = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000, frame_interval=1.0)
        self.assertEqual(slow.feed("We don't go.", [0.8]), "We don't go.")
        normal = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000, frame_interval=0.5)
        self.assertIsNone(normal.feed("We don't go.", [0.8]))  # fast OCR: wait for the next frame
        self.assertEqual(normal.snapshot()["pending"], "We don't go.")
        self.assertEqual(normal.feed("We don't go.", [0.8]), "We don't go.")  # second frame confirms

    def test_low_confidence_one_frame_phrase_replaced_by_new_caption_is_dropped(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Oh no", [0.4]))  # one low-confidence frame: never confirmed
        self.assertEqual(t.feed("Something else.", [0.95]), "Something else.")
        self.assertEqual(t.snapshot()["queue"], ["Something else."])  # "Oh no" was not spoken

    def test_repeated_window_confirms_a_low_score_phrase(self):
        t = TextTank(style="stream", stream_stall_ms=5000, stream_max_wait_ms=60000)
        self.assertIsNone(t.feed("Oh no", [0.5]))
        self.assertIsNone(t.feed("Oh no", [0.5]))  # second frame confirms it (no cut yet)
        self.assertEqual(t.feed("", []), "Oh no")  # caption vanished -> flushed


if __name__ == "__main__":
    unittest.main()

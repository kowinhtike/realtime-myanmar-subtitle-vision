"""Tests for translator.VoxNexusTranslator (stdlib unittest, no real model needed).

A small fake `voxnexus-mt-cli` speaks the same protocol as the real engine:
one input line on stdin -> one NUL-terminated translation on stdout.
"""
import os
import stat
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from translator import TranslationError, VoxNexusTranslator  # noqa: E402

FAKE_CLI = textwrap.dedent("""\
    #!/usr/bin/env python3
    import sys, time
    for raw in sys.stdin:
        line = raw.rstrip("\\n")
        if line == "CRASH":
            sys.exit(1)
        if line == "SLOW":
            time.sleep(5)
        out = "\\u1019\\u103c\\u1014\\u103a\\u1019\\u102c " + line.upper()   # "မြန်မာ " + upper
        sys.stdout.buffer.write(out.encode("utf-8") + b"\\x00")
        sys.stdout.buffer.flush()
""")


class TranslatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.binary = base / "fake-cli"
        self.binary.write_text(FAKE_CLI, encoding="utf-8")
        self.binary.chmod(self.binary.stat().st_mode | stat.S_IEXEC)
        self.model = base / "model.gguf"
        self.model.write_bytes(b"GGUF")

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, **kw):
        tr = VoxNexusTranslator(model=self.model, binary=self.binary, **kw)
        self.addCleanup(tr.close)
        return tr

    def test_command_uses_engine_flags(self):
        tr = self.make(threads=4)
        cmd = tr.command()
        self.assertEqual(cmd[0], str(self.binary))
        self.assertIn("--output-nul", cmd)
        self.assertEqual(cmd[cmd.index("-s") + 1], "eng_Latn")
        self.assertEqual(cmd[cmd.index("-t") + 1], "mya_Mymr")
        self.assertEqual(cmd[cmd.index("-th") + 1], "4")

    def test_translate_one_line(self):
        tr = self.make()
        self.assertEqual(tr.translate("Where are you going?"), "မြန်မာ WHERE ARE YOU GOING?")

    def test_engine_stays_alive_between_lines(self):
        tr = self.make()
        tr.translate("one")
        first = tr._proc
        tr.translate("two")
        self.assertIs(tr._proc, first)  # same process: model loaded once

    def test_translate_lines_line_by_line(self):
        tr = self.make()
        out = tr.translate_lines("one\n\ntwo")
        self.assertEqual(out, "မြန်မာ ONE\nမြန်မာ TWO")

    def test_translate_lines_skips_single_letter_noise(self):
        tr = self.make()
        # "S" was a stray OCR glyph above the subtitle: not worth a spoken fragment
        self.assertEqual(tr.translate_lines("S\nTiddalik, with a swollen belly,\np\n♪"), "မြန်မာ TIDDALIK, WITH A SWOLLEN BELLY,")

    def test_myanmar_text_passes_through_untouched(self):
        tr = self.make()
        self.assertEqual(tr.translate("မင်း ဘယ်သွားနေတာလဲ။"), "မင်း ဘယ်သွားနေတာလဲ။")
        self.assertIsNone(tr._proc)  # engine never started for already-Burmese text

    def test_empty_text(self):
        tr = self.make()
        self.assertEqual(tr.translate("   \n "), "")
        self.assertEqual(tr.translate_lines(""), "")

    def test_crash_is_retried_once_then_raises(self):
        tr = self.make()
        with self.assertRaises(TranslationError):
            tr.translate("CRASH")
        self.assertEqual(tr.translate("ok"), "မြန်မာ OK")  # a fresh engine takes over

    def test_timeout_raises_and_engine_recovers(self):
        tr = self.make(timeout=0.3)
        with self.assertRaises(TranslationError):
            tr.translate("SLOW")
        self.assertEqual(tr.translate("ok"), "မြန်မာ OK")

    def test_missing_binary_raises_translation_error(self):
        tr = VoxNexusTranslator(model=self.model, binary=Path(self.tmp.name) / "nope")
        with self.assertRaises(TranslationError):
            tr.translate("hello")

    def test_missing_model_raises_translation_error(self):
        tr = VoxNexusTranslator(model=Path(self.tmp.name) / "nope.gguf", binary=self.binary)
        with self.assertRaises(TranslationError):
            tr.translate("hello")

    def test_newlines_in_text_are_flattened_to_one_request(self):
        tr = self.make()
        self.assertEqual(tr.translate("hello\nworld"), "မြန်မာ HELLO WORLD")


if __name__ == "__main__":
    unittest.main()

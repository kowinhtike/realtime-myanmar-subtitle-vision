#!/usr/bin/env python3
"""Text tank for typewriter-style YouTube subtitles.

YouTube's auto subtitles reveal a line character by character; when the line is
finished it scrolls up and the next line starts typing below it. So one OCR
frame usually holds either a line still being typed, or a finished line on top
plus the next line being typed underneath. The tank turns that stream into
clean, non-repeating lines for TTS:

* a line ending with '။' (or . ! ? …) or '၊' is complete -> queued at once;
* an English (no Myanmar letters) line ending with . ! ? … is a finished
  sentence -> queued at once as well;
* a line that has another line below it in the same frame has already scrolled
  up -> it is complete even without closing punctuation -> queued at once;
* the last line without closing punctuation is still being typed -> held as
  pending; it is queued when it finishes, or after it stays unchanged for
  `tail_frames` frames (fallback for subtitles that never get punctuation);
* movie/SRT style subtitles show a complete line for only a second or two and
  usually without '။': when the pending line disappears from the screen (or is
  replaced by an unrelated line) instead of growing, it was a complete line ->
  queued at once if it had been stable for 2 frames, or if it was a single
  confident OCR frame (score >= fast_confirm_score) ending like a sentence;
* recently queued lines are remembered: exact/near repeats are skipped, and if a
  line keeps growing after a partial was already queued, only the new suffix is
  queued (no sentence is read twice).
"""

from __future__ import annotations

import difflib
import re
import threading
import time
from collections import deque

_MYANMAR = re.compile(r"[\u1000-\u109f]")
# letters/digits only: excludes Myanmar punctuation '၊' (U+104A) and '။' (U+104B)
_WORD_CHAR = re.compile(r"[\u1000-\u1049\u104c-\u109fA-Za-z0-9]")


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio()


SENTENCE_END = ("။", ".", "!", "?", "…")
CLAUSE_END = ("၊",)
_CLOSERS = "”\"’')]»"
# Only '။' and '…' are safe to split on inside a line; '.' would break "3.5" / "U.S."
_MID_SPLIT = ("။", "…")

# ---- Burmese structural sanity check (OCR error gate) ----------------------
# Combining marks: they can never start a word. Vowel signs can never sit next
# to each other except the few legal pairs below. An asat '်' cannot follow a
# vowel sign (except 'ော်'), and medials ျ ြ ွ ှ need a consonant before an asat.
_MARKS = set("ါာိီုူေဲံ့း့်္ျြွှ")
_VOWELS = set("ိီုူေဲါာ")
_VOWEL_PAIRS = {("ိ", "ု"), ("ေ", "ာ"), ("ေ", "ါ")}
_ASAT_AFTER = set("ိီုူေဲးံ္ျြွှ")


def is_plausible(line: str) -> bool:
    """True when the line obeys basic Myanmar spelling structure.

    OCR garbage from fading/scrolling subtitle frames breaks these rules (a word
    starting with a vowel sign, Latin letters glued inside a Myanmar word, two
    vowel signs stacked, an asat after a vowel sign...), while real Burmese text
    practically never does. Flagged lines are ignored instead of being spoken.
    """
    for token in line.split():
        if token and token[0] in _MARKS:
            return False  # e.g. "ူ့ကည့...", "ှပတဲ့...", "ေထိုင်တဲ့"
    if re.search(r"[A-Za-z][\u1000-\u109f]|[\u1000-\u109f][A-Za-z]", line):
        return False  # Latin letter glued inside a Myanmar word, e.g. "ပုrဆဲ"
    if re.search(r"[0-9][\u1000-\u109f]|[\u1000-\u109f][0-9]", line):
        return False  # Arabic digit glued to Myanmar text, e.g. "(ိ4်းခ်"
    for match in re.finditer("်", line):
        i = match.start()
        if i == 0:
            continue
        prev = line[i - 1]
        if prev in _ASAT_AFTER:
            return False  # e.g. "အိ်က်", "ကျွ်ပ်", "နေ်ထိုင်"
        if prev == "ာ" and (i < 2 or line[i - 2] != "ေ"):
            return False  # asat after ာ is only legal in "ော်"
    for i in range(len(line) - 1):
        a, b = line[i], line[i + 1]
        if a in _VOWELS and b in _VOWELS and (a, b) not in _VOWEL_PAIRS:
            return False  # e.g. "ပိုိုကောင်း", "ချိန်ှီာ"
    if re.search("့့|းး|ံံ", line):
        return False  # doubled tone marks, e.g. "ငယ့်ငယ့်"
    return True


def has_content(text: str) -> bool:
    """True when the text has at least one letter/digit (not just punctuation)."""
    return bool(_WORD_CHAR.search(text))


def is_junk(line: str, trusted: bool = False) -> bool:
    """Drop OCR garbage: repeated-glyph spam and punctuation-only noise.

    `trusted` marks text that is not noisy Burmese OCR (Apple Vision English lines, or
    machine translation): symbols like '$20' or 'C#' are real content, not symbol soup.
    """
    compacted = re.sub(r"\s+", "", line)
    if not compacted:
        return True
    if len(compacted) >= 6 and len(set(compacted)) / len(compacted) < 0.33:
        return True  # e.g. "မည်ည်ည်ည်မည်ည််"
    if not trusted and re.search(r"[\[\]{}|\\^~=<>$#@&*_+`]", line):
        return True  # symbol soup like "[[ု T၀ 0" or "ဖို့ ယွသွာ-ဗာသ+"
    if re.search(r"[A-Za-z]", compacted) and re.search(r"[\u1040-\u1049]", compacted):
        return True  # Latin letters mixed with Myanmar digits: OCR noise
    if not _MYANMAR.search(compacted):
        letters = re.findall(r"[A-Za-z0-9]", compacted)
        if len(letters) < 2 or len(letters) / len(compacted) < 0.5:
            return True  # e.g. "[[  () U[("
        if len(compacted) < 4 and not ends_sentence(compacted):
            return True  # stray fragment like "sg"
    return False


def _strip_closers(line: str) -> str:
    return line.rstrip().rstrip(_CLOSERS).rstrip()


def ends_sentence(line: str) -> bool:
    """True when the line finishes a sentence (Myanmar '။' or Latin terminators)."""
    return _strip_closers(line).endswith(SENTENCE_END)


def ends_clause(line: str) -> bool:
    """True when the line finishes at a Myanmar comma '၊' (a complete wrapped line)."""
    return _strip_closers(line).endswith(CLAUSE_END)


# Common Burmese sentence-final particles/words: a punctuation-less line ending
# with one of these reads like a finished sentence (movie subtitles have no '။').
_FINAL_ENDINGS = (
    "တယ်", "ပါ", "ပါ့", "ပဲ", "ပေါ့", "လဲ", "မယ်", "ဘူး", "နော်", "သည်", "၏",
    "လေ", "စေ", "ခဲ့", "ပြီ", "ပြီး", "လား", "နည်း", "ရှင်", "ဗျ", "ခင်ဗျာ",
    "ဟဲ့", "စွ", "ချေ", "တော့", "ရ",
)


def looks_complete(line: str) -> bool:
    """True when a punctuation-less line ends with a common sentence-final word."""
    c = compact(line)
    return any(c.endswith(end) for end in _FINAL_ENDINGS)


def clean_line(raw: str, trusted: bool = False) -> str:
    """One OCR line -> cleaned displayed line, or "" when it is junk/implausible."""
    line = re.sub(r"\s+", " ", raw).strip()
    line = re.sub(r"^[။၊]+\s*", "", line)  # misread opening quote / stray mark
    line = re.sub(r"^[\s/|\\()\[\]{}<>]+", "", line)
    line = re.sub(r"[\s/|\\()\[\]{}<>]+$", "", line).strip()
    if not trusted and _MYANMAR.search(line) and not ends_sentence(line) and not ends_clause(line):
        line = re.sub(r"\s+[A-Za-z]{1,3}$", "", line).strip()  # stray Latin noise
    if line and has_content(line) and not is_junk(line, trusted) and is_plausible(line):
        return line
    return ""


def parse_lines(text: str) -> list[str]:
    """OCR text -> cleaned displayed lines (junk lines and stray edge marks removed)."""
    return [line for line in (clean_line(raw) for raw in text.splitlines()) if line]


def split_line(line: str, trusted: bool = False) -> tuple[list[str], str]:
    """Split one OCR line at mid-line '။' / '…' into finished segments + trailing fragment.

    "A။ B" yields ["A။"] and tail "B"; a line ending with '။' yields [line] and "".
    """
    segments: list[str] = []
    start = 0
    for i, ch in enumerate(line):
        if ch not in _MID_SPLIT:
            continue
        j = i + 1
        while j < len(line) and line[j] in _CLOSERS:
            j += 1
        segment = line[start:j].strip()
        if has_content(segment) and not is_junk(segment, trusted):
            segments.append(segment)
        start = j
    rest = line[start:].strip()
    if not (has_content(rest) and not is_junk(rest, trusted)):
        rest = ""
    return segments, rest


def split_sentences(text: str, trusted: bool = False) -> tuple[list[str], str]:
    """All finished text in `text`, plus the unfinished trailing fragment."""
    lines = parse_lines(text)
    finished: list[str] = []
    tail = ""
    for index, line in enumerate(lines):
        segments, rest = split_line(line, trusted)
        finished.extend(segments)
        if index < len(lines) - 1:
            if rest:
                finished.append(rest)
        else:
            tail = rest
    return finished, tail


class TextTank:
    def __init__(self, stable_frames: int = 2, refine: float = 0.6, duplicate: float = 0.85,
                 tail_similar: float = 0.9, tail_frames: int = 10, memory: int = 30,
                 confirm_similar: float = 0.9, memory_ttl: float = 10.0, max_queue: int = 30,
                 transcript_size: int = 30, fast_confirm_score: float = 0.9):
        self.stable_frames = max(1, stable_frames)
        self.refine = refine  # similarity above which a change is a refinement of the same subtitle
        self.duplicate = duplicate  # similarity above which a committed line counts as a repeat
        self.tail_similar = tail_similar  # typing tail must stay this similar to count as stable
        self.tail_frames = max(1, tail_frames)  # frames a punctuation-less tail must hold still
        self.confirm_similar = confirm_similar  # similarity to last frame's units = confirmed
        self.memory_ttl = max(0.0, memory_ttl)  # seconds a spoken line stays in the repeat memory
        self.max_queue = max(1, max_queue)  # safety cap for unspoken lines (normal depth is 0-2)
        # OCR score at which a plausible line is trusted on its first sighting (fast subtitles
        # that are on screen for a single frame); lower scores still need 2-frame confirmation
        self.fast_confirm_score = fast_confirm_score

        self._cond = threading.Condition()
        self._queue: deque[str] = deque()
        self._pending = ""
        self._pending_key = ""
        self._pending_score = 0.0  # best OCR score seen for the pending tail
        self._stable = 0
        self._tail_done_key = ""  # tail already committed, so a paused frame is not read again
        self._recent: deque[tuple[str, float]] = deque(maxlen=max(1, memory))  # (key, monotonic time)
        self._prev_units: list[str] = []  # normalized units seen in the previous frame
        self.transcript: deque[str] = deque(maxlen=max(1, transcript_size))
        self.dropped = 0  # lines rejected because the unspoken queue was full
        self._epoch = 0  # bumped by clear(): lines from an older epoch must not be spoken
        self.taken_epoch = 0  # epoch of the line last returned by take() (set atomically under the lock)

    # ---- producer (OCR loop) ----------------------------------------------
    def _expire_recent(self) -> None:
        """Forget spoken lines older than `memory_ttl` seconds (keeps memory bounded)."""
        if self.memory_ttl <= 0:
            return
        cutoff = time.monotonic() - self.memory_ttl
        while self._recent and self._recent[0][1] < cutoff:
            self._recent.popleft()

    def _recent_keys(self) -> list[str]:
        self._expire_recent()
        return [key for key, _ in self._recent]

    def _is_repeat(self, key: str) -> bool:
        compact_key = compact(key)
        for prev in self._recent_keys():
            if key == prev:
                return True
            if similarity(key, prev) >= self.duplicate:
                return True
            if len(compact_key) >= 8 and compact_key in compact(prev):
                return True  # a shorter piece of something already said (ignoring spaces)
        return False

    @staticmethod
    def _suffix_after(text: str, prefix_key: str) -> str:
        """Return the part of `text` that comes after the already-spoken `prefix_key`."""
        want = len(re.sub(r"\s+", "", prefix_key))
        seen = 0
        for i, ch in enumerate(text):
            if not ch.isspace():
                seen += 1
                if seen >= want:
                    return text[i + 1 :].strip()
        return ""

    def _commit(self, text: str) -> str | None:
        """Queue one finished line; returns the text actually queued, or None if skipped."""
        key = normalize(text)
        if not key:
            return None
        full_key = key
        # the line grew after a partial was already queued -> queue only what is new
        for prev in reversed(self._recent_keys()):
            if len(prev) >= 8 and len(key) > len(prev) + 3 and key.startswith(prev):
                text = self._suffix_after(text, prev)
                key = normalize(text)
                break
        if not key or self._is_repeat(key):
            return None
        now = time.monotonic()
        self._recent.append((key, now))
        if full_key != key:
            self._recent.append((full_key, now))  # so the full line is not queued again next frame
        if self._queue and similarity(self._queue[-1], text) >= self.refine:
            self._queue[-1] = text  # not spoken yet -> upgrade in place
        elif len(self._queue) >= self.max_queue:
            self.dropped += 1  # safety cap: only reachable when TTS falls far behind
            return None
        else:
            self._queue.append(text)
        self.transcript.append(text)
        self._cond.notify_all()
        return text

    def _flush_pending(self, queued_now: list[str], blank: bool = False) -> None:
        """The pending tail left the screen (or an unrelated line replaced it).

        A still-typing line does not vanish — it grows. So a pending line that
        disappears was a complete subtitle without closing punctuation (typical
        for movie/SRT subtitles). Queue it when it was displayed unchanged for
        at least `stable_frames` frames, or when a single confident OCR frame
        already reads like a finished sentence. When the screen went completely
        blank afterwards, any confident single frame counts (short flash lines
        like "ငါ့မျက်လုံး").
        """
        tail = self._pending
        if not tail or len(compact(tail)) < 4:
            return
        stable_enough = self._stable >= self.stable_frames
        confident = self._pending_score >= self.fast_confirm_score and len(compact(tail)) >= 8 and looks_complete(tail)
        if blank:
            confident = confident or (self._pending_score >= self.fast_confirm_score and len(compact(tail)) >= 4)
        if not (stable_enough or confident):
            return
        if self._pending_key == self._tail_done_key:
            return  # already queued via the tail_frames fallback
        self._tail_done_key = self._pending_key
        queued = self._commit(tail)
        if queued:
            queued_now.append(queued)

    def _is_continuation(self, key: str) -> bool:
        """True when `key` is the pending tail continuing (typewriter growth or OCR jitter)."""
        if not self._pending_key:
            return False
        if similarity(key, self._pending_key) >= self.tail_similar:
            return True
        cp = compact(self._pending_key)
        return len(cp) >= 2 and compact(key).startswith(cp)

    def _feed_tail(self, tail: str, score: float, queued_now: list[str]) -> None:
        """Handle the last displayed line when it has no closing punctuation."""
        key = normalize(tail)
        if not key:
            self._flush_pending(queued_now)
            self._pending, self._pending_key, self._pending_score, self._stable = "", "", 0.0, 0
            self._tail_done_key = ""
            return
        if self._pending_key and similarity(key, self._pending_key) >= self.tail_similar:
            self._pending, self._pending_key = tail, key
            self._pending_score = max(self._pending_score, score)
            self._stable += 1
            # a lone short word ("သူ", "ငါ") is usually mid-typing, not a finished line
            if (
                self._stable >= self.tail_frames
                and len(compact(tail)) >= 4
                and key != self._tail_done_key  # a paused video must not repeat the same tail
            ):
                self._tail_done_key = key
                queued = self._commit(tail)
                if queued:
                    queued_now.append(queued)
        else:
            # a different line: either the tail grew (still typing) or a new
            # subtitle replaced a complete one that simply had no punctuation
            if self._pending_key and not self._is_continuation(key):
                self._flush_pending(queued_now)
            self._pending, self._pending_key, self._pending_score, self._stable = tail, key, score, 1
            self._tail_done_key = ""

    def _confirmed(self, text: str) -> bool:
        """True when this text was already on screen in the previous frame.

        Also true when it simply continues the previous frame's line (the typing
        tail is a prefix of the new text), so a sentence that finishes typing is
        queued without the extra confirmation frame.
        """
        key = normalize(text)
        cu = compact(text)
        for prev in self._prev_units:
            if similarity(key, prev) >= self.confirm_similar:
                return True
            cp = compact(prev)
            if len(cp) >= 6 and cu.startswith(cp):
                return True
        return False

    def feed(self, text: str, scores: list[float] | None = None, trusted: bool = False) -> str | None:
        """Feed one OCR frame. Returns the text that was just queued, or None.

        `scores` are the OCR confidences of the raw lines (same order as
        `text.splitlines()`); a plausible line with a high score is trusted on
        its first sighting so fast one-frame subtitles are not missed.
        `trusted` marks non-Burmese-OCR text (Vision English / machine translation): the OCR
        symbol-soup filter is skipped so '$20', 'C#', '[music]' survive.

        Handles the typewriter layout line by line: an upper line is already
        finished (typing has moved below it), so each of its sentences/clauses is
        queued as soon as it is seen. The bottom line is still being typed, so it
        is held as pending until a '။' / '၊' arrives or it stops changing.

        A lower-confidence unit needs a 2-frame confirmation: a unit that was not
        on screen in the previous frame is held back one frame, so a one-frame
        OCR glitch (fade/scroll frame) is dropped instead of being spoken.
        """
        score_list = scores or []
        items: list[tuple[str, float]] = []
        for index, raw in enumerate(text.splitlines()):
            line = clean_line(raw, trusted)
            if line:
                score = float(score_list[index]) if index < len(score_list) else 1.0
                items.append((line, score))
        queued_now: list[str] = []
        with self._cond:
            seen: list[str] = []
            if not items:
                # subtitle left the screen completely: a pending unpunctuated line was complete
                self._flush_pending(queued_now, blank=True)
                self._pending, self._pending_key, self._pending_score, self._stable = "", "", 0.0, 0
                self._tail_done_key = ""
                self._prev_units = []
                return "\n".join(queued_now) if queued_now else None

            def offer(unit: str, score: float = 1.0) -> None:
                key = normalize(unit)
                seen.append(key)
                if self._is_repeat(key):
                    return  # already read (e.g. the upper line while the lower line is typed)
                # trusted on first sighting when the OCR is confident; otherwise wait one frame
                if score < self.fast_confirm_score and not self._confirmed(unit):
                    return
                queued = self._commit(unit)
                if queued:
                    queued_now.append(queued)

            carry = ""  # very short upper-line tail ("သူ", "ငါ") joined to the next line
            carry_score = 1.0
            last_tail = ""
            last_score = 1.0
            for index, (line, score) in enumerate(items):
                segments, rest = split_line(line, trusted)
                if index < len(items) - 1:
                    # upper line: complete, read it now
                    for segment in segments:
                        full = f"{carry} {segment}".strip() if carry else segment
                        offer(full, min(score, carry_score))
                        carry, carry_score = "", 1.0
                    if rest:
                        if len(compact(rest)) >= 4:
                            full = f"{carry} {rest}".strip() if carry else rest
                            offer(full, min(score, carry_score))
                            carry, carry_score = "", 1.0
                        else:
                            carry = f"{carry} {rest}".strip() if carry else rest
                            carry_score = min(score, carry_score)
                            seen.append(normalize(rest))
                    continue

                # bottom line: still being typed
                if segments:
                    first = segments[0]
                    full = f"{carry} {first}".strip() if carry else first
                    offer(full, min(score, carry_score))
                    carry, carry_score = "", 1.0
                    for segment in segments[1:]:
                        offer(segment, score)
                    last_tail = rest
                    last_score = score
                else:
                    if carry and rest:
                        last_tail = f"{carry} {rest}"
                        last_score = min(score, carry_score)
                    else:
                        last_tail = rest or carry
                        last_score = score if rest else carry_score

            if last_tail:
                seen.append(normalize(last_tail))

            if not last_tail:
                self._flush_pending(queued_now)
                self._pending, self._pending_key, self._pending_score, self._stable = "", "", 0.0, 0
                self._tail_done_key = ""
            elif ends_clause(last_tail):
                # a visual line that wraps at a comma '၊' is a complete line
                if self._pending_key and not self._is_continuation(normalize(last_tail)):
                    self._flush_pending(queued_now)
                offer(last_tail, last_score)
                self._pending, self._pending_key, self._pending_score, self._stable = "", "", 0.0, 0
                self._tail_done_key = ""
            elif ends_sentence(last_tail) and not _MYANMAR.search(last_tail):
                # English line closed with . ! ? … -> a finished sentence, read it at once
                if self._pending_key and not self._is_continuation(normalize(last_tail)):
                    self._flush_pending(queued_now)
                offer(last_tail, last_score)
                self._pending, self._pending_key, self._pending_score, self._stable = "", "", 0.0, 0
                self._tail_done_key = ""
            else:
                self._feed_tail(last_tail, last_score, queued_now)

            self._prev_units = seen[-8:]
            return "\n".join(queued_now) if queued_now else None

    # ---- control ------------------------------------------------------------
    def clear(self) -> int:
        """Drop old / misread text: queued lines, the held tail and the repeat memory.

        Used by the "Latest Subtitle" button when window switching made OCR read the wrong
        text: everything unspoken is forgotten and the next subtitle that appears is treated
        as brand new (a line that was spoken before can be spoken again). Returns how many
        unspoken lines were dropped (queued + held tail). Bumps the epoch so a line that a
        speaker thread already took out of the tank is dropped instead of spoken.
        """
        with self._cond:
            dropped = len(self._queue) + (1 if self._pending_key else 0)
            self._epoch += 1
            self._queue.clear()
            self._pending = ""
            self._pending_key = ""
            self._pending_score = 0.0
            self._stable = 0
            self._tail_done_key = ""
            self._recent.clear()
            self._prev_units = []
            self.transcript.clear()
            self.dropped = 0
        return dropped

    def epoch(self) -> int:
        with self._cond:
            return self._epoch

    # ---- consumer (speaker thread) ----------------------------------------
    def take(self) -> str:
        """Block until a line is queued, then pop it (FIFO)."""
        with self._cond:
            while not self._queue:
                self._cond.wait()
            self.taken_epoch = self._epoch
            return self._queue.popleft()

    def queue_size(self) -> int:
        with self._cond:
            return len(self._queue)

    def pending(self) -> str:
        with self._cond:
            return self._pending

    def snapshot(self) -> dict:
        """Thread-safe view of the tank for the control panel / debugging."""
        with self._cond:
            return {
                "pending": self._pending,  # held line (still typing / not confirmed yet)
                "stable": self._stable,
                "queue": list(self._queue),  # ready to read, in speaking order (first = next)
                "spoken": list(self.transcript)[-3:],  # last lines already handed to TTS
                "dropped": self.dropped,
            }

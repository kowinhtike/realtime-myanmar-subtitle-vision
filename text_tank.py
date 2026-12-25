#!/usr/bin/env python3
"""Text tank for screen subtitles.

Three subtitle styles, chosen with `style` (one tank, one completion policy per style):

* ``auto`` (default) — the heuristics below, a compromise that works for mixed content:
  - a line ending with '။' (or . ! ? …) or '၊' is complete -> queued at once;
  - an English (no Myanmar letters) line ending with . ! ? … is a finished
    sentence -> queued at once as well;
  - a line that has another line below it in the same frame has already scrolled
    up -> it is complete even without closing punctuation -> queued at once;
  - the last line without closing punctuation is still being typed -> held as
    pending; it is queued when it finishes, or after it stays unchanged for
    `tail_frames` frames (fallback for subtitles that never get punctuation);
  - movie/SRT style subtitles show a complete line for only a second or two and
    usually without '။': when the pending line disappears from the screen (or is
    replaced by an unrelated line) instead of growing, it was a complete line ->
    queued at once if it had been stable for 2 frames, or if it was a single
    confident OCR frame (score >= fast_confirm_score) ending like a sentence;
  - recently queued lines are remembered: exact/near repeats are skipped, and if a
    line keeps growing after a partial was already queued, only the new suffix is
    queued (no sentence is read twice).
* ``line`` — full-line subtitles (movie, SRT, Telegram, creator captions): the whole
  frame is ONE subtitle block. It is queued as soon as it was seen on
  `stable_frames` frames (no waiting for it to disappear, no 6 s stall), or at once
  when it ends a sentence and the OCR is confident / confirmed by the previous frame.
* ``stream`` — word-by-word YouTube auto-captions: the frame is a sliding window
  over a growing stream of words. Every word is queued as soon as the space after
  it appears (the voice follows the captions word by word and nothing is skipped);
  a word closing a sentence is queued at once; the last word of a caption is
  queued when the next text replaces it, when the window goes blank, or after
  `stream_stall_ms`; a window that scrolls keeps the overlap so only the new text
  is queued; `stream_max_wait_ms` caps a word that keeps changing.

The tank turns a stream of OCR frames into clean, non-repeating lines for TTS:
queue = ready to speak (FIFO), pending = the text still being typed / held.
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


# word tokens for fuzzy overlap checks (English words / contractions, Myanmar runs)
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?|[\u1000-\u1049\u104c-\u109f]+")


def _token_match(a: str, b: str) -> bool:
    """True when two words are the same or one OCR character apart (e.g. 'think'/'thlnk')."""
    if a == b:
        return True
    if min(len(a), len(b)) < 3:
        return False
    if len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1:
        return True  # one substituted character: "not" / "nat", "think" / "thlnk"
    if min(len(a), len(b)) >= 4 and abs(len(a) - len(b)) <= 2 and (a in b or b in a):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


SENTENCE_END = ("။", ".", "!", "?", "…")
CLAUSE_END = ("၊",)
STYLES = ("auto", "line", "stream")  # subtitle styles (completion policies), see module docstring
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


def split_words(text: str) -> list[str]:
    """Stream text -> word tokens. A punctuation-only token ("…", "-") sticks to a neighbour
    instead of becoming a word of its own."""
    words: list[str] = []
    lead = ""
    for token in text.split():
        if not has_content(token):
            if words:
                words[-1] = f"{words[-1]} {token}"
            else:
                lead = f"{lead} {token}".strip()
            continue
        words.append(f"{lead} {token}".strip() if lead else token)
        lead = ""
    if lead:
        if words:
            words[-1] = f"{words[-1]} {lead}"
        else:
            words.append(lead)
    return words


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


def _sentence_chunks(words: list[str]) -> list[str]:
    """Stream word tokens -> chunks: one chunk per finished sentence when the frame already
    holds several words, otherwise the single finished word (or group of words)."""
    chunks: list[str] = []
    current: list[str] = []
    for word in words:
        current.append(word)
        if ends_sentence(word):
            chunks.append(" ".join(current))
            current = []
    if current:
        chunks.append(" ".join(current))
    return chunks


class TextTank:
    def __init__(self, stable_frames: int = 2, refine: float = 0.6, duplicate: float = 0.85,
                 tail_similar: float = 0.9, tail_frames: int = 10, memory: int = 30,
                 confirm_similar: float = 0.9, memory_ttl: float = 10.0, max_queue: int = 30,
                 transcript_size: int = 30, fast_confirm_score: float = 0.9,
                 style: str = "auto", stream_stall_ms: int = 900, stream_max_wait_ms: int = 4500,
                 frame_interval: float = 0.0):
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
        # seconds between OCR frames (0 = unknown): when frames are slow (1 fps) a single
        # sighting must not cost a whole extra second, so the single-frame score bar is lower
        self.frame_interval = max(0.0, float(frame_interval))
        # subtitle style (completion policy): "auto" | "line" | "stream" — see module docstring
        self._style = style if style in STYLES else "auto"
        self.stream_stall_ms = max(50, int(stream_stall_ms))  # stream: word unchanged this long = done
        self.stream_max_wait_ms = max(self.stream_stall_ms, int(stream_max_wait_ms))  # stream: hard cap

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
        # stream style state: text of the current caption stream already queued, + the pending word
        self._stream_committed = ""
        self._stream_pending = ""
        self._stream_pending_key = ""
        self._stream_pending_score = 0.0
        self._stream_stable = 0
        self._stream_grow_t = 0.0  # monotonic time the pending word last grew
        self._stream_start_t = 0.0  # monotonic time the pending word first appeared

    # ---- style (completion policy) ------------------------------------------
    def style(self) -> str:
        """Current subtitle style: "auto" | "line" | "stream"."""
        with self._cond:
            return self._style

    def set_style(self, style: str) -> bool:
        """Switch the subtitle style while running. Returns True when it changed.

        The queue and the repeat memory are kept (a line that was spoken is not spoken again);
        only the held pending text is dropped so the new policy starts from the next frame.
        """
        style = str(style or "").strip().lower()
        if style not in STYLES:
            return False
        with self._cond:
            if style == self._style:
                return False
            self._style = style
            self._reset_pending()
            self._reset_stream()
            self._prev_units = []
        return True

    def _reset_pending(self) -> None:
        self._pending = ""
        self._pending_key = ""
        self._pending_score = 0.0
        self._stable = 0
        self._tail_done_key = ""

    def _reset_stream(self) -> None:
        self._stream_committed = ""
        self._clear_stream_pending()

    def _clear_stream_pending(self) -> None:
        self._stream_pending = ""
        self._stream_pending_key = ""
        self._stream_pending_score = 0.0
        self._stream_stable = 0
        self._stream_grow_t = 0.0
        self._stream_start_t = 0.0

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
        # in word-by-word captions a short single word ("we", "I", "no") coming back later in
        # the stream is a new word, not a repeat; only an immediate duplicate counts
        short_word = self._style == "stream" and len(compact_key) <= 3 and len(_TOKEN_RE.findall(key)) <= 1
        self._expire_recent()
        now = time.monotonic()
        for prev, at in self._recent:
            if short_word and now - at > 2.0:
                continue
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

        The completion rules depend on the subtitle style (`style`): "auto" = the heuristics
        described in the module docstring, "line" = the whole frame is one full-line subtitle,
        "stream" = word-by-word captions, each word queued as soon as its space appears.
        """
        score_list = scores or []
        items: list[tuple[str, float]] = []
        for index, raw in enumerate(text.splitlines()):
            line = clean_line(raw, trusted)
            if line:
                score = float(score_list[index]) if index < len(score_list) else 1.0
                items.append((line, score))
        with self._cond:
            if self._style == "line":
                queued_now = self._feed_line(items)
            elif self._style == "stream":
                queued_now = self._feed_stream(items)
            else:
                queued_now = self._feed_auto(items, trusted)
            return "\n".join(queued_now) if queued_now else None

    def _feed_auto(self, items: list[tuple[str, float]], trusted: bool = False) -> list[str]:
        """Style "auto": mixed heuristics — the typewriter layout is handled line by line: an
        upper line is already finished (typing has moved below it), so each of its
        sentences/clauses is queued as soon as it is seen. The bottom line is still being
        typed, so it is held as pending until a '။' / '၊' arrives or it stops changing.

        A lower-confidence unit needs a 2-frame confirmation: a unit that was not
        on screen in the previous frame is held back one frame, so a one-frame
        OCR glitch (fade/scroll frame) is dropped instead of being spoken.
        """
        queued_now: list[str] = []
        seen: list[str] = []
        if not items:
            # subtitle left the screen completely: a pending unpunctuated line was complete
            self._flush_pending(queued_now, blank=True)
            self._reset_pending()
            self._prev_units = []
            return queued_now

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
            self._reset_pending()
        elif ends_clause(last_tail):
            # a visual line that wraps at a comma '၊' is a complete line
            if self._pending_key and not self._is_continuation(normalize(last_tail)):
                self._flush_pending(queued_now)
            offer(last_tail, last_score)
            self._reset_pending()
        elif ends_sentence(last_tail) and not _MYANMAR.search(last_tail):
            # English line closed with . ! ? … -> a finished sentence, read it at once
            if self._pending_key and not self._is_continuation(normalize(last_tail)):
                self._flush_pending(queued_now)
            offer(last_tail, last_score)
            self._reset_pending()
        else:
            self._feed_tail(last_tail, last_score, queued_now)

        self._prev_units = seen[-8:]
        return queued_now

    def _feed_line(self, items: list[tuple[str, float]]) -> list[str]:
        """Style "line" (movie / SRT / Telegram / creator captions): the whole frame is ONE
        subtitle block. A block is queued as soon as it was seen on `stable_frames` frames —
        no waiting for it to disappear and no 6 s stall — and a block that closes a sentence
        (။ . ! ? … ၊) is queued at once when the OCR is confident or the previous frame showed it."""
        queued_now: list[str] = []
        if not items:
            # the line left the screen: a pending unpunctuated block was a complete subtitle
            self._flush_pending(queued_now, blank=True)
            self._reset_pending()
            self._prev_units = []
            return queued_now

        block = " ".join(line for line, _ in items)
        score = min(sc for _, sc in items)
        key = normalize(block)
        confirmed = self._confirmed(block)
        self._prev_units = [key]
        if self._is_repeat(key):
            return queued_now

        if ends_sentence(block) or ends_clause(block):
            if score >= self.fast_confirm_score or confirmed:
                if self._pending_key and self._pending_key != key:
                    self._flush_pending(queued_now)  # an older unfinished block is replaced
                queued = self._commit(block)
                if queued:
                    queued_now.append(queued)
                self._reset_pending()
            # else: low confidence first sighting -> wait one frame for confirmation
            return queued_now

        # no closing punctuation: a full line that simply has none -> stable_frames sightings
        if self._pending_key and (
            similarity(key, self._pending_key) >= self.tail_similar
            or compact(key).startswith(compact(self._pending_key))
        ):
            self._pending = block
            self._pending_key = key
            self._pending_score = max(self._pending_score, score)
            self._stable += 1
        else:
            if self._pending_key:
                self._flush_pending(queued_now)  # the previous block was replaced
            self._pending = block
            self._pending_key = key
            self._pending_score = score
            self._stable = 1
            self._tail_done_key = ""
        if self._stable >= self.stable_frames and key != self._tail_done_key:
            self._tail_done_key = key
            queued = self._commit(block)
            if queued:
                queued_now.append(queued)
            self._reset_pending()  # queued: nothing held any more (paused frames hit _is_repeat)
        return queued_now

    # ---- stream style helpers ------------------------------------------------
    def _fast_confirm(self, score: float) -> bool:
        """True when a single OCR sighting is trusted without a second frame.

        At slow OCR rates (1 fps) a second sighting costs a full second, so the score bar is
        slightly lower; at normal rates it is `fast_confirm_score`.
        """
        limit = self.fast_confirm_score
        if self.frame_interval >= 0.8:
            limit = min(limit, 0.75)
        return score >= limit

    def _append_stream_committed(self, text: str) -> None:
        """Add queued stream text to the stream memory (only the recent tail is kept)."""
        text = text.strip()
        if not text:
            return
        combined = f"{self._stream_committed} {text}".strip() if self._stream_committed else text
        tokens = combined.split()
        if len(tokens) > 60:
            combined = " ".join(tokens[-60:])
        self._stream_committed = combined

    @staticmethod
    def _token_spans(text: str) -> list[re.Match]:
        return list(_TOKEN_RE.finditer(text))

    def _pending_matches(self, token: str) -> bool:
        """True when the first new word is the pending word, only misread by OCR."""
        if not self._stream_pending_key:
            return False
        pending = _TOKEN_RE.findall(self._stream_pending_key.lower())
        new = _TOKEN_RE.findall(token.lower())
        if not pending or not new:
            return False
        return _token_match(new[0], pending[0])

    def _stream_new_part(self, window: str) -> tuple[str, bool]:
        """Part of the stream `window` that was not queued yet, plus whether it continues
        the text already spoken.

        Exact overlap is checked first (ignoring spaces). When OCR misread a character in the
        overlapping words, the exact match fails; a word-level fuzzy overlap then keeps the
        stream and returns only the genuinely new words, so one bad character never makes
        the whole window be queued again. Only a window with nothing in common starts a
        brand-new stream.
        """
        committed = self._stream_committed
        if not committed:
            return window, True
        c = compact(committed)
        w = compact(window)
        if not w:
            return "", True
        k = 0
        for kk in range(min(len(c), len(w)), 0, -1):
            if c.endswith(w[:kk]):
                k = kk
                break
        if k:
            seen = 0
            for i, ch in enumerate(window):
                if not ch.isspace():
                    seen += 1
                    if seen == k:
                        return window[i + 1:].strip(), True
            return "", True
        # fuzzy word overlap: OCR misread a character in the words that are still on screen
        w_spans = self._token_spans(window)
        c_tokens = [m.group(0).lower() for m in _TOKEN_RE.finditer(committed)]
        limit = min(len(w_spans), len(c_tokens))
        for kk in range(limit, 0, -1):
            if all(
                _token_match(w_spans[j].group(0).lower(), c_tokens[len(c_tokens) - kk + j])
                for j in range(kk)
            ):
                if kk == len(w_spans):
                    return "", True
                return window[w_spans[kk].start():].strip(), True
        # no word overlap (e.g. Myanmar without spaces): fuzzy character overlap
        limit = min(len(c), len(w))
        for kk in range(limit, 2, -1):
            if difflib.SequenceMatcher(None, c[-kk:], w[:kk]).ratio() >= 0.8:
                seen = 0
                for i, ch in enumerate(window):
                    if not ch.isspace():
                        seen += 1
                        if seen == kk:
                            return window[i + 1:].strip(), True
                return "", True
        self._stream_committed = ""  # nothing in common: a brand-new caption stream
        return window, False

    def _flush_stream_pending(self, queued_now: list[str]) -> None:
        """A pending word that vanished from the window was a finished caption: queue it.

        Only a confirmed word is spoken (seen on 2 frames or a confident single frame); a
        low-confidence one-frame misread is dropped. Either way it joins the stream memory
        so the next frame does not queue it again.
        """
        pending = self._stream_pending
        if pending and has_content(pending):
            confident = self._stream_stable >= 2 or self._fast_confirm(self._stream_pending_score)
            if confident:
                queued = self._commit(pending)
                if queued:
                    queued_now.append(queued)
                self._append_stream_committed(pending)
        self._clear_stream_pending()

    def _stream_check_stall(self, queued_now: list[str], now: float) -> None:
        """Queue the pending word when it stopped growing for stream_stall_ms (the caption
        finished / the video paused) or when it has been pending for stream_max_wait_ms."""
        if not self._stream_pending_key:
            return
        stalled = (now - self._stream_grow_t) * 1000.0 >= self.stream_stall_ms
        too_long = (now - self._stream_start_t) * 1000.0 >= self.stream_max_wait_ms
        if not (stalled or too_long):
            return
        pending = self._stream_pending
        if not has_content(pending):
            self._clear_stream_pending()
            return
        # a single low-confidence sighting waits for another frame (up to stream_max_wait_ms)
        if not (too_long or self._stream_stable >= 2 or self._fast_confirm(self._stream_pending_score)):
            return
        queued = self._commit(pending)
        if queued:
            queued_now.append(queued)
        self._append_stream_committed(pending)
        self._clear_stream_pending()

    def _feed_stream(self, items: list[tuple[str, float]]) -> list[str]:
        """Style "stream" (word-by-word YouTube auto-captions): the frame is a sliding window
        over a growing stream. Every word is queued as soon as the space after it appears —
        the voice follows the captions word by word, nothing is skipped; a word closing a
        sentence is queued at once; the last word of a caption is queued when the next text
        replaces it, when the window goes blank, or after stream_stall_ms."""
        queued_now: list[str] = []
        if not items:
            # the caption left the screen: the pending word was a finished line
            pending = self._stream_pending
            if pending and has_content(pending) and (
                    self._stream_stable >= 2 or self._fast_confirm(self._stream_pending_score)):
                queued = self._commit(pending)
                if queued:
                    queued_now.append(queued)
            self._reset_stream()
            self._prev_units = []
            return queued_now

        window = " ".join(line for line, _ in items)
        score = min(sc for _, sc in items)
        key = normalize(window)
        now = time.monotonic()
        confirmed = self._confirmed(window) or self._fast_confirm(score)
        new_part, _related = self._stream_new_part(window)
        self._prev_units = [key]
        if not new_part:
            # same window again (or nothing new): the pending word is still on screen -> stable
            if self._stream_pending_key:
                self._stream_stable += 1
                self._stream_pending_score = max(self._stream_pending_score, score)
            self._stream_check_stall(queued_now, now)
            return queued_now

        tokens = split_words(new_part)
        if not tokens:
            return queued_now
        # a pending word that is no longer in the window was complete (the caption jumped on)
        exact_cont = bool(self._stream_pending_key) and (
            compact(new_part).startswith(compact(self._stream_pending_key))
            or similarity(tokens[0], self._stream_pending_key) >= self.tail_similar
        )
        # ... unless the first new word is the pending word itself, only misread by OCR
        fuzzy_cont = bool(self._stream_pending_key) and not exact_cont and self._pending_matches(tokens[0])
        if self._stream_pending_key and not exact_cont and not fuzzy_cont:
            self._flush_stream_pending(queued_now)
        if fuzzy_cont:
            if len(tokens) == 1:
                # still the same word (not finished): keep the first reading as pending
                self._stream_stable += 1
                self._stream_pending_score = max(self._stream_pending_score, score)
                self._stream_check_stall(queued_now, now)
                return queued_now
            # the pending word is finished (its space appeared): speak the first reading,
            # not the misread one, then continue with the words after it
            pending = self._stream_pending
            if has_content(pending) and (
                    self._stream_stable >= 2 or self._fast_confirm(self._stream_pending_score)):
                queued = self._commit(pending)
                if queued:
                    queued_now.append(queued)
            self._append_stream_committed(pending)
            self._clear_stream_pending()
            tokens = tokens[1:]
            if not tokens:
                return queued_now

        complete = tokens[:-1]  # words whose following space already appeared -> finished
        tail = tokens[-1]  # the word still being typed
        if ends_sentence(tail) and confirmed:
            complete, tail = tokens, ""
        committed_now = bool(complete) and confirmed
        if committed_now:
            for chunk in _sentence_chunks(complete):
                queued = self._commit(chunk)
                if queued:
                    queued_now.append(queued)
                self._append_stream_committed(chunk)
            self._clear_stream_pending()
        pending = tail if committed_now else new_part
        if not pending:
            self._clear_stream_pending()
            return queued_now
        pkey = normalize(pending)
        prev_key = self._stream_pending_key
        if prev_key and (pkey == prev_key or compact(pkey).startswith(compact(prev_key))):
            if len(compact(pkey)) > len(compact(prev_key)):
                self._stream_grow_t = now  # the word grew: reset the stall timer
            self._stream_pending_score = max(self._stream_pending_score, score)
            self._stream_stable += 1
        else:
            self._stream_pending_score = score
            self._stream_stable = 1
            self._stream_grow_t = now
            self._stream_start_t = now
        self._stream_pending = pending
        self._stream_pending_key = pkey
        self._stream_check_stall(queued_now, now)
        return queued_now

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
            held = 1 if (self._pending_key or self._stream_pending_key) else 0
            dropped = len(self._queue) + held
            self._epoch += 1
            self._queue.clear()
            self._reset_pending()
            self._reset_stream()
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
            return self._stream_pending if self._style == "stream" else self._pending

    def snapshot(self) -> dict:
        """Thread-safe view of the tank for the control panel / debugging."""
        with self._cond:
            if self._style == "stream":
                pending, stable = self._stream_pending, self._stream_stable
            else:
                pending, stable = self._pending, self._stable
            return {
                "pending": pending,  # held text (still typing / not confirmed yet)
                "stable": stable,
                "queue": list(self._queue),  # ready to read, in speaking order (first = next)
                "spoken": list(self.transcript)[-3:],  # last lines already handed to TTS
                "dropped": self.dropped,
                "style": self._style,
            }

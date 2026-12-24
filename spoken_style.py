#!/usr/bin/env python3
"""Spoken-style Burmese for TTS — make translated text sound like speech, not a book.

The VoxNexus-MT translator often ends Burmese sentences with the literary marker
"သည်။" (e.g. "ဖြစ်သည်။", "ဆူလာသည်။"). Read aloud by Nara Mini it sounds like a
news reader, so right before synthesis (`Speaker._speech_text` in watch.py) every
such ending is rewritten:

    "ဖြစ်သည်။"    ->  "ဖြစ်ပါတယ်။"  or  "ဖြစ်တယ်။"   (random 50/50)
    "ဖြစ်ပါသည်။"  ->  "ဖြစ်ပါတယ်။"                 (always — the stem already has "ပါ")

* Every sentence ending is handled separately, so a two-sentence line can mix both
  forms, and repeated lines do not all sound the same (always "ပါတယ်။" is tiring
  to listen to).
* "ပါသည်။" must be handled before the plain "သည်။" rule, otherwise it would turn
  into "ပါပါတယ်။".
* Other spoken endings ("တယ်။", "ဘူး။", "ပါ။", "မယ်။", "လား။" …) are left alone.
* The raw translator output (translator.py) stays untouched; all listening-style
  rules live in this one file so they are easy to tune.

Usage:
    from spoken_style import spoken_style
    spoken_style("ရေသည် ၁၀၀ ဒီဂရီတွင် ဆူလာသည်။")   -> "ရေသည် ၁၀၀ ဒီဂရီတွင် ဆူလာပါတယ်။"
                                                         or "… ဆူလာတယ်။"
    python spoken_style.py "ဖြစ်သည်။" "ပိတ်ထားပါသည်။"   # quick check
"""

from __future__ import annotations

import random
import re

POLITE_ENDING = "ပါတယ်။"
PLAIN_ENDING = "တယ်။"
SPOKEN_CHOICES = (POLITE_ENDING, PLAIN_ENDING)

_POLITE_LITERARY = re.compile(r"ပါသည်\s*။")  # stem ends with ပါ -> always ပါတယ်။
_LITERARY = re.compile(r"သည်\s*။")  # other literary endings -> random ပါတယ်။ / တယ်။


def spoken_style(text: str, chooser=None) -> str:
    """Rewrite literary "သည်။" endings into spoken Burmese ("ပါတယ်။" / "တယ်။" at random).

    chooser: optional zero-argument callable returning one of SPOKEN_CHOICES
    (production uses random.choice; tests pass a fixed lambda).
    """
    pick = chooser if chooser is not None else (lambda: random.choice(SPOKEN_CHOICES))
    text = _POLITE_LITERARY.sub(POLITE_ENDING, text)
    return _LITERARY.sub(lambda _match: pick(), text)


if __name__ == "__main__":
    import sys

    lines = sys.argv[1:] or [
        "ဖြစ်သည်။",
        "ရေသည် ၁၀၀ ဒီဂရီတွင် ဆူလာသည်။",
        "ပြတိုက်ကို တနင်္လာနေ့များတွင် ပိတ်ထားပါသည်။",
        "ဘယ်ကိုသွားမှာလဲ။",
    ]
    for line in lines:
        print(f"{line}\n  -> {spoken_style(line)}")

"""What became of an item a follow-up carried from its parent (I-039; design 33 section 7.7).

A follow-up's result repeats the open claims and questions its parent's publication wrote
(``carried[]``, B8). Labels are the hub's, per debate (``protocol/ledger.py``): a seat's claims
are counted from 1 and its questions from Q1 in every debate, so the follow-up's item of a
carried item's label is another statement unless its words are the same. An item is found here by
its words, never by its label.
"""

from __future__ import annotations

import re
from typing import Optional

#: The own state of a carried item whose words this debate's ledger never took up.
NOT_EXAMINED = "not_examined"
#: The speaker publish wrote before an item's words in its summary (``service/publish.py``): a
#: claim's ``Lin (support): ``, a question's ``Omar: `` or ``room: ``, up to the first colon.
_SPEAKER = re.compile(r"[^:]+: ")


def words(text: str) -> str:
    """Text as two statements are compared: one space between the words, and no case."""
    return " ".join(text.split()).casefold()


def own_state(ledger: dict, item: dict) -> tuple[str, Optional[str]]:
    """``(state, label)`` of the claim, or the question (a ``Q`` label), of ``ledger`` whose words
    are those of the carried ``item``; ``(not_examined, None)`` when it holds none. ``item`` is a
    carried item as ``memory.recalled`` holds it: its ``text`` is its summary without the label,
    the speaker still before the words."""
    said = _SPEAKER.match(item["text"])
    wanted = words(item["text"][said.end() :] if said else item["text"])
    rows = ledger["questions"] if item["label"][:1] == "Q" else ledger["claims"]
    return next(
        ((row["status"], row["label"]) for row in rows if words(row["text"]) == wanted),
        (NOT_EXAMINED, None),
    )  # fmt: skip

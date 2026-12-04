"""What became of an item a follow-up carried from its parent (I-039; design 33 section 7.7).

A follow-up's result repeats the open claims and questions its parent's publication wrote
(``carried[]``, B8). Labels are the hub's, per debate (``protocol/ledger.py``): a seat's claims
are counted from 1 and its questions from Q1 in every debate, so the follow-up's item of a
carried item's label is another statement unless its words are the same. An item is found here by
its words, never by its label.
"""

from __future__ import annotations

from typing import Iterator, Optional

#: The own state of a carried item whose words this debate's ledger never took up.
NOT_EXAMINED = "not_examined"


def words(text: str) -> str:
    """Text as two statements are compared: one space between the words, and no case."""
    return " ".join(text.split()).casefold()


def after_speaker(text: str) -> Iterator[str]:
    """``text`` without the speaker publish wrote before an item's words (``service/publish.py``:
    a claim's ``Lin (support): ``, a question's ``Omar: ``), longest first. A seat's name is free
    text and may hold ``: `` itself ("Dr: House (support): Morale rose."), so any ``: `` of the
    text may be the one before the words: what stands after each is offered in turn, and the
    first that is a statement of the ledger wins. Text with no ``: `` is offered as it is."""
    at = text.find(": ")
    if at < 0:
        yield text
    while at >= 0:
        yield text[at + 2 :]
        at = text.find(": ", at + 2)


def own_state(ledger: dict, item: dict) -> tuple[str, Optional[str]]:
    """``(state, label)`` of the claim, or the question (a ``Q`` label), of ``ledger`` whose words
    are those of the carried ``item``; ``(not_examined, None)`` when it holds none. ``item`` is a
    carried item as ``memory.recalled`` holds it: its ``text`` is its summary without the label,
    the speaker still before the words."""
    rows = ledger["questions"] if item["label"][:1] == "Q" else ledger["claims"]
    for part in after_speaker(item["text"]):
        wanted = words(part)
        if not wanted:
            continue
        for row in rows:
            if words(row["text"]) == wanted:
                return row["status"], row["label"]
    return NOT_EXAMINED, None

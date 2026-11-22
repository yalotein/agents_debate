"""Stages and the early stop (design 11 section 5), as code over the claim ledger.

A stage asks the footer for one thing; a footer that lacks it is a miss (``NO_CLAIM``,
``NO_CROSS_QUESTION``, ``OBLIGATION_SKIPPED``, ``NO_CHANGE_MY_MIND``, ``LATE_CLAIM``), stored with
the speech and counted in the result, never a failed speech. The early stop reads ledger facts
only (B16): it never fires on an empty ledger, on a broken footer, or while anything is open.
"""

from __future__ import annotations

from typing import Optional

from .footer import PARSED
from .ledger import FINAL, _unanswered, view


def misses(stage: str, footer: Optional[dict], told: list[dict]) -> list[str]:
    """What a parsed footer left out that its stage asks for. A footer that was not read has
    its own code already, so it has no misses."""
    if footer is None:
        return []
    found = []
    if stage == "opening" and not footer.get("claims"):
        found.append("NO_CLAIM")
    asks = footer.get("open_questions") or []
    if stage == "cross_exam" and not any(q.get("to") and q.get("claim") for q in asks):
        found.append("NO_CROSS_QUESTION")
    if stage == "rebuttal":
        met = {r["claim"] for r in footer.get("replies") or []}
        met |= {a["question"] for a in footer.get("answers") or []}
        if any(i["label"] not in met for i in told):
            found.append("OBLIGATION_SKIPPED")
    if stage == "closing":
        if not footer.get("would_change_my_mind"):
            found.append("NO_CHANGE_MY_MIND")
        if footer.get("claims"):
            found.append("LATE_CLAIM")
    return found


def early_stop(log: list[dict], parses: dict[str, dict[int, list[str]]], round_: int) -> bool:
    """May the debate skip to its closing round after ``round_``? ``parses`` maps each active
    debater's letter to the ``ledger_parse`` of its speeches by round (a failed speech counts
    as not parsed). All of B16 must hold, or the debate runs on."""
    window = (round_ - 1, round_)
    if round_ < 3 or not parses:
        return False
    for by_round in parses.values():  # every speech of the window parsed, in both rounds
        if any(not by_round.get(r) or set(by_round[r]) != {PARSED} for r in window):
            return False
    v = view(log)
    owners = {c["seat"] for c in v["claims"].values()}
    if not set(parses) <= owners:  # an empty ledger can never stop a debate
        return False
    for e in log:
        moved = e["type"] in ("claim.added", "question.added") or (
            e["type"] == "reply.added" and e["move"] == "rebut"
        )
        if moved and e.get("round") in window:
            return False
    for c in v["claims"].values():
        if c["status"] == "open":
            return False
        if c["status"] not in FINAL and any(_unanswered(r, c["seat"]) for r in c["replies"]):
            return False
    return all(q["status"] != "open" for q in v["questions"].values())

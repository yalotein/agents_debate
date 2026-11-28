"""Evidence states (design 11 section 6): what the hub measured about each source of a footer.

``cited``: a claim or reply of the footer uses the source. ``reachable``: the link checker got
an answer, ``true`` below 400, ``false`` otherwise, ``null`` when it did not check (the speech's
budget of 4 was spent, a network error, a host that does not resolve or an address the egress
rules refuse (ruling F51), an uncited source, or checks are off). ``grounded``: the
seat's own search tool returned the URL in this turn; ``null`` when the hub cannot see the
seat's tools (a connected, human or remote seat). ``contradicted``: another seat stands by a
rebut of a claim this source supports and cites a source of its own; computed from the ledger.
A state the hub did not measure is ``null``, never ``false``. Source URLs and titles are
untrusted agent text.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Optional

from agents_debate.utils.citation_check import _resolve_http_destination

logger = logging.getLogger(__name__)

#: research_status keeps at most this many search result URLs; past it a miss proves nothing.
SEARCH_SOURCES = 20


def merge(old: Optional[bool], new: Optional[bool]) -> Optional[bool]:
    """One address measured more than once: ``true`` anywhere wins, then ``false``, else not
    checked (``None``). The result document's evidence table and the judge's share this rule."""
    return True if True in (old, new) else False if False in (old, new) else None


def _grounded(url: str, research: Optional[dict]) -> Optional[bool]:
    if research is None:  # the hub cannot see this seat's tools
        return None
    found = {str(s.get("url", "")).rstrip("/") for s in research.get("sources") or []}
    if url.rstrip("/") in found:
        return True
    unseen = research.get("status") == "unknown" and research.get("calls")
    return None if unseen or len(found) >= SEARCH_SOURCES else False


def _refused(url: str, checker: Any) -> bool:
    """F51: no DNS answer, or an address the egress rules refuse: the hub never asked the web."""
    allow = bool(getattr(checker, "allow_private_networks", False))
    return _resolve_http_destination(url, allow_private_networks=allow) is None


def check(
    footer: Optional[dict], resources: list, checker: Any, research: Optional[dict]
) -> tuple[list[dict], list]:
    """The footer's sources with ``cited``, ``reachable`` and ``grounded``, in footer order,
    and the speech's prose-extracted ``resources`` checked in the same call: one call is one
    speech's link budget, the footer's cited sources first. ``research`` is the turn's search
    activity, or None when the hub cannot see the seat's tools. A checker failure never stops
    the speech: everything it was asked stays as it was, a footer source ``null``."""
    footer = footer or {}
    sources = footer.get("sources") or []
    items = [*(footer.get("claims") or []), *(footer.get("replies") or [])]
    used = {n for item in items for n in item.get("sources") or []}
    rows = [
        {"url": s["url"], "title": s.get("title") or "", "cited": n in used, "reachable": None,
         "grounded": _grounded(s["url"], research)}
        for n, s in enumerate(sources, 1)
    ]  # fmt: skip
    ask = [{"type": "url", "title": r["title"], "url": r["url"]} for r in rows if r["cited"]]
    if checker is None or not (ask or resources):
        return rows, resources
    try:
        checked = checker.check_resources([*ask, *resources])
    except Exception:  # a link check must never block or break a speech
        logger.warning("link check failed; the speech's sources stay not checked")
        return rows, resources
    reached = iter(checked[: len(ask)])
    for row in rows:
        if row["cited"]:
            reachable = next(reached).get("verified")
            refused = reachable is False and _refused(row["url"], checker)
            row["reachable"] = None if refused else reachable
    return rows, checked[len(ask) :]


def contradicted(owner: Any, replies: Iterable[tuple[Any, str, Optional[int], list]]) -> bool:
    """Whether a claim's own sources are contradicted: a rebut by another seat, not withdrawn,
    that cites at least one source. ``replies`` are ``(seat, move, withdrawn_round, evidence)``."""
    return any(
        seat != owner and move == "rebut" and withdrawn is None and bool(evidence)
        for seat, move, withdrawn, evidence in replies
    )

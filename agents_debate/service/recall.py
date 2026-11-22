"""Recall at start (design 12 section 9.8, ruling B22; plan row 8.2).

``debates.start`` asks agents_memory, through the front door with the starting host's own
bearer and within 5 s in total, what earlier debates of the workspace settled or left open:

1. Title match, the default: ``list_investigations``; rows with no finding and the debate's own
   id are dropped; a row is kept when its title shares at least two tokens with the topic
   (``text_tokens``: Latin words plus Chinese character pairs, after short Latin words and stop
   words are dropped); newest first, three at most.
2. Semantic search replaces 1 only when ``search_memory`` answers ``degraded: false`` with a hit
   in namespace ``investigation`` that 1's rules keep. Recall never depends on it alone (E18).
3. ``recall_investigation`` for each, ``budget_chars`` 4,000, ``narrative`` false (AM's model
   prose for three investigations could outrun the 5 s); ``decided`` and ``still_open`` only.

A follow-up (``from_debate_id``, ruling B7) recalls its parent first, whatever its title, as one
of the three, named by its own topic and end date; a parent memory does not hold (never
published) is skipped. The parent's open claims and questions are the event's ``carried``
items, which the result document repeats (B8): exactly the open findings its publication wrote,
rebuilt from its stored result and ``include`` (AM's ``still_open`` adds remarks to each line,
leaves out open findings that have a supporting source, and is cut to the budget).

Each line gets a trust label, then the earlier debate's title and date, then the line as AM
gave it, so the speaker, stance and final state that publish wrote stay (design 12 section
9.3). Only an agreed claim or a verdict on the decided axis is ``settled``; a line with no such
label was written by another tool in the workspace and is ``unlabelled``. The lines are untrusted
text: the runner puts them inside the fence of the opening instruction only, and not to an
``a2a`` seat unless ``memory.share_with_remote`` is on. Any failure starts the debate without
recall; the ``memory.recalled`` event says why. At the 5 s the work is cancelled or, once
running, makes no further call.
"""

from __future__ import annotations

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as Late
from typing import Any

from ..errors import AmError, ApiError
from ..i18n import tr
from ..memory import front_door
from ..protocol.result import Document
from ..utils.text_tokens import text_tokens
from .context import Ctx

logger = logging.getLogger(__name__)
SECONDS = 5.0
TAKE = 3
BUDGET_CHARS = 4000
LISTED = 100  # AM lists newest first; older debates fall out of title recall
STOP_WORDS = frozenset(
    "the and for are was were with that this from into over under have has had been will would"
    " should could can does did not but its our your their they them what which who whom why how"
    " when where than then also only some such very more most less each both all any about these"
    " those there here out use using versus".split()
)  # fmt: skip
#: Pairs that open most Chinese debate questions ("whether ... should ..."), never a topic.
STOP_PAIRS = frozenset(
    "是否 否应 应该 应当 否要 我们 你们 他们 这个 那个 这些 那些 可以 一个 进行 没有 已经 因为"
    " 所以 如果 但是 还是 就是 不是 什么 如何 怎么 为什 么样".split()
)  # fmt: skip
#: The labels publish writes (design 12 section 9.3); AM's own ruled-out prefix comes first.
LABEL = re.compile(
    r"\[(?:[A-H][1-9][0-9]? (?P<state>agreed|contested|unanswered|conceded|open)"
    r"|Q[1-9][0-9]* unanswered question|blind spot: [a-z_]+|(?P<verdict>verdict, judge seat))\] "
)
RULED_OUT = re.compile(r"Ruled out: \[[A-H][1-9][0-9]?\] ")
#: A claim or question the parent of a follow-up left open, as publish labelled it (B8).
CARRIED = re.compile(
    r"\[(?P<label>[A-H][1-9][0-9]?|Q[1-9][0-9]*) (?P<state>contested|unanswered|open)"
    r"(?: question)?\] (?P<text>.+)"
)
_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="recall")


def topic_tokens(text: str) -> set[str]:
    """The tokens the title match counts."""
    return {
        t
        for t in text_tokens(text)
        if t not in STOP_PAIRS and not (t.isascii() and (len(t) < 3 or t in STOP_WORDS))
    }


def _usable(rows: list, own: str) -> list[dict]:
    return [
        row for row in rows
        if isinstance(row, dict) and isinstance(row.get("id"), str) and row["id"] != own
        and isinstance(row.get("finding_count"), int) and row["finding_count"] > 0
    ]  # fmt: skip


def by_title(rows: list, topic: str, own: str) -> list[dict]:
    wanted = topic_tokens(topic)
    return [
        row for row in _usable(rows, own)
        if len(topic_tokens(str(row.get("title") or "")) & wanted) >= 2
    ][:TAKE]  # fmt: skip


def by_search(found: Any, rows: list, own: str) -> list[dict]:
    """The investigations semantic search points at, or [] when it may not replace the title."""
    if not isinstance(found, dict) or found.get("degraded") is not False:
        return []
    hits = [h.get("metadata") for h in found.get("results") or [] if isinstance(h, dict)]
    ids = [m.get("thread_id") for m in hits
           if isinstance(m, dict) and m.get("namespace") == "investigation"]  # fmt: skip
    usable = {row["id"]: row for row in _usable(rows, own)}
    return [usable[i] for i in dict.fromkeys(ids) if i in usable][:TAKE]


def trust(line: str, axis: str) -> str:
    """``settled``, ``ruled_out``, ``unsettled`` or ``unlabelled``."""
    if axis == "decided" and RULED_OUT.match(line):
        return "ruled_out"
    label = LABEL.match(line)
    if label is None:
        return "unlabelled"
    settled = label["state"] == "agreed" or label["verdict"] is not None
    return "settled" if settled and axis == "decided" else "unsettled"


def shown(row: dict, answer: Any, lang: str) -> list[str]:
    """The lines one recalled investigation adds to the opening instruction."""
    title = " ".join(str(row.get("title") or "").split())
    date = str(row.get("last_activity") or "")[:10]
    lines = []
    for axis in ("decided", "still_open"):
        found = answer.get(axis) if isinstance(answer, dict) else None
        for line in found if isinstance(found, list) else []:
            if isinstance(line, str) and line.strip():
                label = tr(f"prompt.recall.{trust(line, axis)}", lang)
                lines.append(f'[{label}] "{title}" ({date}): {" ".join(line.split())}')
    return lines


def carried(parent: Document) -> list[dict[str, str]]:
    """The open claims and questions ``parent``'s publication wrote, each with its label and
    final state; none when it was not published."""
    from .publish import record

    published, items = parent.memory.published, []
    for tool, arguments in record(parent, published.include) if published else ():
        summary = arguments.get("summary") if arguments.get("status") == "open" else None
        match = CARRIED.fullmatch(summary) if tool == "record_finding" and summary else None
        if match:
            items.append({"from_debate_id": str(parent.debate_id), "label": match["label"],
                          "state": match["state"], "text": match["text"]})  # fmt: skip
    return items


def failed(code: str) -> dict[str, Any]:
    return {"status": "failed", "reason": code, "method": None, "investigations": [], "lines": [],
            "carried": []}  # fmt: skip


def recall(
    ctx: Ctx, debate_id: str, topic: str, lang: str, parent: dict | None = None
) -> dict[str, Any]:
    """The ``memory.recalled`` payload, less ``shared_with_remote`` and ``carried``; never
    raises. A follow-up's ``parent`` (``id``, ``title``, ``last_activity``) is recalled first,
    whatever its title."""
    deadline = time.monotonic() + SECONDS
    work = _POOL.submit(_recall, ctx, debate_id, topic, lang, parent, deadline)
    try:
        return work.result(timeout=SECONDS)
    except Late:
        work.cancel()  # a queued recall never runs; a running one stops at its next call
        return failed("MEMORY_UNAVAILABLE")
    except ApiError as exc:  # AM's refusal or ours: its code, never its text
        return failed(exc.code)
    except Exception as exc:  # a debate starts without recall rather than not at all
        logger.warning("recall failed: %s", type(exc).__name__)
        return failed("MEMORY_UNAVAILABLE")


def _recall(
    ctx: Ctx, own: str, topic: str, lang: str, parent: dict | None, deadline: float
) -> dict[str, Any]:
    assert ctx.bearer is not None
    door, bearer, workspace = front_door(ctx.platform), ctx.bearer, ctx.workspace

    def call(tool: str, **arguments: Any) -> dict:
        if time.monotonic() >= deadline:  # the start went on without recall: no call after it
            raise ApiError("MEMORY_UNAVAILABLE")
        return door.call(tool, bearer, workspace, arguments, lang=lang)

    rows = call("list_investigations", limit=LISTED).get("investigations")
    rows = rows if isinstance(rows, list) else []
    try:
        picked = by_search(call("search_memory", query=topic, top_k=10), rows, own)
    except ApiError:
        picked = []  # the title match stands on its own
    method = "semantic" if picked else "title"
    first = [parent] if parent else []
    rest = [
        r for r in picked or by_title(rows, topic, own) if not parent or r["id"] != parent["id"]
    ]
    recalled, lines = [], []
    for row in first + rest[: TAKE - len(first)]:
        try:
            answer = call("recall_investigation", investigation_id=row["id"],
                          budget_chars=BUDGET_CHARS, narrative=False)  # fmt: skip
        except AmError as exc:
            if exc.code != "NOT_FOUND":
                raise
            continue  # a parent that was never published: the other matches stand
        found = shown(row, answer, lang)
        if found:
            recalled.append({"id": row["id"], "title": row.get("title") or ""})
            lines += found
    return {"status": "ok" if lines else "none", "method": method, "investigations": recalled,
            "lines": lines, "carried": []}  # fmt: skip

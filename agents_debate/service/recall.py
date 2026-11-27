"""Recall at start (design 12 section 9.8, ruling B22; plan row 8.2).

``debates.start`` asks agents_memory, through the front door with the starting host's own
bearer and within 5 s in total, what earlier debates of the workspace settled or left open:

1. Title match, the default: ``list_investigations``; rows with no finding and the debate's own
   id are dropped; a row is kept when its title shares at least two tokens with the topic
   (``text_tokens``: Latin words plus Chinese character pairs, after short Latin words and stop
   words are dropped); newest first, three at most.
2. Semantic search replaces 1 only when ``search_memory`` answers with a ``results`` list and no
   warning (AM's guard drops ``degraded``: a search with no index, RAGFlow down or the
   workspace's dataset not ready comes back with a warning) and a hit in namespace
   ``investigation`` that 1's rules keep. Recall never depends on it alone (E18): the search is
   waited for ``SEARCH_SECONDS`` at most, then the title match stands on its own.
3. ``recall_investigation`` for each, ``narrative`` false (AM's model prose for three
   investigations could outrun the 5 s) and ``with_items`` true, under a ``budget_chars`` that
   holds the whole investigation; ``decided`` and ``still_open`` only.

A follow-up (``from_debate_id``, ruling B7) recalls its parent first, whatever its title, as one
of the three, named by its own topic and end date; a parent memory does not hold (never
published) is skipped. The parent's open claims and questions are the event's ``carried``
items, which the result document repeats (B8): exactly the open findings its publication wrote,
rebuilt from its stored result and ``include`` (AM's ``still_open`` leaves out an open finding
that has a supporting source, and reads what it fetches).

Each line gets a trust label, then the earlier debate's title and date, then the line as AM
gave it, so the speaker, stance and final state that publish wrote stay (design 12 section
9.3). Only an agreed claim or a verdict on the decided axis is ``settled``; a line with no such
label was written by another tool in the workspace and is ``unlabelled``. Why a line is still
open comes as a code, never as words on the line (I-048 a, I18N-10): AM sends the line as its
summary alone and ``items.still_open`` beside it, and the event's ``gaps`` holds that code (or
None) for each line. The opening instruction ends such a line with the sentence of its code
(``prompt.recall.gap_*``) in the debate's language, as it words the block's header and labels,
and a screen words the code in its reader's language, so no English note is glued to a line of
a Chinese page.

The budget: AM packs the coded items of its three axes first and the two lists read here last,
under the one ``budget_chars``. A budget that cannot hold everything drops the lines before the
items (under 8,000 a published debate of 16 or more items gave its follow-up few lines or none,
while the items it never reads were kept), so the budget asked holds any investigation AM
fetches and the lines are kept here: the still-open lines first (AM's own order between the
two), then the decided lines, while they fit the design's 4,000 characters (design 12 section
9.8). A line that does not fit is dropped whole and a shorter one after it is kept. AM's
no-model narrative answers an empty axis with an English placeholder sentence; it is no
finding and is not shown.

The lines are untrusted text: the runner puts them inside the fence of the opening instruction
only, and not to an ``a2a`` seat unless ``memory.share_with_remote`` is on. Any failure starts
the debate without recall; the ``memory.recalled`` event says why. At the 5 s the work is
cancelled or, once running, makes no further call.
"""

from __future__ import annotations

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as Late
from collections.abc import Callable
from typing import Any

from ..errors import AmError, ApiError
from ..i18n import tr
from ..memory import front_door
from ..protocol.result import Document
from ..utils.prompt_boundary import GAP_CODES
from ..utils.text_tokens import text_tokens
from .context import Ctx

logger = logging.getLogger(__name__)
SECONDS = 5.0
TAKE = 3
BUDGET_CHARS = 1_000_000  # the whole investigation, as AM's Workbench asks (K:SVC-1)
LINE_CHARS = 4000  # what the lines of one investigation may spend (design 12 section 9.8)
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
#: What AM's no-model narrative answers for an empty axis: no finding, never shown.
AM_PLACEHOLDERS = frozenset({
    "Nothing settled yet.",
    "No evidence gaps \u2014 every open finding has supporting provenance.",
})  # fmt: skip
#: A claim or question the parent of a follow-up left open, as publish labelled it (B8).
CARRIED = re.compile(
    r"\[(?P<label>[A-H][1-9][0-9]?|Q[1-9][0-9]*) (?P<state>contested|unanswered|open)"
    r"(?: question)?\] (?P<text>.+)"
)
_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="recall")
SEARCH_SECONDS = 1.5  # how long recall waits for the semantic search; the lines then come by title
#: The searches, in workers of their own: the index can hold AM for half a minute, and a search
#: that slow must not hold a worker a recall needs.
_SEARCH = ThreadPoolExecutor(max_workers=8, thread_name_prefix="recall-search")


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
    """The investigations semantic search points at, or [] when it may not replace the title.
    AM answers a dict with a ``results`` list. Its guard never sends ``degraded``: a degraded
    search (no index, RAGFlow down, the workspace's dataset not ready) comes back with a
    ``warnings`` entry, so a warning, like a ``degraded`` flag, means the title match stands."""
    if not isinstance(found, dict) or not isinstance(found.get("results"), list):
        return []
    if found.get("degraded") or found.get("warnings"):
        return []
    hits = [h.get("metadata") for h in found["results"] if isinstance(h, dict)]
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


def collapse(text: str) -> str:
    return " ".join(text.split())


def gaps(answer: Any) -> dict[str, str]:
    """Why each still-open line is open: ``items.still_open`` as its collapsed summary -> gap code
    (I-048 a, I18N-10). AM packs the items and the lines under one budget and may keep an item
    whose line it dropped, so a line is found by its text, never by its place; by the text as
    the line is shown, whitespace collapsed, since AM checks a summary only for being non-empty
    and sends the same raw string as the line and as the item. A code outside ``GAP_CODES`` is
    none, as is an agents_memory that sends no items."""
    items = answer.get("items") if isinstance(answer, dict) else None
    found = items.get("still_open") if isinstance(items, dict) else None
    return {
        collapse(item["summary"]): item["gap"]
        for item in (found if isinstance(found, list) else [])
        if isinstance(item, dict) and isinstance(item.get("summary"), str)
        and isinstance(item.get("gap"), str) and item["gap"] in GAP_CODES
    }  # fmt: skip


def shown(row: dict, answer: Any, lang: str) -> list[tuple[str, str | None]]:
    """The lines one recalled investigation adds to the opening instruction, each with the gap
    code of its still-open line (``GAP_CODES``) or None. The lines are kept under ``LINE_CHARS``,
    counted as AM counts a line; the decided lines come first on the screen, the still-open ones
    were kept first under the budget."""
    title = " ".join(str(row.get("title") or "").split())
    date = str(row.get("last_activity") or "")[:10]
    coded = gaps(answer)
    kept: dict[str, list[tuple[str, str | None]]] = {"decided": [], "still_open": []}
    spent = 0
    for axis in ("still_open", "decided"):  # AM's own order between the two: the gaps, the settled
        found = answer.get(axis) if isinstance(answer, dict) else None
        for line in found if isinstance(found, list) else []:
            if not isinstance(line, str):
                continue
            text = collapse(line)
            if not text or text in AM_PLACEHOLDERS:
                continue
            if spent + len(text) + 4 > LINE_CHARS:
                continue  # dropped whole, as AM drops it; a shorter line after it may still fit
            spent += len(text) + 4
            label = tr(f"prompt.recall.{trust(line, axis)}", lang)
            kept[axis].append((f'[{label}] "{title}" ({date}): {text}',
                               coded.get(text) if axis == "still_open" else None))  # fmt: skip
    return kept["decided"] + kept["still_open"]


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
            "gaps": [], "carried": []}  # fmt: skip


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


def searched(call: Callable[..., dict[str, Any]], topic: str, deadline: float) -> Any:
    """AM's answer to ``search_memory``, or None when AM refused it or it did not come within
    ``SEARCH_SECONDS`` (or the recall's own deadline): the index can hold AM for half a minute,
    and the title lines must not wait for it (AMMEM-4). A late answer is dropped."""
    work = _SEARCH.submit(call, "search_memory", query=topic, top_k=10)
    try:
        return work.result(timeout=max(0.0, min(SEARCH_SECONDS, deadline - time.monotonic())))
    except ApiError:
        return None  # the title match stands on its own
    except Late:
        return None  # too slow: the search goes on in its own worker and is not read
    finally:
        work.cancel()  # one still waiting for a worker never runs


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
    picked = by_search(searched(call, topic, deadline), rows, own)
    method = "semantic" if picked else "title"
    first = [parent] if parent else []
    rest = [
        r for r in picked or by_title(rows, topic, own) if not parent or r["id"] != parent["id"]
    ]
    recalled, lines, codes = [], [], []
    for row in first + rest[: TAKE - len(first)]:
        try:
            answer = call("recall_investigation", investigation_id=row["id"],
                          budget_chars=BUDGET_CHARS, narrative=False, with_items=True)  # fmt: skip
        except AmError as exc:
            if exc.code != "NOT_FOUND":
                raise
            continue  # a parent that was never published: the other matches stand
        found = shown(row, answer, lang)
        if found:
            recalled.append({"id": row["id"], "title": row.get("title") or ""})
            lines += [line for line, _ in found]
            codes += [code for _, code in found]
    return {"status": "ok" if lines else "none", "method": method, "investigations": recalled,
            "lines": lines, "gaps": codes, "carried": []}  # fmt: skip

"""The claim ledger (design 11 section 4): claims, replies, questions and blind spots, in code.

The ledger is a list of entries, each a stored event (``claim.added``, ``reply.added``,
``claim.status_changed``, ``question.added``, ``question.answered``, ``blind_spot.added``) or a
``told`` mark (the obligations a seat's accepted turn listed; stored in ``turns.obligations``,
not as an event). :func:`view` folds the list into the current tables; every other function is
pure and returns the new entries. Code, not a model, decides what is contested, conceded, agreed
or unanswered; an item a footer cannot apply is dropped and counted, never fatal.

Seats are named by letter (``A`` to ``H``), written by the hub; labels are written by the hub.
Every text here is untrusted agent or room text: it only ever reaches a prompt inside a fence
(:func:`ledger_text`, :func:`evidence_text`, :func:`blind_spots_text`); the obligations line
holds labels and seat letters only (B15).
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from .evidence import contradicted, merge

FINAL = ("conceded", "agreed", "unanswered")
MAX_OBLIGATIONS = 8
MAX_QUESTIONS = 999  # labels Q1 to Q999; one more would break the stored label's CHECK
TEXT = 600  # characters per stored item (design 11 section 4)


def view(log: Iterable[dict]) -> dict[str, Any]:
    """The tables as they stand after ``log``: ``claims`` and ``questions`` by label (each with
    ``n``, its place in the log, for "oldest first", and ``examined``: another seat ever replied
    to it), ``blind_spots`` in order."""
    claims: dict[str, dict] = {}
    questions: dict[str, dict] = {}
    spots: list[dict] = []
    for n, e in enumerate(log):
        kind = e["type"]
        if kind == "claim.added":
            claims[e["label"]] = dict(e, n=n, status="open", replies=[], examined=False)
        elif kind == "reply.added":
            claim = claims[e["claim"]]
            replies = claim["replies"]
            claim["examined"] |= e["seat"] != claim["seat"]
            for r in replies:  # the effect apply_footer() decided, on the rebuts it names
                if e["effect"] == "answers" and _unanswered(r, claim["seat"]):
                    r["answered_round"] = e["round"]
                standing = r["move"] == "rebut" and r["withdrawn_round"] is None
                if e["effect"] == "withdraws" and standing and r["seat"] == e["seat"]:
                    r["withdrawn_round"] = e["round"]
            replies.append(dict(e, n=n, answered_round=None, withdrawn_round=None, told=False))
        elif kind == "claim.status_changed":
            claims[e["label"]]["status"] = e["status"]
        elif kind == "question.added":
            questions[e["label"]] = dict(e, n=n, status="open")
        elif kind == "question.answered":
            questions[e["label"]]["status"] = "answered"
        elif kind == "blind_spot.added":
            spots.append(e)
            if e["source"] == "unanswered_question":
                questions[e["basis"][0]]["status"] = "unanswered"
        elif kind == "told":
            for label in e["labels"]:
                for r in claims.get(label, {}).get("replies", []):
                    if _unanswered(r, e["seat"]):
                        r["told"] = True
    return {"claims": claims, "questions": questions, "blind_spots": spots}


def _unanswered(reply: dict, owner: str) -> bool:
    """A standing rebut by another seat that the owner has not answered."""
    return (
        reply["move"] == "rebut"
        and reply["seat"] != owner
        and reply["withdrawn_round"] is None
        and reply["answered_round"] is None
    )


def obligations(log: list[dict], seat: str) -> list[dict]:
    """What ``seat`` must answer next (4.3): unanswered rebuts on its claims and open questions
    put to it, oldest first, at most 8. Labels and seat letters only (``by`` is a letter or
    ``room``)."""
    v = view(log)
    items: list[tuple[int, dict]] = []
    for c in v["claims"].values():
        if c["seat"] != seat or c["status"] in FINAL:
            continue
        attacks = [r for r in c["replies"] if _unanswered(r, seat)]
        if attacks:
            items.append((attacks[0]["n"], {"label": c["label"], "by": attacks[0]["seat"]}))
    for q in v["questions"].values():
        if q["status"] == "open" and q["to"] == seat:
            items.append((q["n"], {"label": q["label"], "by": q["from"]}))
    return [item for _, item in sorted(items, key=lambda i: i[0])][:MAX_OBLIGATIONS]


def obligation_line(items: list[dict]) -> str:
    """``You must answer: A2 (attacked by seat B), Q4 (asked by the room)``; empty with none."""
    if not items:
        return ""
    parts = []
    for i in items:
        verb = "asked" if i["label"].startswith("Q") else "attacked"
        by = "the room" if i["by"] == "room" else f"seat {i['by']}"
        parts.append(f"{i['label']} ({verb} by {by})")
    return "You must answer: " + ", ".join(parts)


def own_claims(log: list[dict], seat: str) -> list[str]:
    return [c["label"] for c in view(log)["claims"].values() if c["seat"] == seat]


def blind(log: list[dict], seat: str) -> list[dict]:
    """The ledger an opener may see (design 11 section 5): what it and the room wrote, so no
    other seat's opening reaches its instruction."""
    seen: set[str] = set()
    kept = []
    for e in log:
        kind = e["type"]
        if kind in ("claim.added", "question.added"):
            ok = (e.get("seat") or e.get("from")) in (seat, "room")
            if ok:
                seen.add(e["label"])
        elif kind == "reply.added":
            ok = e["claim"] in seen and e["seat"] == seat
        elif kind in ("claim.status_changed", "question.answered"):
            ok = e["label"] in seen
        elif kind == "told":
            ok = e["seat"] == seat
        else:  # a blind spot: only the room's and the hub's
            ok = e.get("created_by") in ("room", "hub")
        if ok:
            kept.append(e)
    return kept


def room_entries(log: list[dict], notes: list[dict], seat: str, round_: int) -> list[dict]:
    """The room's interventions this turn carries: a question becomes a duty (``Qn``) put to
    ``seat``, since the runner hands a note to the seat it names and an untargeted one to the
    next speaker; a flag a ``room_flag`` blind spot."""
    entries: list[dict] = []
    count = len(view(log)["questions"])
    for note in notes:
        text = str(note.get("text") or "")[:TEXT] or "-"
        if note.get("kind") == "question" and count < MAX_QUESTIONS:
            count += 1
            entries.append({"type": "question.added", "label": f"Q{count}", "from": "room",
                            "to": seat, "claim": None,
                            "round": round_, "text": text, "intervention_id": note.get("id")})  # fmt: skip
        elif note.get("kind") == "flag":
            entries.append({"type": "blind_spot.added", "source": "room_flag", "text": text,
                            "basis": [], "created_by": "room", "intervention_id": note.get("id")})  # fmt: skip
    return entries


def apply_footer(
    log: list[dict], seat: str, round_: int, stage: str, footer: Optional[dict],
    told: list[dict], active: Iterable[str], *,
    silent: Optional[Iterable[str]] = None,
    dropped_items: Optional[list[dict[str, str]]] = None,
) -> tuple[list[dict], int]:  # fmt: skip
    """The entries one accepted speech adds (4.2), and how many footer items were dropped.

    ``told`` is what the seat's instruction listed: it is recorded even when the footer was
    broken, so a broken footer is no way out of a duty. ``active`` are the active debaters;
    ``silent`` are debater seat letters that have never spoken (replies to them are refused
    with reason ``silent_seat``). When ``dropped_items`` is given, each dropped item is appended
    as ``{"kind": ..., "reason": ..., ...}`` with no raw agent text.
    In the blind opening a label the seat was not shown is dropped: it could only guess it."""
    v = view(log)
    claims, questions = v["claims"], v["questions"]
    hidden: set[str] = set()
    if stage == "opening":
        shown = view(blind(log, seat))
        hidden = {*claims, *questions} - {*shown["claims"], *shown["questions"]}
    new: list[dict] = []
    if told:
        new.append({"type": "told", "seat": seat, "labels": [i["label"] for i in told]})
    if footer is None:
        return new, 0
    dropped = 0
    silent_set = set(silent or ())
    active_set = set(active)
    sources = footer.get("sources") or []

    def drop(kind: str, reason: str, **extra: str) -> None:
        nonlocal dropped
        dropped += 1
        if dropped_items is not None:
            dropped_items.append({"kind": kind, **extra, "reason": reason})

    def evidence(refs: list[int]) -> list[dict]:
        return [sources[i - 1] for i in refs if i <= len(sources)]

    mine = sum(1 for c in claims.values() if c["seat"] == seat)
    for claim in footer.get("claims") or []:
        if stage == "closing":  # LATE_CLAIM: nobody could examine it
            drop("claim", "late_claim")
            continue
        if mine >= 99:
            drop("claim", "claim_limit")
            continue
        mine += 1
        new.append({"type": "claim.added", "label": f"{seat}{mine}", "seat": seat,
                    "round": round_, "text": claim["text"],
                    "evidence": evidence(claim.get("sources") or [])})  # fmt: skip
    for reply in footer.get("replies") or []:
        label = reply["claim"]
        if label in hidden:
            drop("reply", "hidden_in_opening", label=label)
            continue
        if label[:1] in silent_set:
            drop("reply", "silent_seat", label=label)
            continue
        entries, reason = _reply(claims, seat, round_, reply, active_set)
        if entries is None:
            drop("reply", reason or "invalid_reply", label=label)
            continue
        entries[0]["evidence"] = evidence(reply.get("sources") or [])
        new += entries
        v = view([*log, *new])  # a later reply in the same footer sees this one
        claims = v["claims"]
    for answer in footer.get("answers") or []:
        q_label = answer["question"]
        q = questions.get(q_label)
        if q is None:
            drop("answer", "unknown_question", label=q_label)
            continue
        if q["label"] in hidden:
            drop("answer", "hidden_in_opening", label=q_label)
            continue
        if q["status"] != "open":
            drop("answer", "question_closed", label=q_label)
            continue
        if q["to"] not in (None, seat):
            drop("answer", "wrong_seat", label=q_label)
            continue
        if q["from"] == seat:  # nobody answers its own question
            drop("answer", "own_question", label=q_label)
            continue
        q["status"] = "answered"
        new.append({"type": "question.answered", "label": q["label"], "seat": seat,
                    "round": round_, "text": answer["text"]})  # fmt: skip
    count = len(questions)
    for ask in footer.get("open_questions") or []:
        to, about = ask.get("to"), ask.get("claim")
        if to == seat:
            drop("question", "self_target")
            continue
        if count >= MAX_QUESTIONS:
            drop("question", "question_limit")
            continue
        if to is not None and to not in active_set:
            drop("question", "inactive_seat", target=to)
            continue
        if about is not None and about in hidden:
            drop("question", "hidden_in_opening", label=about)
            continue
        if about is not None and about[:1] in silent_set:
            drop("question", "silent_seat", label=about)
            continue
        if about is not None and about not in claims:
            drop("question", "unknown_claim", label=about)
            continue
        count += 1
        new.append({"type": "question.added", "label": f"Q{count}", "from": seat, "to": to,
                    "claim": about, "round": round_, "text": ask["text"]})  # fmt: skip
    return new, dropped


def _reply(
    claims: dict, seat: str, round_: int, reply: dict, active: set
) -> tuple[Optional[list], Optional[str]]:
    """One reply's entries (4.2), or ``(None, reason)`` when it is dropped: an unknown label,
    a claim in a final state, or a move its guard does not allow."""
    claim = claims.get(reply["claim"])
    if claim is None:
        return None, "unknown_claim"
    if claim["status"] in FINAL:
        return None, "final_claim"
    move, owner, status = reply["move"], claim["seat"] == seat, claim["status"]
    effect, to = None, None
    if owner and move == "concede":
        to = "conceded"
    elif owner:  # rebut or clarify of its own claim answers the attacks on it
        if status != "contested":
            return None, "own_claim_not_contested"
        effect = "answers"
    elif move == "rebut":
        to = "contested" if status == "open" else None
    elif move == "concede":
        effect = "withdraws"
        latest = {r["seat"]: r["move"] for r in claim["replies"]} | {seat: "concede"}
        conceded = {s for s, m in latest.items() if m == "concede"}
        if (active | {seat}) - {claim["seat"]} <= conceded:  # every other active debater
            to = "agreed"
        elif status == "contested" and not any(  # F52: every rebut withdrawn, back to open
            r["move"] == "rebut" and r["withdrawn_round"] is None
            and r["seat"] not in (seat, claim["seat"]) for r in claim["replies"]
        ):  # fmt: skip
            to = "open"
    entries = [{"type": "reply.added", "claim": claim["label"], "seat": seat, "round": round_,
                "move": move, "text": reply["text"], "effect": effect}]  # fmt: skip
    if to:
        entries.append({"type": "claim.status_changed", "label": claim["label"], "status": to,
                        "round": round_})  # fmt: skip
    return entries, None


def close(log: list[dict]) -> list[dict]:
    """After the closing round: an attack the owner was told to answer and did not leaves its
    claim ``unanswered``; an open question ends ``unanswered``; an open claim no other seat ever
    replied to is ``unexamined`` (F52). One blind spot for each (4.4)."""
    v = view(log)
    new: list[dict] = []
    for c in v["claims"].values():
        basis = [c["label"]]
        if c["status"] == "contested" and any(
            r["told"] and _unanswered(r, c["seat"]) for r in c["replies"]
        ):
            new.append({"type": "claim.status_changed", "label": c["label"],
                        "status": "unanswered", "round": None})  # fmt: skip
            new.append(_spot("unanswered_attack", c["text"], basis))
        elif c["status"] == "open" and not c["examined"]:
            new.append(_spot("unexamined_claim", c["text"], basis))
    for q in v["questions"].values():
        if q["status"] == "open":
            new.append(_spot("unanswered_question", q["text"], [q["label"]]))
    return new


def judge_entries(spots: list[dict]) -> list[dict]:
    """The judge's ``judge_note`` blind spots; they never change a claim's state."""
    return [
        {"type": "blind_spot.added", "source": "judge_note", "text": s["text"][:TEXT],
         "basis": list(s.get("basis") or []), "created_by": "judge"}
        for s in spots
    ]  # fmt: skip


def _spot(source: str, text: str, basis: list[str]) -> dict:
    return {"type": "blind_spot.added", "source": source, "text": text, "basis": basis,
            "created_by": "hub"}  # fmt: skip


def ledger_items(log: list[dict], first: Iterable[str] = ()) -> list[str]:
    """The ledger's items as data for a prompt, in the order :func:`ledger_text` writes them:
    each claim with its replies, then each question, one item each, so a caller may cut the end
    by whole items."""
    v = view(log)
    duty = set(first)
    duty |= {q["claim"] for q in v["questions"].values() if q["label"] in duty and q["claim"]}
    items: list[tuple[int, int, str]] = []
    for c in v["claims"].values():
        lines = [f'{c["label"]} [{c["status"]}] seat {c["seat"]}, round {c["round"]}: {c["text"]}']
        for r in c["replies"]:
            lines.append(f'  - seat {r["seat"]} {r["move"]}, round {r["round"]}: {r["text"]}')
        items.append(_rank(c, c["status"] in FINAL, duty, "\n".join(lines)))
    for q in v["questions"].values():
        to = f'seat {q["to"]}' if q["to"] else "anyone"
        by = "the room" if q["from"] == "room" else f'seat {q["from"]}'
        line = f'{q["label"]} [{q["status"]}] asked by {by} of {to}: {q["text"]}'
        items.append(_rank(q, q["status"] != "open", duty, line))
    return [text for *_, text in sorted(items)]


def ledger_text(log: list[dict], first: Iterable[str] = ()) -> str:
    """The ledger as data for a prompt; the caller fences it and may cut its end (design 11
    section 11). So a cut drops the least needed items: the labels in ``first`` (a seat's
    duties) and the claims their questions test come first, then open and contested items
    oldest first, then settled ones newest first."""
    return "\n".join(ledger_items(log, first))


def _line(text: Any) -> str:
    """Untrusted text as one line that breaks no column: a run of whitespace is one space, and a
    pipe is written ``%7C``, as an address encodes it (``result.url_text``)."""
    return " ".join(str(text).split()).replace("|", "%7C")


def evidence_text(log: list[dict]) -> str:
    """The evidence table as data for a prompt (design 11 section 6): one line per source the
    ledger holds for a claim or for a reply to one, numbered ``S1``, ``S2`` ... in the order of
    first citation (the result document's ids), with the states the hub measured; then one line
    naming the claims that hold none. A source cited more than once is one line, its states
    merged as the result document merges them (:func:`evidence.merge`), and ``contradicted`` is
    computed from the replies as ``service/ledger.py`` computes it. One line per item, so the
    caller may cut its end; the caller fences it."""
    v = view(log)
    rows: dict[str, dict] = {}

    def cite(items: list[dict], by: str, label: str, side: Optional[str], flag: bool) -> None:
        for e in items:
            key = e["url"].rstrip("/")
            row = rows.get(key)
            if row is None:
                row = rows[key] = {
                    "id": f"S{len(rows) + 1}", "url": e["url"], "title": e.get("title") or "",
                    "by": [], "supports": [], "against": [], "reachable": e.get("reachable"),
                    "grounded": e.get("grounded"), "contradicted": False,
                }  # fmt: skip
            row["title"] = row["title"] or e.get("title") or ""
            row["reachable"] = merge(row["reachable"], e.get("reachable"))
            row["grounded"] = merge(row["grounded"], e.get("grounded"))
            row["contradicted"] |= flag
            if by not in row["by"]:
                row["by"].append(by)
            if side and label not in row[side]:
                row[side].append(label)

    def state(value: Any, unknown: str) -> str:
        """A measured state as one word: what was not measured is the ``unknown`` word, never no."""
        return "yes" if value is True else "no" if value is False else unknown

    for c in v["claims"].values():
        said = [
            (r["seat"], r["move"], r["withdrawn_round"], r.get("evidence")) for r in c["replies"]
        ]
        own = c.get("evidence") or []
        cite(own, c["seat"], c["label"], "supports", contradicted(c["seat"], said))
        for r in c["replies"]:
            side = (
                "supports"
                if r["seat"] == c["seat"]
                else "against" if r["move"] == "rebut" else None
            )
            cite(r.get("evidence") or [], r["seat"], c["label"], side, False)
    lines = []
    for row in rows.values():
        joined = {side: ", ".join(row[side]) or "-" for side in ("supports", "against")}
        lines.append(
            f"{row['id']} {_line(row['url'])} | {_line(row['title']) or '-'} | cited by"
            f" {', '.join(row['by'])} | supports {joined['supports']} | against"
            f" {joined['against']} | reachable {state(row['reachable'], 'not checked')} | grounded"
            f" {state(row['grounded'], 'unknown')} | contradicted"
            f" {'yes' if row['contradicted'] else 'no'}"
        )
    held = {
        label for row in rows.values() for side in ("supports", "against") for label in row[side]
    }
    bare = [label for label in v["claims"] if label not in held]
    if bare:
        lines.append("Claims with no source in the ledger: " + ", ".join(bare))
    return "\n".join(lines)


def blind_spots_text(log: list[dict]) -> str:
    """The hub's blind spots as data for a prompt (design 11 section 4.4): one line each, in the
    order the ledger gained them, its source and the labels it rests on (both written by the
    hub) before its text. One line per item, so the caller may cut its end; the caller fences
    it."""
    lines = []
    for s in view(log)["blind_spots"]:
        basis = ", ".join(_line(b) for b in s.get("basis") or [])
        lines.append(f"{s['source']}" + (f" [{basis}]" if basis else "") + f": {_line(s['text'])}")
    return "\n".join(lines)


def _rank(item: dict, settled: bool, duty: set, text: str) -> tuple[int, int, str]:
    if item["label"] in duty:
        return 0, item["n"], text
    return (2, -item["n"], text) if settled else (1, item["n"], text)

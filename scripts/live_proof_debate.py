"""The debate the proof plays, on the stack ``live_proof.py`` started: its script (``SPEECHES``,
``TURNS``, ``ORDER``: every text is written here, no model wrote any of it), the two browsers that
follow it (``two_browsers``) and the three faces that steer and read it (``steer``, ``after``);
``asked`` and ``talk`` are the proof's MCP client. Each face follows the debate its own way (the
CLI's ``debates watch``, the API's event stream, MCP's ``debate_events``). A step's last line goes
into ``p.facts`` (``Proof.note``), and ``live_proof_support`` reads those and says which clause is
true.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
import threading
from contextlib import suppress
from typing import TYPE_CHECKING

import httpx

from scripts import live_proof_support as L
from scripts.live_proof_support import DEBATE
from scripts.record_demo_text import Turn
from tests.runner.scripted import JOIN_VERDICT, say

if TYPE_CHECKING:  # the run's own context: ``live_proof`` imports this module
    from scripts.live_proof import Proof

TOOLS = {"debate_pause", "debate_resume", "debate_intervene", "debate_get", "debate_create", "debate_result", "debate_events"}  # fmt: skip
#: The MCP face of ``events.list``, which the CLI's watch polls: here, one page read after the end.
EVENTS = "debate_events"

# The debate: four debater seats (A the local one, B the connected one, C the remote one, D the
# person's) and a judge, over three rounds: opening, rebuttal, closing. The first speaker moves one
# seat a round, so the order is fixed. Every text is written here: no model wrote any of it.
# fmt: off


def _source(page: str, title: str) -> dict:
    """A source the script cites, at an address nothing contacts (the link check is off)."""
    return {"url": f"https://example.org/{page}", "title": title}


TOPIC = "Should the team split its test suite?"
ANSWER, KEPT = "The unit layer first, the end-to-end layer last.", "The full run stays on nightly."
D1 = "Keep the full run nightly until a split run proves itself."
HALVED = "The halving was measured on the unit layer only."
RUNS = _source("split-runs", "Split run history")
SPEECHES: dict[str, str] = {
    "A:opening": say(
        "Fast feedback matters more than one big run. Splitting the suite by layer lets every commit see unit results in minutes, and the end-to-end layer runs only when the units pass.",
        confidence=0.7,
        claims=[{"text": "CI time halves when the suite is split by layer.", "sources": [1]},
                {"text": "A split suite isolates flaky end-to-end tests.", "sources": [2]}],
        open_questions=[{"text": "Which layer would you run first?", "to": "D", "claim": None}],
        would_change_my_mind="A measured run that saves no time.",
        sources=[_source("ci-split", "CI split report"), _source("flaky-tests", "Flaky tests, a field study")],
    ),
    "B:opening": say(
        "One big run is the only run that sees the whole system. A split suite can pass on every layer and still hide a failure that only the full run catches.",
        confidence=0.7,
        claims=[{"text": "A split suite hides failures only the full run catches.", "sources": [1]}],
        would_change_my_mind="A split run that catches every regression the full run catches.",
        sources=[_source("full-run", "Full-run incident review")],
    ),
    "C:opening": say(
        "Before choosing, measure what the suite costs today: the flaky-test rate decides whether a split saves time or only moves the waits.",
        confidence=0.6,
        claims=[{"text": "The flaky-test rate decides whether a split helps.", "sources": [1]}],
        would_change_my_mind="A measured flaky-test rate under one percent.",
        sources=[_source("flaky-rate", "Flaky-test rate, a survey")],
    ),
    "B:rebuttal": say(
        "The halving was measured on the unit layer only, so the end-to-end layer still takes as long.",
        confidence=0.6,
        replies=[{"claim": "A1", "move": "rebut", "text": HALVED, "sources": [1]}],
        sources=[RUNS],
    ),
    "C:rebuttal": say(
        "No split run has been shown to catch what the full run catches, so the full run should stay on.",
        confidence=0.6,
        replies=[{"claim": "D1", "move": "rebut", "sources": [1], "text": "No split run has been shown to catch what the full run catches."}],
        sources=[RUNS],
    ),
    "A:rebuttal": say(
        "Fair: the report measured the unit layer only, so I give up the halving claim. But no split run has been shown to catch what the full run catches.",
        confidence=0.5,
        replies=[{"claim": "A1", "move": "concede", "text": HALVED},
                 {"claim": "B1", "move": "rebut", "sources": [1], "text": "No failure data from a split run was shown."},
                 {"claim": "D1", "move": "rebut", "sources": [1], "text": "No split run has caught every regression."}],
        open_questions=[{"text": "Did a split run ever hide a real failure?", "to": None, "claim": "B1"}],
        sources=[RUNS],
    ),
    "C:closing": say(
        "Measure the flaky-test rate first, then decide whether to split.",
        confidence=0.6,
        would_change_my_mind="A measured flaky-test rate under one percent.",
    ),
    "A:closing": say(
        "Split by layer, and keep the full run nightly until a split run has caught a regression.",
        confidence=0.6,
        would_change_my_mind="A split run that hides a regression the full run catches.",
    ),
    "B:closing": say(
        "Keep one big run until a split run proves it catches what the full run catches.",
        confidence=0.6,
        replies=[{"claim": "B1", "move": "clarify", "text": KEPT}],
        would_change_my_mind="A split run that caught every regression.",
    ),
}
#: The human seat's three turns as the turn form takes them (``fill``), by the key of their turn.
TURNS = {
    "D:opening": Turn("Unit first, then end-to-end.", claim=D1),
    "D:rebuttal": Turn("The unit layer first, the end-to-end layer last.", answer=("Q1", ANSWER), move=("D1", "clarify", KEPT)),
    "D:closing": Turn("Keep the full run nightly.", move=("D1", "clarify", KEPT), would_change="A split run that caught every regression."),
}
#: The twelve turns in the order the room shows them (the seat's letter, a colon, the stage): the
#: engine seats supporters first, then neutrals, then opposers, each as the roster lists them, and
#: the first speaker moves one seat a round. Four debaters over three rounds; then the judge.
ORDER = ["A:opening", "C:opening", "B:opening", "D:opening", "C:rebuttal", "B:rebuttal", "D:rebuttal", "A:rebuttal", "B:closing", "D:closing", "A:closing", "C:closing"]
VERDICT = JOIN_VERDICT  # the judge's answer: a recommendation and one blind spot
#: The report's sections (the web app's test ids) and, in a scripted run, a text each one holds.
REPORT = [("claim-map-section", "CI time halves"), ("evidence-section", "example.org/ci-split"), ("concessions-section", HALVED), ("questions-section", "Did a split run ever hide"), ("blind-spots-section", "never measured")]
ROSTER = [
    {"name": "Ada", "stance": "support", "kind": "claude_code", "model": "haiku"},
    {"name": "Bo", "stance": "oppose", "kind": "connected", "agent": "bo-box"},
    {"name": "Cy", "stance": "neutral", "kind": "a2a", "agent": "cy-remote"},
    {"name": "Lin", "stance": "oppose", "kind": "human"},
    {"name": "Judge", "stance": "judge", "kind": "claude_code", "model": "haiku"},
]
CONFIG = {"rounds": 3, "web_search": False}
DRAFTS = {"cli": "Should a draft come from the command line?", "mcp": "Should a draft come through MCP?"}
DRAFT_SEATS = [{"name": "Ana", "stance": "support", "kind": "claude_code"}, {"name": "Ben", "stance": "oppose", "kind": "claude_code"}]
#: What each face says to the running debate.
NOTES = {
    "http_api": "A note from the HTTP API: keep to the measured numbers.",
    "cli": "A note from the command line: name the source of each claim.",
    "mcp": "A note through MCP: the flaky-test rate is still unmeasured.",
}
# fmt: on


def told(events: list[dict]) -> bool:
    """Every speech came through a reader, and the end."""
    speeches = sum(event["type"] == "speech.accepted" for event in events)
    return speeches == len(ORDER) and any(event["type"] == "debate.completed" for event in events)


async def asked(session, calls: list[tuple[str, dict]]) -> list[dict]:
    """``calls`` in order, each as one record: the tool, its arguments, its error, and what it
    answers of a debate's id and status, a document's schema and an intervention's id. A page of
    events keeps every item's seq and type too (``items``): ``told`` reads a follow from them."""
    # fmt: off
    if calls[0][0] == "tools/list":
        names = [tool.name for tool in (await session.list_tools()).tools]
        return [{"tool": "tools/list", "names": names}, *await asked(session, calls[1:])]
    records = []
    for tool, arguments in calls:
        result = await session.call_tool(tool, arguments)
        body = result.structuredContent or {}
        page = {"items": [{"seq": item["seq"], "type": item["type"]} for item in body.get("items") or []]} if tool == EVENTS else {}
        records.append({"tool": tool, "arguments": arguments, "error": body.get("error") if result.isError else None, **{key: body[key] for key in ("id", "status", "schema", "intervention_id") if key in body}, **page, "answer": json.dumps(body, ensure_ascii=False)[:2000]})
    return records


async def talk(transport: str, env: dict, base: str, calls: list[tuple[str, dict]]) -> list[dict]:
    """One MCP session on ``transport``, ``calls`` through it, the venv's ``mcp`` as the client."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from mcp.client.streamable_http import streamable_http_client

    # fmt: off
    if transport == "stdio":  # the stdio server: a process of its own, and a client of the API
        server = StdioServerParameters(command=DEBATE[0], args=[*DEBATE[1:], "mcp", "serve"], env=env, cwd=str(L.ROOT))
        async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            return await asked(session, calls)
    async with (  # the API's own endpoint, with the bearer its HTTP face takes
        httpx.AsyncClient(headers={"Authorization": f"Bearer {env['AGENTS_MEMORY_API_KEY']}"}, trust_env=False) as http,
        streamable_http_client(f"{base}/ad/v1/mcp/", http_client=http) as streams,
        ClientSession(streams[0], streams[1]) as session,
    ):
        await session.initialize()
        return await asked(session, calls)
    # fmt: on


def two_browsers(p: Proof, pw, remote, debate: dict, gate: Path | None) -> None:
    """Two browsers, two members: both on the room's page before the debate starts (a draft's room
    page is its lobby, which moves everyone into the room when the debate starts), and so before
    its first speech; both follow it to its end and read its result, then the follow-up's Memory
    tab. ``gate`` is the stand-in's (None when the CLI itself plays)."""
    a, b, expect, flow = p.a, p.b, p.expect, p.flow
    d = debate["id"]
    room, one = f"/w/{p.team}/debates/{d}/room", f"/ad/v1/w/{p.team}/debates/{d}"
    opened, kinds = {}, []
    for member in (a, b):
        browser = pw.chromium.launch()  # its own instance, never a second context of the first
        page = flow.opened(browser, p.base, member.email)  # one context, 1440x900, signed in
        page.set_default_timeout(30000)
        page.goto(p.base + room)  # a draft's room page opens on its lobby
        opened[member.user_id] = (browser, page)
    host, guest = opened[a.user_id][1], opened[b.user_id][1]
    expect(guest.get_by_text("Waiting for the host to start", exact=False)).to_be_visible()
    expect(host.get_by_test_id(f"lobby-seat-status-{flow.SEAT}")).to_have_text("(here)")
    # fmt: off
    p.ok("debates.start", debate_id=d)  # over HTTP, as A, with both on the room's page
    follower = threading.Thread(target=lambda: kinds.extend(L.stream_types(p.base, b.token, f"{one}/events/stream")), daemon=True)  # a member follows the stream
    follower.start()
    watch = p.spawn([*DEBATE, "--json", "--workspace", p.team, "debates", "watch", d], "cli-watch.jsonl", p.client_env)  # and the CLI watches
    for page in (host, guest):
        expect(page).to_have_url(p.base + room)  # the lobby moved everyone into the room
        flow.connected(page)
    before = sum(event["type"] == "speech.accepted" for event in p.ok("events.list", debate_id=d, after_seq=0, limit=200)["items"])
    for member, (browser, page) in opened.items():
        size = page.viewport_size or {}
        p.facts["browsers"].append({"member": member, "browser": id(browser), "contexts": len(browser.contexts),
                                    "viewport": f"{size['width']}x{size['height']}", "before": before})
    flow.ledger("people")(host)  # A follows the seat from the People panel
    flow.seat_taken(guest, take=False)  # B takes the human seat in the browser
    flow.seat_taken(guest, take=True)
    expect(host.get_by_test_id(f"seat-{flow.SEAT}")).to_contain_text(f"{b.email.split('@')[0]} (here)")
    steer(p, d)
    if gate is not None:
        gate.touch()  # the first speech starts now, with both in the room
    p.wait_turn(guest)  # round 1: the person's turn, once the three agents have opened
    for name, page in (("a", host), ("b", guest)):
        flow.ledger("claims")(page)
        p.shot(page, f"{name}-live-room")  # the stream and the ledger's claims, side by side
        flow.ledger("people")(page)
        p.shot(page, f"{name}-people")
    for key, picture in (("D:opening", ""), ("D:rebuttal", "b-turn-form"), ("D:closing", "")):
        if key != "D:opening":
            p.wait_turn(guest)
        flow.turn_form(guest)
        if picture:
            p.shot(guest, picture)  # the turn form, on its duties
        p.fill(guest, TURNS[key])
    for page in (host, guest):
        expect(page.get_by_role("link", name="Read the report").first).to_be_visible(timeout=300000)
    collected(p, d, remote)
    shown = [[article.get_attribute("id") for article in page.locator("article.speech").all()] for page in (host, guest)]
    wanted = [f"seq-{seq}" for seq in p.facts["speeches"]["seqs"]]  # each accepted speech, in its stored order
    for fact, ids in zip(p.facts["browsers"], shown):
        fact |= {"seen": len(ids), "order": ids == wanted}
    with suppress(subprocess.TimeoutExpired):  # still running at the end: the step reads false below
        watch.wait(timeout=180)
    watched = [json.loads(line) for line in (p.work / "cli-watch.jsonl").read_text().splitlines() if line.startswith("{")]
    p.note("cli", "watch", f"agents-debate --json --workspace <team> debates watch {d}", watch.returncode == 0 and told(watched), exit=watch.returncode, events=len(watched))
    follower.join(timeout=60)
    p.note("http_api", "stream", f"GET /ad/v1/w/<team>/debates/{d}/events/stream (as B)", told([{"type": kind} for kind in kinds]), frames=len(kinds))
    p.keep("faces/http-stream.json", json.dumps(kinds))
    report = f"{p.base}/w/{p.team}/debates/{d}/report"
    for name, page in (("a", host), ("b", guest)):
        page.get_by_role("link", name="Read the report").first.click()
        expect(page).to_have_url(report)
        for part, text in REPORT:  # the result screen, with its sections
            section = page.get_by_test_id(part)
            expect(section).to_be_visible(timeout=60000)
            if gate is not None:
                expect(section).to_contain_text(text)
        page.screenshot(path=str(p.shots / f"{name}-result.png"), full_page=True)
    p.later = after(p, d)
    later = f"{p.base}/w/{p.team}/debates/{p.later}/room"
    for name, page in (("a", host), ("b", guest)):
        page.goto(later)
        flow.ledger("memory")(page)  # the follow-up's Memory tab, in both
        expect(page.get_by_test_id("memory-recalled-list").locator(f"a[href='/w/{p.team}/debates/{d}/report']")).to_be_visible()
        p.shot(page, f"{name}-follow-up-memory")
    p.wait_turn(host)  # the follow-up's human seat is its starter's: A's own turn form
    flow.turn_form(host)
    p.shot(host, "a-follow-up-turn-form")
    # fmt: on


def steer(p: Proof, d: str) -> None:
    """The same debate, steered and read from each face while it runs: a pause and a resume (the
    HTTP API's, the CLI's, and MCP's: a pause over stdio, a resume through the API's MCP
    endpoint), an intervention from each, and ``debate_get`` over MCP."""
    one = f"/ad/v1/w/<team>/debates/{d}"  # as the transcript spells it
    ws = {"debate_id": d, "workspace_id": p.team}
    L.until(lambda: p.call("debates.get", ws=p.team, debate_id=d)[1]["status"] == "running")

    def http(step: str, want: str, **fields: object) -> None:
        code, body = p.call(f"debates.{step}", ws=p.team, debate_id=d, **fields)
        p.note("http_api", step, f"POST {one}/{step} (as A)", code == 200 and body.get("status") == want, code=code, status=body.get("status"), answer=str(body)[:2000])  # fmt: skip

    def state(want: str):  # a CLI pause or resume: exit 0, and the debate left in ``want``
        return lambda code, body: code == 0 and body.get("status") == want

    def left(want: str | None):  # an MCP call answered without error, the debate left in ``want``
        return lambda answer: not answer["error"] and (want is None or answer.get("status") == want)

    # fmt: off
    http("pause", "paused", note="paused over the HTTP API")
    http("resume", "running")
    code, body = p.call("interventions.post", ws=p.team, debate_id=d, text=NOTES["http_api"], kind="comment")
    p.note("http_api", "intervention", f"POST {one}/interventions (as A)", code == 202, answer=str(body)[:2000], intervention_id=(body or {}).get("intervention_id"))
    p.cli("intervention", "debates", "say", d, NOTES["cli"], "--kind", "comment")
    p.cli("pause", "debates", "pause", d, ok=state("paused"))
    p.cli("resume", "debates", "resume", d, ok=state("running"))
    p.mcp(
        "stdio",
        ("tools_list", "tools/list", {}, lambda answer: TOOLS <= set(answer["names"])),
        ("pause", "debate_pause", ws, left("paused")),
        ("intervention", "debate_intervene", {**ws, "text": NOTES["mcp"], "kind": "comment"}, left(None)),
        ("get", "debate_get", ws, lambda answer: not answer["error"] and answer.get("id") == d),
    )
    p.mcp("http", ("http_face", "debate_resume", ws, left("running")))
    # fmt: on


def collected(p: Proof, d: str, remote) -> None:
    """The debate's stored events, the seat process's log, the service's own access log and the A2A
    server's sends, read into the facts (``L.took_part``: who spoke, what the turn form answered,
    what each face's intervention reached); the events, the seat's log as it was read and the sends
    are kept in the bundle."""
    items = p.keep_events(d, "debate-1.events.json")
    # fmt: off
    log = (p.work / "seat.log").read_text(errors="replace")
    access = (p.work / "serve.log").read_text(errors="replace")  # the service's own record of what it was asked
    agent = p.ok("agents.get", agent_id="cy-remote")  # healthy once its card was read and its probe answered
    L.took_part(p.facts, d, items, log, access, remote.state.sends, agent)
    p.keep("a2a-server.json", p.redactor.json({"sent": remote.state.sends, **p.facts["a2a"]}))
    p.keep("seat.log", log)  # as the clause read it: by the end of the run the log holds the follow-up's turn too
    # fmt: on


def after(p: Proof, d: str) -> str:
    """After the end: the debate's events through MCP (how that face follows it), the result from
    each face; a draft from the CLI and one from an MCP tool, each read back over HTTP; A
    publishes; the follow-up is created and started, and recalls. Returns the follow-up's id."""
    ws = {"workspace_id": p.team}
    result = p.ok("result.get", debate_id=d)
    p.facts["result"] = L.sections(result)
    p.keep("debate-1.result.json", p.redactor.json(result))
    # fmt: off
    p.note("http_api", "result", f"GET /ad/v1/w/<team>/debates/{d}/result (as A)", L.document_holds(p.facts["result"]))
    p.cli("result", "result", "show", d, "--format", "json", ok=lambda code, body: code == 0 and body.get("schema") == L.SCHEMA)
    p.mcp(
        "stdio",
        ("events", EVENTS, {"debate_id": d, **ws, "limit": 200}, lambda answer: not answer["error"] and told(answer["items"])),
        ("result", "debate_result", {"debate_id": d, **ws}, lambda answer: not answer["error"] and answer.get("schema") == L.SCHEMA),
        ("create", "debate_create", {"topic": DRAFTS["mcp"], "seats": DRAFT_SEATS, **ws}, lambda answer: not answer["error"] and answer.get("status") == "draft"),
    )
    seats = [part for seat in DRAFT_SEATS for part in ("--seat", ":".join(seat[name] for name in ("name", "stance", "kind")))]
    p.cli("create", "debates", "create", DRAFTS["cli"], *seats, ok=lambda code, body: code == 0 and body.get("status") == "draft")
    for face in ("cli", "mcp"):
        draft = p.facts["faces"][face]["create"]
        found = p.ok("debates.get", debate_id=draft["id"]) if draft.get("id") else {}
        p.note(face, "read_back", "GET /ad/v1/w/<team>/debates/<id> (as A)", found.get("status") == "draft" and found.get("topic") == DRAFTS[face], status=found.get("status"))
    publication = p.ok("memory.publish", debate_id=d)
    second = p.ok("debates.create", 201, topic=TOPIC, seats=ROSTER, config=CONFIG, from_debate_id=d, start=True)
    items = p.keep_events(second["id"], "debate-2.events.json")
    recalled = next((event["payload"] for event in items if event["type"] == "memory.recalled"), None)
    p.facts["recall"] = {"published": str(publication["investigation_id"]), "from_debate_id": d, "follow_up": second["id"], "event": recalled}
    # fmt: on
    return second["id"]

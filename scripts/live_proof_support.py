"""The parts of the live proof its unit tests read, and what it shares with them; ``live_proof.py``
runs the proof.

``SPEECHES`` is the debate the stand-ins play (the scripted CLI of ``tests/runner/scripted.py``
where a seat would be the Claude CLI, ``remote()`` for the A2A seat) and ``TURNS`` what the person
types into the turn form. ``took_part`` reads a debate's stored events into a run's facts, and
``evaluate`` reads those and says which clause is true; ``exit_code`` turns that into the script's
exit. ``Redactor`` keeps every secret, the home folder, the two checkouts and the host's name out
of the evidence bundle. Nothing here starts the service or a browser: only ``remote()`` opens a
port, on loopback.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import tempfile
import time
from importlib.metadata import version
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anyio
import httpx

from agents_debate.protocol.result import CLAIM_MAP
from agents_debate.providers.a2a import PROBE_TEXT
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider
from scripts.record_demo_text import Turn
from tests.runner.scripted import JOIN_VERDICT, STAGES, say
from tests.service.support import am_root

ROOT = Path(__file__).resolve().parents[1]

SECTIONS = ("claims", "evidence", "concessions", "open_questions", "blind_spots")
SCREEN, SCHEMA = "1440x900", "debate-result/1"
#: The one clause the owner's missing debater login can leave out, and how that is said.
LOGIN, KEY = "local_claude_code_seat", "SKIPPED: CLAUDE_CODE_OAUTH_TOKEN"
#: The A2A seat's speeches are scripted in every run: no model stands behind its server.
A2A_SEAT = "scripted"
#: What each face must have done, by the step its transcript keeps (all true: the face's clause).
# fmt: off
STEPS = {
    "http_api": ("create", "stream", "intervention", "pause", "resume", "result"),
    "cli": ("watch", "intervention", "pause", "resume", "result", "create", "read_back"),
    "mcp": ("tools_list", "pause", "intervention", "get", "http_face", "result", "create", "read_back"),
}
#: A debate the proof still has to stop before it lets the stack go.
LIVE = ("queued", "running", "paused")
#: The files of the bundle that show each clause (the ones the run wrote).
FILES = {
    "two_browsers": tuple(f"shots/{side}-{name}.png" for name in ("live-room", "people", "turn-form", "result") for side in ("a", "b")),
    "local_claude_code_seat": ("debate-1.events.json", "probe.json"),  # the probe says why, when it is skipped
    "connected_seat_second_process": ("seat.log", "debate-1.events.json"),
    "remote_a2a_seat": ("a2a-server.json", "debate-1.events.json"),
    "result_document": ("debate-1.result.json", "shots/a-result.png", "shots/b-result.png"),
    "second_debate_recalls": ("debate-2.events.json", "debate-1.events.json", "shots/a-follow-up-memory.png", "shots/b-follow-up-memory.png"),
    "cli": ("faces/cli.json", "faces/cli-watch.jsonl"),
    "http_api": ("faces/http_api.json", "faces/http-stream.json"),
    "mcp": ("faces/mcp.json",),
}

# The debate: four debater seats (A the local one, B the connected one, C the remote one, D the
# person's) and a judge, over three rounds: opening, rebuttal, closing. The first speaker moves one
# seat a round, so the order is fixed. Every text is written here: no model wrote any of it.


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
RUNNERS = ["serve --with-runner: its runner offers claude_code", "a second runner: --kinds claude_code,a2a"]
# fmt: on


def told(events: list[dict]) -> bool:
    """Every speech came through a reader, and the end."""
    speeches = sum(event["type"] == "speech.accepted" for event in events)
    return speeches == len(ORDER) and any(event["type"] == "debate.completed" for event in events)


def until(what, seconds: float = 90) -> None:
    """Wait for ``what()`` to be true."""
    deadline = time.monotonic() + seconds
    while not what():
        if time.monotonic() > deadline:
            raise TimeoutError("timed out waiting")
        time.sleep(0.5)


def apart(work, *args):
    """``anyio.run(work, *args)`` in a thread of its own: the browsers hold the main thread's loop."""
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(anyio.run, work, *args).result()


def stream_types(base: str, token: str, path: str) -> list[str]:
    """The event stream as its reader sees it: the type of every frame, until the debate ends."""
    seen = []
    with httpx.Client(timeout=None, trust_env=False) as http:
        headers = {"Authorization": f"Bearer {token}"}
        with http.stream("GET", base + path, headers=headers) as frames:
            for line in frames.iter_lines():
                if line.startswith("event: "):
                    seen.append(line[7:])
                if line == "event: debate.completed":
                    break
    return seen


def missing_tools() -> list[str]:
    """What the proof cannot run without; empty when all of it is there."""
    missing = []
    if shutil.which("claude") is None:
        missing.append("the claude executable on PATH")
    try:
        import a2a.server.request_handlers  # noqa: F401
    except ImportError:
        missing.append("the a2a-sdk (pip install 'a2a-sdk[http-server]')")
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            pw.chromium.launch().close()
    except Exception:  # not installed, or its Chromium is not
        missing.append("Playwright's Chromium (python -m playwright install chromium)")
    return missing


def login_probe() -> dict:
    """The product's own answer to "can a debater log in?"; its reason holds no secret."""
    provider = ClaudeCodeProvider(model="haiku")
    try:
        ready, reason = provider.readiness()
    finally:
        provider.cleanup()
    return {"ready": ready, "reason": reason}


def blank(probe: dict) -> dict:
    """What one run fills in: every clause reads false until its fact is there."""
    stand_in = "claude_code" if probe["ready"] else "scripted"
    # fmt: off
    return {
        "probe": probe,
        "seat_providers": {"local": stand_in, "connected": stand_in, "a2a": A2A_SEAT, "judge": stand_in}, "a2a_seat": A2A_SEAT,
        "seats": {},  # the seat id of each role: local, connected, a2a, judge, human
        "speeches": {"accepted": 0, "failed": 0, "by_seat": {}, "seqs": []}, "human": {},  # the person's turn-form speeches and duties
        "browsers": [], "connected": {}, "a2a": {}, "result": {}, "recall": {},
        "runners": list(RUNNERS), "faces": {face: {} for face in STEPS},
    }
    # fmt: on


def sections(document: dict) -> dict:
    """A result document's schema and the size of each of its five sections."""
    # fmt: off
    return {
        "schema": document.get("schema"),
        "claims": sum(len(document.get(name) or []) for name in CLAIM_MAP),
        "evidence": len(document.get("evidence") or []),
        "concessions": len(document.get("conceded") or []),
        "open_questions": len(document.get("open_questions") or []),
        "blind_spots": len(document.get("blind_spots") or []),
    }
    # fmt: on


def took_part(f: dict, d: str, items: list[dict], log: str, sends: list[dict], agent: dict) -> None:
    """Fills ``f`` (the run's facts) from a debate's stored events ``items``, the second process's
    ``log``, the A2A server's ``sends`` and the remote agent's row ``agent``: ``speeches`` (which
    seat had what accepted, and the order), ``human`` (the person's speeches from the turn form,
    with the duties they answered), ``connected`` (the turns the second process took and had
    accepted) and ``a2a``. An intervention a face posted counts once a speaker was handed it."""
    # fmt: off
    seats = f["seats"]
    accepted = [event for event in items if event["type"] == "speech.accepted"]
    f["speeches"] = {"accepted": len(accepted), "failed": sum(event["type"] == "speech.failed" for event in items), "seqs": [event["seq"] for event in accepted],
                     "by_seat": {seat: sum(event["seat_id"] == seat for event in accepted) for seat in {event["seat_id"] for event in accepted}}}
    footers = [event["payload"].get("footer") or {} for event in accepted if event["seat_id"] == seats["human"]]
    f["human"] = {"speeches": len(footers), "answers": sum(len(footer.get("answers") or []) for footer in footers), "moves": sum(reply["move"] != "rebut" for footer in footers for reply in footer.get("replies") or [])}
    delivered = {event["payload"]["intervention_id"] for event in items if event["type"] == "intervention.delivered"}
    for face in STEPS:  # an intervention counts once a speaker was handed it
        if entry := f["faces"][face].get("intervention"):
            entry["ok"] = entry["ok"] and entry.get("intervention_id") in delivered
    f["connected"] |= {"turns": re.findall(r"turn ([0-9a-f-]{36}) \(round", log), "speeches": [event["payload"]["turn_id"] for event in accepted if event["seat_id"] == seats["connected"]]}
    sent = [send["message"] for send in sends if send["message"].get("contextId") == f"{d}:{seats['a2a']}"]
    f["a2a"] = {"sdk": version("a2a-sdk"), "binding": "HTTP+JSON 1.0 on loopback", "healthy": agent["status"] == "healthy", "sends": len(sent),
                "contexts": sorted({message["contextId"] for message in sent}), "message_ids": [message["messageId"] for message in sent]}
    # fmt: on


def document_holds(counts: dict) -> bool:
    """:func:`sections` of a result: the ``debate-result/1`` schema, and no section empty."""
    return counts.get("schema") == SCHEMA and all((counts.get(name) or 0) > 0 for name in SECTIONS)


def not_proven(facts: dict, logged: bool) -> list[str]:
    """What this run does not show, one line each."""
    # fmt: off
    return [
        "A second machine: the service, the connected seat's second process and the A2A server all run on this one host",
        *(["A real remote agent behind A2A: the server's speeches are scripted, no model behind them"] if facts.get("a2a_seat", A2A_SEAT) == "scripted" else []),
        *(["The local Claude Code seat: a scripted stand-in played Ada, since a debater's call cannot log in (" + KEY + ")",
           "The connected seat's second process on the real CLI: the stand-in answered in it too",
           "The judge on the real CLI: the stand-in wrote the verdict"] if not logged else []),
        "Codex: the proof seats no Codex seat, so none is offered or run",
        "Feishu: the bridge is not run",
        "Chinese and dark screens: both browsers run in English, in the light theme",
    ]
    # fmt: on


def evaluate(facts: dict) -> dict:
    """The summary of one run: each clause true or false, what was skipped and what is not proven.
    The local Claude Code seat is true only when the probe said the debater is logged in and no
    stand-in stood in: nothing else makes it true."""
    f = facts
    probe = f.get("probe") or {}
    logged = probe.get("ready") is True
    speeches, seats = f.get("speeches", {}), f.get("seats", {})

    def spoken(role: str) -> int:
        return int(speeches.get("by_seat", {}).get(seats.get(role), 0))

    def heard(role: str) -> bool:  # the seat spoke, and no seat's speech failed
        return spoken(role) > 0 and speeches.get("failed") == 0

    def form(
        human: dict,
    ) -> bool:  # the person spoke from the turn form; a scripted run owes a duty answered
        duties = human.get("answers", 0) > 0 and human.get("moves", 0) > 0
        return human.get("speeches", 0) > 0 and (
            f.get("seat_providers", {}).get("local") != "scripted" or duties
        )

    first, second = (f.get("browsers") + [None, None])[:2]

    def follows(browser: dict | None) -> bool:
        """Its own browser, one context of 1440x900, in the room before the first speech, and still
        there, in one order, with every speech, when the debate ended."""
        kept = ("contexts", "viewport", "before", "order", "ended", "seen")
        seen = speeches.get("accepted", 0)  # every speech the debate accepted, in the stored order
        return bool(browser) and seen > 0 and tuple(browser.get(k) for k in kept) == (1, SCREEN, 0, True, True, seen)  # fmt: skip

    connected, remote, recall = f.get("connected", {}), f.get("a2a", {}), f.get("recall", {})
    human, faces = f.get("human", {}), f.get("faces", {})
    done = {face: all(faces.get(face, {}).get(step, {}).get("ok") is True for step in steps) for face, steps in STEPS.items()}  # fmt: skip
    took = set(connected.get("turns", [])) == set(connected.get("speeches", []))  # as sets
    # fmt: off
    clauses = {
        "two_browsers": follows(first) and follows(second) and first["member"] != second["member"] and first["browser"] != second["browser"] and form(human),
        "local_claude_code_seat": logged and f.get("seat_providers", {}).get("local") == "claude_code" and heard("local"),
        "connected_seat_second_process": heard("connected") and took and all(connected.get(k) is True for k in ("separate", "url_env")) and connected.get("mode") == "600",
        "remote_a2a_seat": heard("a2a") and remote.get("healthy") is True and remote.get("sends", 0) >= spoken("a2a") and bool(remote.get("contexts")),
        "result_document": document_holds(f.get("result", {})),
        "second_debate_recalls": bool(recall.get("published")) and any((item or {}).get("id") == recall.get("published") for item in (recall.get("event") or {}).get("investigations") or []),
        "cli": done["cli"],
        "http_api": done["http_api"],
        "mcp": done["mcp"],
    }
    # fmt: on
    skipped = {} if logged else {LOGIN: f"{KEY}: {probe.get('reason')}"}
    bundle = Path(f["bundle"]) if f.get("bundle") else None
    kept = ("seats", "speeches", "human", "browsers", "connected", "a2a", "recall", "runners")
    return {
        "ok": all(clauses.values()) and not skipped and not f.get("error"),
        "clauses": clauses,
        "evidence": {
            name: [path for path in files if bundle and (bundle / path).is_file()]
            for name, files in FILES.items()
        },
        "skipped": skipped,
        "seat_providers": f.get("seat_providers", {}),
        "a2a_seat": f.get("a2a_seat", A2A_SEAT),
        "not_proven": not_proven(f, logged),
        "result": f.get("result", {}),
        "probe": probe,
        "run": {name: f.get(name) for name in kept},
        "error": f.get("error"),
    }


def exit_code(summary: dict) -> int:
    """0: every clause true and nothing skipped. 3: the debater is not logged in and only the
    local Claude Code seat is left out for it. 1: any other clause false, a clause skipped
    although the debater is logged in, or the run broke."""
    if summary.get("error"):  # whatever the clauses collected before the break say
        return 1
    false = [name for name, ok in summary["clauses"].items() if ok is not True]
    skipped = set(summary["skipped"])
    if (summary.get("probe") or {}).get("ready") is True:  # read as ``evaluate`` reads it
        return 0 if not false and not skipped else 1
    if skipped == {LOGIN} and set(false) <= {LOGIN}:
        return 3
    return 1


def bundle_dir() -> Path:
    """``AD_LIVE_PROOF_OUT``, else a new folder under /tmp/ad-live-proof: never in the checkout."""
    given = os.environ.get("AD_LIVE_PROOF_OUT", "").strip()
    if given:
        out = Path(given).expanduser().resolve()
    else:
        parent = Path("/tmp/ad-live-proof")
        parent.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix="run.", dir=parent))
    root = ROOT.resolve()
    if out == root or root in out.parents:
        raise SystemExit("the evidence bundle is written outside the checkout, not under it")
    out.mkdir(parents=True, exist_ok=True)
    return out


TEXT = {".json", ".jsonl", ".log", ".txt", ".md"}


class Redactor:
    """Replaces, in everything the bundle keeps, this run's secrets with ``<token>``, and the two
    checkouts, the home folder and the host's name with their placeholders."""

    def __init__(self, *secrets: str) -> None:
        self.values = list(secrets)
        for name, value in os.environ.items():
            if name.endswith(("DSN", "PASSWORD", "TOKEN", "API_KEY")) or name == "AD_SECRET_KEY":
                self.values += [value, *re.findall(r"://[^:/@]+:([^@]+)@", value)]
        self.add()

    def add(self, *secrets: str) -> None:
        """More secrets of this run (an account's session, a seat token), once they exist."""
        self.values += [value for value in secrets if value]
        places = [(str(am_root()), "<agents_memory checkout>"), (str(ROOT), "<agents_debate checkout>"), (os.environ.get("HOME", ""), "<home>"), (socket.gethostname(), "<host>")]  # fmt: skip
        hidden = [(value, "<token>") for value in self.values if len(value) >= 6]
        self.rules = sorted({*hidden, *(place for place in places if len(place[0]) >= 4)}, key=lambda rule: len(rule[0]), reverse=True)  # fmt: skip

    def text(self, text: str) -> str:
        for value, placeholder in self.rules:
            text = text.replace(value, placeholder)
        return text

    def json(self, data: object) -> str:
        return self.text(json.dumps(data, ensure_ascii=False, indent=1, default=str))

    def leaks(self, folder: Path) -> list[str]:
        """The text files of ``folder`` that still hold a secret of this run."""
        found = []
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.suffix not in TEXT:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if any(value in text for value in self.values if len(value) >= 6):
                found.append(str(path.relative_to(folder)))
        return found


def _key(text: str) -> str | None:
    """``C:opening``: the seat letter and the stage a turn's text names, as the scripted CLI reads them."""
    seat = re.search(r"You are seat ([A-H])\.", text)
    stage = next((name for phrase, name in STAGES.items() if phrase in text), None)
    return f"{seat[1]}:{stage}" if seat and stage else None


def scripted(speeches: dict[str, str], text: str) -> str:
    """A scripted debater's answer to one A2A turn: the connection check gets one sentence, a turn
    the speech of the seat and stage its text names (a footer the ledger reads); a turn the script
    has none for fails, never a default speech."""
    if text == PROBE_TEXT:
        return "The remote debater is here."
    return speeches[_key(text)]


def remote(speeches: dict[str, str]):
    """The tests' A2A 1.0 server on the official SDK (``tests/a2a/sdk_server.py``), on loopback,
    playing a debater from ``speeches``: ``with remote(SPEECHES) as r:`` serves on ``r.url`` until
    the block ends; its bearer is the fixture's throwaway ``r.token``; every message it was sent
    is in ``r.state.sends``. Imported here and late: the SDK is one of the tools the run checks."""
    from tests.a2a import sdk_server

    server = sdk_server.Server()
    server.state.reply = lambda text: scripted(speeches, text)
    server.token = sdk_server.TOKEN
    return server

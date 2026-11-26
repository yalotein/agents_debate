"""The live proof of goal conditions 4 and 5 (``docs/usage/live-proof.md``): ``live_proof.sh``
starts the stack and runs this; ``live_proof_support`` holds what its unit tests read. Where a
seat would be the Claude CLI, the CLI plays it when the product's own probe says a debater is
logged in, and the scripted stand-in of ``tests/runner/scripted.py`` does otherwise (the run then
prints ``SKIPPED: CLAUDE_CODE_OAUTH_TOKEN`` and leaves the local Claude Code seat out). Exit: 0
every clause true; 1 a clause this host could have proven is false, or the run broke; 2 a tool is
missing; 3 the run came to its end with a clause left out for the owner's missing login.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import traceback
from contextlib import suppress
from pathlib import Path
from urllib.parse import quote

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents_debate.service.registry import BY_ID  # noqa: E402
from scripts import live_proof_support as L  # noqa: E402
from tests.runner.scripted import scripted_cli  # noqa: E402
from tests.service.support import PASSWORD, join, new_team, person  # noqa: E402

GATE_WAIT = 170  # seconds the stand-in's first speech may wait for the gate (its deadline: 180)
DEBATE = [sys.executable, "-m", "agents_debate"]
TOOLS = {"debate_pause", "debate_resume", "debate_intervene", "debate_get", "debate_create", "debate_result"}  # fmt: skip


class Proof:
    """One run: its bundle and scratch folder, the redactor, the facts it collects and the faces'
    transcripts (``facts["faces"][face][step]``: a step's last line is what its clause reads)."""

    def __init__(self, out: Path, work: Path) -> None:
        self.out, self.shots, self.work, self.gate = out, out / "shots", work, work / "go"
        self.redactor, self.facts, self.started = L.Redactor(), {}, []
        self.http = httpx.Client(trust_env=False, timeout=60)  # the HTTP face's own client
        self.base = self.team = self.d = self.later = ""  # the debate and its follow-up
        self.a = self.b = None  # type: ignore[assignment]  # the two members, once their accounts exist

    @property
    def client_env(self) -> dict:
        """A client of the API's environment: A's key under the name the CLI's help names."""
        return dict(os.environ, AGENTS_MEMORY_API_KEY=self.a.token)

    def keep(self, name: str, text: str) -> None:
        """A text file of the bundle, redacted."""
        path = self.out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.redactor.text(text), encoding="utf-8")

    def shot(self, page, name: str) -> None:
        """A picture of the page, in the bundle."""
        page.screenshot(path=str(self.shots / f"{name}.png"))

    def spawn(self, words: list[str], out: str, env: dict) -> subprocess.Popen:
        """A process in its own right; its output waits in the scratch folder until it is kept
        (``.log``: stderr joins stdout)."""
        log = out.endswith(".log")  # a log keeps stderr too; a transcript is stdout only
        process = subprocess.Popen(words, env=env, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=(self.work / out).open("ab" if log else "wb"), stderr=subprocess.STDOUT if log else subprocess.DEVNULL)  # fmt: skip
        self.started.append(process)
        return process

    def call(self, cap: str, **fields: object) -> tuple[int, object]:
        """One capability over HTTP, as the CLI builds its own call: the registry's method and path."""
        method, path = BY_ID[cap].http
        path = re.sub(r"\{(\w+)\}", lambda found: quote(str(fields.pop(found[1], found[0])), safe=""), path)  # fmt: skip
        query = method in ("GET", "DELETE")
        answer = self.http.request(method, self.base + path, params=fields if query else None, json=None if query else fields, headers={"Authorization": f"Bearer {self.a.token}"})  # fmt: skip
        return answer.status_code, json.loads(answer.content) if answer.content else None

    def ok(self, cap: str, want: int = 200, **fields: object) -> dict:
        """One capability over HTTP as A; the run breaks when it does not answer ``want``."""
        status, body = self.call(cap, ws=self.team, **fields)
        if status != want:
            raise RuntimeError(f"{cap} answered {status}, not {want}: {body}")
        return body or {}

    def note(self, face: str, step: str, call: str, ok: bool, **kept: object) -> dict:
        """One line of a face's transcript: what was called, whether it held, what is kept of it."""
        self.facts["faces"][face][step] = {"call": call, "ok": bool(ok), **kept}

    def keep_events(self, debate: str, name: str) -> list[dict]:
        """A debate's stored events, in the bundle (redacted) and returned."""
        items = self.ok("events.list", debate_id=debate, after_seq=0, limit=200)["items"]
        self.keep(name, self.redactor.json(items))
        return items

    def cli(self, step: str, *words: str, ok=lambda code, body: code == 0) -> dict:
        """``agents-debate --json --workspace <team> words`` as A, in a process of its own."""
        # fmt: off
        argv = [*DEBATE, "--json", "--workspace", self.team, *words]
        done = subprocess.run(argv, capture_output=True, text=True, timeout=240, stdin=subprocess.DEVNULL, cwd=ROOT, env=self.client_env)
        body = json.loads(done.stdout) if done.stdout.strip() else {"stderr": done.stderr[-300:]}
        body = body if isinstance(body, dict) else {"answer": body}
        ids = {key: body[key] for key in ("id", "intervention_id") if key in body}
        self.note("cli", step, f"agents-debate --json --workspace <team> {' '.join(words)}", ok(done.returncode, body), exit=done.returncode, answer=str(body)[:2000], **ids)
        # fmt: on
        return body

    def mcp(self, transport: str, *calls: tuple) -> None:
        """Tool calls as A through ``transport`` (``stdio``: ``agents-debate mcp serve``; ``http``:
        the API's ``/ad/v1/mcp``): each ``(step, tool, arguments, holds)``, kept under its step."""
        sent = [(tool, arguments) for _, tool, arguments, _ in calls]
        answers = L.apart(talk, transport, self.client_env, self.base, sent)
        for (step, tool, arguments, holds), answer in zip(calls, answers):
            self.note("mcp", step, f"{transport}: {tool} {arguments}", holds(answer), **answer)

    def fill(self, page, turn) -> None:
        """The open turn form: every duty it lists is answered (a question with ``ANSWER``, an
        attacked claim kept, with ``KEPT``), then the prose, a new claim or what would change the
        seat's mind when ``turn`` has it, then Submit, and the room's own "Sent" line."""
        for box in page.locator("[data-testid^='duty-']").all():
            label = box.get_attribute("data-testid").removeprefix("duty-")
            question, reply = f"#duty-question-{label}", f"#duty-claim-{label}"
            if page.locator(question).count():
                page.locator(question).fill(L.ANSWER)
            if page.locator(reply).count():
                page.locator(f"#duty-move-{label}-clarify").check()
                page.locator(reply).fill(L.KEPT)
        page.locator("#human-speech-prose").fill(turn.prose)
        if turn.claim:
            page.get_by_role("button", name="Add claim").click()
            page.locator("#claim-text-0").fill(turn.claim)
        if turn.would_change:
            page.locator("#human-would-change").fill(turn.would_change)
        page.evaluate(self.flow.SENT_NOTICE)
        page.locator(".editor").get_by_role("button", name="Submit", exact=True).click()
        self.expect(page.locator("body")).to_have_attribute("data-ad-join-sent", "true")

    def wait_turn(self, page) -> None:
        """The person's turn is offered: the editor's button is on screen."""
        self.expect(page.locator(".editor button.btn-primary")).to_be_visible(timeout=240000)


async def asked(session, calls: list[tuple[str, dict]]) -> list[dict]:
    """``calls`` in order, each as one record: the tool, its arguments, its error, and what it
    answers of a debate's id and status, a document's schema and an intervention's id."""
    # fmt: off
    if calls[0][0] == "tools/list":
        names = [tool.name for tool in (await session.list_tools()).tools]
        return [{"tool": "tools/list", "names": names}, *await asked(session, calls[1:])]
    records = []
    for tool, arguments in calls:
        result = await session.call_tool(tool, arguments)
        body = result.structuredContent or {}
        records.append({"tool": tool, "arguments": arguments, "error": body.get("error") if result.isError else None, **{key: body[key] for key in ("id", "status", "schema", "intervention_id") if key in body}, "answer": json.dumps(body, ensure_ascii=False)[:2000]})
    return records


async def talk(transport: str, env: dict, base: str, calls: list[tuple[str, dict]]) -> list[dict]:
    """One MCP session on ``transport``, ``calls`` through it, the venv's ``mcp`` as the client."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from mcp.client.streamable_http import streamable_http_client

    # fmt: off
    if transport == "stdio":  # the stdio server: a process of its own, and a client of the API
        server = StdioServerParameters(command=DEBATE[0], args=[*DEBATE[1:], "mcp", "serve"], env=env, cwd=str(ROOT))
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


def run(p: Proof) -> None:
    """The whole proof, on the stack ``live_proof.sh`` started."""
    from playwright.sync_api import expect, sync_playwright
    from tests.web import join_support
    from tests.web.test_two_browsers_live import serve_with_runner

    os.chdir(ROOT)
    p.expect, p.flow = expect, join_support
    a, b = person(), person()
    p.a, p.b, p.team = a, b, new_team(a)
    join(a, p.team, b)
    scripted = p.facts["seat_providers"]["local"] == "scripted"
    # fmt: off
    first = p.work  # first on PATH: an empty place, or the stand-in where the Claude CLI would be
    if scripted:
        first = Path(scripted_cli(p.work, L.SPEECHES, L.VERDICT, gate=p.gate, gate_wait=GATE_WAIT))
    os.environ.update(PATH=os.pathsep.join([str(first), os.environ["PATH"]]), AD_A2A_ALLOW_LOOPBACK="1", AGENTS_DEBATE_CITATION_CHECK="0")
    with L.remote(L.SPEECHES) as remote:  # the A2A seat's server, on loopback
        serve, p.base = serve_with_runner(first, p.work / "serve.log")
        p.started.append(serve)
        try:
            debate = seats(p, remote, serve)
            p.d = debate["id"]
            with sync_playwright() as pw:
                expect.set_options(timeout=30000)
                two_browsers(p, pw, remote, debate, p.gate if scripted else None)
        finally:
            with suppress(Exception):  # no debate yet, or the service is down: what was kept stands
                p.keep_events(p.d, "debate-1.events.json")  # the stored events, as far as the run got
            for d in filter(None, (p.d, p.later)):  # what still runs is stopped through the API
                with suppress(Exception):
                    if p.call("debates.get", ws=p.team, debate_id=d)[1]["status"] in L.LIVE:
                        p.ok("debates.stop", debate_id=d, note="the proof is ending")
            for process in reversed(p.started):  # the watch, the second runner, the seat, the service
                process.terminate()
            for process in reversed(p.started):
                with suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=60)
                if process.poll() is None:  # a stream that never ended holds it: killed with its children
                    for pid in (process.pid, *children(process)):
                        os.kill(pid, signal.SIGKILL)
                with suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=60)
            p.http.close()
            for log in sorted(p.work.glob("*.log")):
                p.keep(log.name, log.read_text(errors="replace"))
            watch = p.work / "cli-watch.jsonl"
            if watch.is_file():
                p.keep("faces/cli-watch.jsonl", watch.read_text(errors="replace"))
    # fmt: on


def children(process) -> list[int]:
    """A process's children (``serve --with-runner`` has one: its runner)."""
    found = subprocess.run(["pgrep", "-P", str(process.pid)], capture_output=True, text=True)
    return [int(pid) for pid in found.stdout.split()]


def seats(p: Proof, remote, serve) -> dict:
    """Over HTTP as A: the two agents (the remote one probed, its card pinned), a seat token in a
    mode-600 file, the second process that reads it and a second runner offering ``a2a``; then the
    draft debate, with B on its human seat."""
    a, b = p.a, p.b
    # fmt: off
    p.redactor.add(a.token, b.token, PASSWORD)
    p.ok("agents.register", 201, name="cy-remote", kind="a2a", card_url=remote.url, credential=remote.token)
    p.ok("agents.check", agent_id="cy-remote")  # the probe text: the server answers one sentence
    p.ok("agents.register", 201, name="bo-box", kind="connected")
    token = p.ok("seat_tokens.create", 201, agent_id="bo-box")["token"]
    p.redactor.add(token, remote.token)
    token_file = p.work / "bo-box.token"
    token_file.write_text(token + "\n")
    token_file.chmod(0o600)
    os.environ["AGENTS_DEBATE_URL"] = p.base  # the address, by the name the help names
    words = [*DEBATE, "seat", "--agent", "bo-box", "--provider", "claude_code", "--seat-token-file", str(token_file)]
    seat = p.spawn(words, "seat.log", dict(os.environ))  # a second process takes the connected seat
    p.spawn([*DEBATE, "runner", "--kinds", "claude_code,a2a"], "runner-a2a.log", dict(os.environ))
    p.facts["connected"] = {
        "separate": seat.pid not in (serve.pid, os.getpid()), "serve_pid": serve.pid, "seat_pid": seat.pid,
        "mode": oct(stat.S_IMODE(token_file.stat().st_mode))[2:], "url_env": os.environ["AGENTS_DEBATE_URL"] == p.base,
        "command": [*words[:-1], "<token file>"],
    }
    debate = p.ok("debates.create", 201, topic=L.TOPIC, seats=L.ROSTER, config=L.CONFIG)
    p.note("http_api", "create", "POST /ad/v1/w/<team>/debates (as A)", True, id=debate["id"], status=debate["status"])
    lin = next(seat["id"] for seat in debate["seats"] if seat["kind"] == "human")
    p.ok("seats.assign", debate_id=debate["id"], seat_id=lin, user_id=b.user_id)
    roles = {"local": lambda s: s["kind"] == "claude_code" and s["stance"] != "judge", "connected": lambda s: s["kind"] == "connected", "a2a": lambda s: s["kind"] == "a2a", "judge": lambda s: s["stance"] == "judge", "human": lambda s: s["kind"] == "human"}
    p.facts["seats"] = {role: next(s["id"] for s in debate["seats"] if holds(s)) for role, holds in roles.items()}
    # fmt: on
    return debate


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
        p.fill(guest, L.TURNS[key])
    for page in (host, guest):
        expect(page.get_by_role("link", name="Read the report").first).to_be_visible(timeout=300000)
    collected(p, d, remote)
    shown = [[article.get_attribute("id") for article in page.locator("article.speech").all()] for page in (host, guest)]
    wanted = [f"seq-{seq}" for seq in p.facts["speeches"]["seqs"]]  # each accepted speech, in its stored order
    for fact, ids in zip(p.facts["browsers"], shown):
        fact |= {"seen": len(ids), "order": ids == wanted, "ended": True}
    with suppress(subprocess.TimeoutExpired):  # still running at the end: the step reads false below
        watch.wait(timeout=180)
    watched = [json.loads(line) for line in (p.work / "cli-watch.jsonl").read_text().splitlines() if line.startswith("{")]
    p.note("cli", "watch", f"agents-debate --json --workspace <team> debates watch {d}", watch.returncode == 0 and L.told(watched), exit=watch.returncode, events=len(watched))
    follower.join(timeout=60)
    p.note("http_api", "stream", f"GET /ad/v1/w/<team>/debates/{d}/events/stream (as B)", L.told([{"type": kind} for kind in kinds]), frames=len(kinds))
    p.keep("faces/http-stream.json", json.dumps(kinds))
    report = f"{p.base}/w/{p.team}/debates/{d}/report"
    for name, page in (("a", host), ("b", guest)):
        page.get_by_role("link", name="Read the report").first.click()
        expect(page).to_have_url(report)
        for part, text in L.REPORT:  # the result screen, with its sections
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
    p.shot(host, "a-turn-form")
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
    code, body = p.call("interventions.post", ws=p.team, debate_id=d, text=L.NOTES["http_api"], kind="comment")
    p.note("http_api", "intervention", f"POST {one}/interventions (as A)", code == 202, answer=str(body)[:2000], intervention_id=(body or {}).get("intervention_id"))
    p.cli("intervention", "debates", "say", d, L.NOTES["cli"], "--kind", "comment")
    p.cli("pause", "debates", "pause", d, ok=state("paused"))
    p.cli("resume", "debates", "resume", d, ok=state("running"))
    p.mcp(
        "stdio",
        ("tools_list", "tools/list", {}, lambda answer: TOOLS <= set(answer["names"])),
        ("pause", "debate_pause", ws, left("paused")),
        ("intervention", "debate_intervene", {**ws, "text": L.NOTES["mcp"], "kind": "comment"}, left(None)),
        ("get", "debate_get", ws, lambda answer: not answer["error"] and answer.get("id") == d),
    )
    p.mcp("http", ("http_face", "debate_resume", ws, left("running")))
    # fmt: on


def collected(p: Proof, d: str, remote) -> None:
    """The debate's stored events, the seat process's log and the A2A server's sends, read into the
    facts (``L.took_part``: who spoke, what the turn form answered, what each face's intervention
    reached); the events and the sends are kept in the bundle."""
    items = p.keep_events(d, "debate-1.events.json")
    # fmt: off
    log = (p.work / "seat.log").read_text(errors="replace")
    agent = p.ok("agents.get", agent_id="cy-remote")  # healthy once its card was read and its probe answered
    L.took_part(p.facts, d, items, log, remote.state.sends, agent)
    p.keep("a2a-server.json", p.redactor.json({"sent": remote.state.sends, **p.facts["a2a"]}))
    # fmt: on


def after(p: Proof, d: str) -> str:
    """After the end: the result from each face; a draft from the CLI and one from an MCP tool, each
    read back over HTTP; A publishes; the follow-up is created and started, and recalls. Returns
    the follow-up's id."""
    ws = {"workspace_id": p.team}
    result = p.ok("result.get", debate_id=d)
    p.facts["result"] = L.sections(result)
    p.keep("debate-1.result.json", p.redactor.json(result))
    # fmt: off
    p.note("http_api", "result", f"GET /ad/v1/w/<team>/debates/{d}/result (as A)", L.document_holds(p.facts["result"]))
    p.cli("result", "result", "show", d, "--format", "json", ok=lambda code, body: code == 0 and body.get("schema") == L.SCHEMA)
    p.mcp(
        "stdio",
        ("result", "debate_result", {"debate_id": d, **ws}, lambda answer: not answer["error"] and answer.get("schema") == L.SCHEMA),
        ("create", "debate_create", {"topic": L.DRAFTS["mcp"], "seats": L.DRAFT_SEATS, **ws}, lambda answer: not answer["error"] and answer.get("status") == "draft"),
    )
    seats = [part for seat in L.DRAFT_SEATS for part in ("--seat", ":".join(seat[name] for name in ("name", "stance", "kind")))]
    p.cli("create", "debates", "create", L.DRAFTS["cli"], *seats, ok=lambda code, body: code == 0 and body.get("status") == "draft")
    for face in ("cli", "mcp"):
        draft = p.facts["faces"][face]["create"]
        found = p.ok("debates.get", debate_id=draft["id"]) if draft.get("id") else {}
        p.note(face, "read_back", "GET /ad/v1/w/<team>/debates/<id> (as A)", found.get("status") == "draft" and found.get("topic") == L.DRAFTS[face], status=found.get("status"))
    publication = p.ok("memory.publish", debate_id=d)
    second = p.ok("debates.create", 201, topic=L.TOPIC, seats=L.ROSTER, config=L.CONFIG, from_debate_id=d, start=True)
    items = p.keep_events(second["id"], "debate-2.events.json")
    recalled = next((event["payload"] for event in items if event["type"] == "memory.recalled"), None)
    p.facts["recall"] = {"published": str(publication["investigation_id"]), "from_debate_id": d, "follow_up": second["id"], "event": recalled}
    # fmt: on
    return second["id"]


def main() -> int:
    missing = L.missing_tools()
    if missing:
        print("missing, so the proof cannot run: " + "; ".join(missing))
        return 2
    out = L.bundle_dir()
    (out / "shots").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ad-live-proof-"))
    p = Proof(out, work)
    p.facts = L.blank(L.login_probe())
    probe = p.facts["probe"]
    print(f"the debater is {'logged in' if probe['ready'] else 'not logged in'}: {probe['reason']}")
    try:
        run(p)
    except Exception:
        told = p.redactor.text(traceback.format_exc())
        p.keep("error.txt", told)
        p.facts["error"] = "the run broke; error.txt says where"
        print(told, file=sys.stderr)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    # fmt: off
    p.facts["bundle"] = str(out)
    for face, steps in p.facts["faces"].items():  # kept first: the summary lists the files it finds
        p.keep(f"faces/{face}.json", p.redactor.json([{"step": step, **entry} for step, entry in steps.items()]))
    p.keep("probe.json", p.redactor.json(probe))
    summary = L.evaluate(p.facts)
    leaked = p.redactor.leaks(out)  # nothing should be: every file went through the redactor
    for name in leaked:  # something did: the file is written again, redacted, and the run fails
        (out / name).write_text(p.redactor.text((out / name).read_text(errors="replace")), encoding="utf-8")
    summary["secrets_found_and_replaced"] = leaked
    p.keep("summary.json", p.redactor.json(summary))
    code = L.exit_code(summary)
    for clause, holds in summary["clauses"].items():
        print(f"{'true ' if holds else 'false'} {clause}" + (f": {summary['skipped'][clause]}" if clause in summary["skipped"] else ""))
    for line in summary["not_proven"]:
        print(f"not proven: {line}")
    if summary["error"]:
        print(summary["error"])
    print(f"ok: {summary['ok']}; bundle: {out}; exit {code}")
    # fmt: on
    return 1 if leaked or p.redactor.leaks(out) else code


if __name__ == "__main__":
    raise SystemExit(main())

"""The live proof of goal conditions 4 and 5 (``docs/usage/live-proof.md``): ``live_proof.sh``
starts the stack and runs this; ``live_proof_debate`` is the debate it plays (two browsers, the
three faces) and ``live_proof_support`` what its unit tests read. Where a seat would be the Claude
CLI, the CLI plays it when the product's own probe says a debater is logged in, and the scripted
stand-in of ``tests/runner/scripted.py`` does otherwise (the run then prints
``SKIPPED: CLAUDE_CODE_OAUTH_TOKEN`` and leaves the local Claude Code seat out). Exit: 0 every
clause true; 1 a clause this host could have proven is false, or the run broke; 2 a tool is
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
import traceback
from contextlib import suppress
from pathlib import Path
from urllib.parse import quote

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents_debate.service.registry import BY_ID  # noqa: E402
from scripts import live_proof_debate as D  # noqa: E402
from scripts import live_proof_support as L  # noqa: E402
from scripts.live_proof_debate import talk, two_browsers  # noqa: E402
from tests.runner.scripted import scripted_cli  # noqa: E402
from tests.service.support import PASSWORD, join, new_team, person  # noqa: E402

GATE_WAIT = 170  # seconds the stand-in's first speech may wait for the gate (its deadline: 180)
DEBATE = L.DEBATE


class Proof:
    """One run: its bundle and scratch folder, the redactor, the facts it collects and the faces'
    transcripts (``facts["faces"][face][step]``: a step's last line is what its clause reads)."""

    def __init__(self, out: Path, work: Path) -> None:
        self.out, self.shots, self.work, self.gate = out, out / "shots", work, work / "go"
        self.redactor, self.facts, self.started = L.Redactor(), {}, []
        self.logs: dict[int, str] = {}  # each started process's pid: the file its output goes to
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
        self.logs[process.pid] = out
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
                page.locator(question).fill(D.ANSWER)
            if page.locator(reply).count():
                page.locator(f"#duty-move-{label}-clarify").check()
                page.locator(reply).fill(D.KEPT)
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
        first = Path(scripted_cli(p.work, D.SPEECHES, D.VERDICT, gate=p.gate, gate_wait=GATE_WAIT))
    os.environ.update(PATH=os.pathsep.join([str(first), os.environ["PATH"]]), AD_A2A_ALLOW_LOOPBACK="1", AGENTS_DEBATE_CITATION_CHECK="0")
    with L.remote(D.SPEECHES) as remote:  # the A2A seat's server, on loopback
        serve, p.base = serve_with_runner(first, p.work / "serve.log")
        p.started.append(serve)
        p.logs[serve.pid] = "serve.log"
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
                if process.poll() is None:  # a stream that never ended holds it: killed with all under it
                    pids = L.tree(process.pid, L.children)  # a debater under the runner is a grandchild
                    for pid in pids:
                        with suppress(OSError):  # gone between the walk and the kill
                            os.kill(pid, signal.SIGKILL)
                    p.facts.setdefault("killed", []).append({"log": p.logs.get(process.pid), "pids": pids})
                with suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=60)
            p.http.close()
            for log in sorted(p.work.glob("*.log")):
                if not (p.out / log.name).exists():  # seat.log was kept as its clause read it
                    p.keep(log.name, log.read_text(errors="replace"))
            watch = p.work / "cli-watch.jsonl"
            if watch.is_file():
                p.keep("faces/cli-watch.jsonl", watch.read_text(errors="replace"))
    # fmt: on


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
        "serve_pid": serve.pid, "seat_pid": seat.pid,  # what was started (the clause reads what was logged)
        "mode": oct(stat.S_IMODE(token_file.stat().st_mode))[2:], "command": [*words[:-1], "<token file>"],
    }
    debate = p.ok("debates.create", 201, topic=D.TOPIC, seats=D.ROSTER, config=D.CONFIG)
    p.note("http_api", "create", "POST /ad/v1/w/<team>/debates (as A)", True, id=debate["id"], status=debate["status"])
    lin = next(seat["id"] for seat in debate["seats"] if seat["kind"] == "human")
    p.ok("seats.assign", debate_id=debate["id"], seat_id=lin, user_id=b.user_id)
    roles = {"local": lambda s: s["kind"] == "claude_code" and s["stance"] != "judge", "connected": lambda s: s["kind"] == "connected", "a2a": lambda s: s["kind"] == "a2a", "judge": lambda s: s["stance"] == "judge", "human": lambda s: s["kind"] == "human"}
    p.facts["seats"] = {role: next(s["id"] for s in debate["seats"] if holds(s)) for role, holds in roles.items()}
    # fmt: on
    return debate


def main() -> int:
    missing = L.missing_tools()
    if missing:
        print("missing, so the proof cannot run: " + "; ".join(missing))
        return 2
    out = L.bundle_dir()
    (out / "shots").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="agents-debate-live-proof-"))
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

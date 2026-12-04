"""The Wave 7 check: a scripted debate run by the real runner, its result on every face (row 7.5).

Three seats on a fake debater CLI that answers by its seat letter and stage, three rounds:
A claims A1, B claims B1, C claims C1. In the rebuttal B rebuts A1 and C1 and C rebuts B1, asks
B question Q1, and answers B's rebut; A's rebuttal has a broken footer. In the closing B answers
C's rebut but not Q1, and A never answers B. The judge's CLI fails, so no synthesis is written.
``result.get`` over HTTP, MCP and the CLI then gives one unanswered attack (A1), one open
question (Q1) and two blind spots, every computed section present, and the broken footer's
speech kept and marked. Gate tier 2 only.
"""

import json
import os
import stat
import subprocess
import sys

import httpx

from tests.integration.test_connected_seats import auth
from tests.runner.support import one, start_runner, status, wait_until
from tests.service.support import serving
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def say(prose: str, **footer) -> str:
    body = {"position": prose, "claims": [], "replies": [], **footer}
    return f"{prose}\n\n```json\n{json.dumps(body)}\n```"


def rebut(label: str, text: str) -> dict:
    return {"claim": label, "move": "rebut", "text": text}


def clarify(label: str, text: str) -> dict:
    return {"claim": label, "move": "clarify", "text": text}


CHANGE = {"would_change_my_mind": "A measured counter-example."}
SPEECHES = {
    "A:opening": say("Fast tests pay off.", claims=[{"text": "CI time halves."}]),
    "B:opening": say("Speed has a price.", claims=[{"text": "Fast suites miss bugs."}]),
    "C:opening": say("Measure first.", claims=[{"text": "Nobody measured the suite."}]),
    "B:rebuttal": say("Only for unit tests.", replies=[rebut("A1", "Only unit tests got faster."),
                                                       rebut("C1", "The CI logs measure it.")]),
    "C:rebuttal": say("Logs are not a study.", replies=[clarify("C1", "Logs are not a study."),
                                                        rebut("B1", "No bug data shown.")],
                      open_questions=[{"text": "Which bugs were missed?", "to": "B",
                                       "claim": "B1"}]),
    "A:rebuttal": 'I stand by my claim.\n\n```json\n{"position": oops}\n```',
    "C:closing": say("Measure, then decide.", **CHANGE),
    "A:closing": say("Fast tests still pay off.", **CHANGE),
    "B:closing": say("Bugs cost more.", replies=[clarify("B1", "Two escaped bugs last year.")],
                     **CHANGE),
}  # fmt: skip
STAGES = {"This is a blind opening": "opening", "Directly address arguments": "rebuttal",
          "Synthesize your case": "closing"}  # fmt: skip

FAKE = """#!{python}
import json, re, sys
if sys.argv[1:] == ["--version"]:
    print("2.0.0-fake")
    sys.exit(0)
prompt = sys.stdin.read()
if prompt.startswith("Print the exact contents of the file"):
    print(json.dumps({{"type": "system", "subtype": "init", "tools": ["WebSearch"],
                      "mcp_servers": []}}))
    print(json.dumps({{"type": "result", "result": "I cannot read files outside my folder."}}))
    sys.exit(0)
if prompt == "ok":
    print(json.dumps({{"type": "result", "result": "ok"}}))
    sys.exit(0)
if "decision-ready conclusion" in prompt:
    sys.exit(1)  # the judge's CLI fails: no synthesis
seat = re.search(r"You are seat ([A-H])\\.", prompt).group(1)
stage = next(v for k, v in {stages!r}.items() if k in prompt)
print(json.dumps({{"type": "result", "result": {speeches!r}[seat + ":" + stage]}}))
"""


def fake_cli(folder) -> str:
    bin_dir = folder / "bin"
    bin_dir.mkdir()
    script = bin_dir / "claude"
    script.write_text(FAKE.format(python=sys.executable, stages=STAGES, speeches=SPEECHES))
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return bin_dir


def test_a_scripted_debate_gives_its_result_document_on_every_face(room, tmp_path):
    _api, a, _b, team = room
    # Support, neutral, oppose: the speaking order is the letter order (A, B, C), then it rotates.
    seats = [{"name": n, "stance": s, "kind": "claude_code"}
             for n, s in (("Ada", "support"), ("Bo", "neutral"), ("Cy", "oppose"))]  # fmt: skip
    with serving() as url:
        made = httpx.post(f"{url}/ad/v1/w/{team}/debates", headers=auth(a.token), timeout=30,
                          json={"topic": "Should tests be fast?", "seats": seats, "start": True,
                                "config": {"rounds": 3, "web_search": False}})  # fmt: skip
        assert made.status_code == 201, made.text
        debate = made.json()["id"]
        one("UPDATE agents_debate.debates SET queued_at = '-infinity' WHERE id = %s RETURNING id",
            debate)  # first in the queue  # fmt: skip
        runner = start_runner(fake_cli(tmp_path), tmp_path / "runner.log")
        try:
            wait_until(lambda: status(debate)[0] == "completed", 240, "the debate to complete")
        finally:
            runner.terminate()
            runner.wait(timeout=60)

        got = httpx.get(f"{url}/ad/v1/w/{team}/debates/{debate}/result", headers=auth(a.token))
        assert got.status_code == 200, got.text
        doc = got.json()
        assert doc["schema"] == "debate-result/1" and doc["status"] == "completed"
        assert [c["label"] for c in doc["unanswered_attacks"]] == ["A1"]
        assert [(q["label"], q["from"], q["to"], q["status"]) for q in doc["open_questions"]] == [
            ("Q1", "C", "B", "unanswered")]  # fmt: skip
        assert sorted(s["source"] for s in doc["blind_spots"]) == [
            "unanswered_attack", "unanswered_question"]  # fmt: skip
        assert [c["label"] for c in doc["contested"]] == ["B1", "C1"]
        assert doc["agreed"] == doc["conceded"] == doc["unexamined"] == []
        assert doc["synthesis"]["method"] == "none" and doc["synthesis"]["reason"] == "JUDGE_FAILED"
        assert doc["method"]["footers"] == {"ok": 8, "failed": 1}  # the broken one is counted
        assert doc["method"]["stages"] == ["opening", "rebuttal", "closing", "judge"]
        assert {d["seat"] for d in doc["dissent"]} == {"B", "C"}
        assert [p["seat"] for p in doc["positions"]] == ["A", "B", "C"]
        assert [(s["letter"], s["speeches"]) for s in doc["seats"]] == [
            ("A", 3), ("B", 3), ("C", 3)]  # fmt: skip
        assert "## Claim map" in doc["markdown"] and "No synthesis was written" in doc["markdown"]
        broken = one("SELECT payload FROM agents_debate.events e JOIN agents_debate.seats s"
                     " ON s.id = e.seat_id WHERE e.debate_id = %s AND e.type = 'speech.accepted'"
                     " AND s.name = 'Ada' AND e.round = 2", debate)[0]  # fmt: skip
        assert (broken["text"], broken["ledger_parse"], broken["footer_code"]) == (
            "I stand by my claim.", "failed", "FOOTER_NOT_JSON")  # kept and marked  # fmt: skip

        mcp = {"Accept": "application/json, text/event-stream", **auth(a.token)}
        called = httpx.post(f"{url}/ad/v1/mcp", headers=mcp, timeout=30, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "debate_result",
                       "arguments": {"debate_id": debate, "workspace_id": team}}})  # fmt: skip
        result = called.json()["result"]
        assert not result.get("isError"), called.text
        assert result["structuredContent"] == doc

        env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": a.token}
        base = [sys.executable, "-m", "agents_debate", "--workspace", team]
        shown = subprocess.run([*base, "result", "show", debate], env=env, capture_output=True,
                               text=True, timeout=60)  # fmt: skip
        assert shown.returncode == 0, shown.stderr
        assert shown.stdout == doc["markdown"]  # the document as markdown, line by line
        as_json = subprocess.run([*base, "--json", "result", "show", debate], env=env,
                                 capture_output=True, text=True, timeout=60)  # fmt: skip
        assert json.loads(as_json.stdout) == doc
        assert doc["method"]["early_stop"] is False

        # W7-02: a row stored before debate-result/1 held only status, reason and synthesis; it
        # is computed again from the stored rows when read, not a 500. W7-09: a closing turn
        # before the last round is an early stop, whatever reason ended the debate.
        legacy = {k: doc[k] for k in ("status", "status_reason", "synthesis")}
        one("UPDATE agents_debate.results SET document = %s::jsonb WHERE debate_id = %s"
            " RETURNING debate_id", json.dumps(legacy), debate)  # fmt: skip
        one("UPDATE agents_debate.turns SET stage = 'closing' WHERE debate_id = %s AND round = 2"
            " RETURNING id", debate)  # fmt: skip
        again = httpx.get(f"{url}/ad/v1/w/{team}/debates/{debate}/result", headers=auth(a.token))
        assert again.status_code == 200, again.text
        got = again.json()
        assert got["schema"] == "debate-result/1" and got["method"]["early_stop"] is True
        assert got["unanswered_attacks"] == doc["unanswered_attacks"]
        assert got["synthesis"] == doc["synthesis"] and got["status"] == "completed"

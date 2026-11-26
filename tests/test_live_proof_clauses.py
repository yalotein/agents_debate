"""The live proof's clauses, read from facts like a run's (``scripts/live_proof_support.py``):
false for an empty section, a wrong schema, a missing recall, one member in both browsers or one
browser object for both; true for a good bundle. The exit is 3 only when the missing debater login
left the local Claude Code seat out, and 1 for anything else; that seat is never true without the
login. Also here: a missing tool, the redactor and where the bundle goes. The debate's own records
are ``tests/test_live_proof.py``; the proof itself is ``docs/usage/live-proof.md``.
"""

import os
import signal
import socket
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import pytest

from scripts import live_proof_support as L
from tests.service.support import am_root
from tests.test_live_proof import LOGGED_IN, NOT_LOGGED_IN, ROLES, document

#: How a section is emptied, by the name the summary counts it under.
EMPTIED = {
    "claims": lambda doc: doc.update(
        agreed=[], contested=[], unanswered_attacks=[], unexamined=[], conceded=[]
    ),
    "evidence": lambda doc: doc.update(evidence=[]),
    "concessions": lambda doc: doc.update(conceded=[]),
    "open_questions": lambda doc: doc.update(open_questions=[]),
    "blind_spots": lambda doc: doc.update(blind_spots=[]),
}


@pytest.mark.parametrize("section", EMPTIED)
def test_an_empty_section_fails_the_result_clause(section):
    doc = document()
    EMPTIED[section](doc)
    assert L.sections(doc)[section] == 0 and L.document_holds(L.sections(doc)) is False
    facts = good(NOT_LOGGED_IN) | {"result": L.sections(doc)}
    assert L.evaluate(facts)["clauses"]["result_document"] is False


def test_a_document_of_another_schema_fails_the_result_clause():
    for schema in ("debate-result/2", None, "debate-record/1"):
        doc = document() | {"schema": schema}
        assert L.document_holds(L.sections(doc)) is False, schema
        assert L.evaluate(good(LOGGED_IN) | {"result": L.sections(doc)})["clauses"][
            "result_document"] is False  # fmt: skip
    assert L.document_holds({}) is False  # no document at all


# The clauses.


def browser(member: str, obj: int) -> dict:
    """What one run keeps of a browser: the member, the browser object, and that it followed."""
    return {"member": member, "browser": obj, "contexts": 1, "viewport": L.SCREEN, "before": 0,
            "seen": 12, "order": True}  # fmt: skip


def good(probe: dict) -> dict:
    """The facts of a run in which everything held, for the ``probe`` the product gave."""
    seats = {role: f"seat-{role}" for role in ROLES}
    # fmt: off
    return L.blank(probe) | {
        "seats": seats,
        "speeches": {"accepted": 12, "failed": 0, "seqs": list(range(19, 73)),
                     "by_seat": {seats[role]: 3 for role in ("local", "connected", "a2a", "human")}},
        "human": {"speeches": 3, "answers": 1, "moves": 2},
        "browsers": [browser("member-a", 1), browser("member-b", 2)],
        "connected": {"mode": "600", "turns": ["t1", "t2", "t3"], "speeches": ["t3", "t1", "t2"],
                      "served": ["t1", "t2", "t3"]},
        "a2a": {"healthy": True, "sends": 4, "contexts": ["d:cy"]},
        "result": L.sections(document()),
        "recall": {"published": "inv-1", "event": {"status": "recalled",
                                                    "investigations": [{"id": "inv-1", "title": "T"}]}},
        "faces": {face: {step: {"ok": True} for step in steps} for face, steps in L.STEPS.items()},
    }
    # fmt: on


def filled(tmp_path: Path, probe: dict) -> dict:
    """``good`` with every file the bundle keeps, written."""
    for files in L.FILES.values():
        for name in files:
            (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / name).touch()
    return good(probe) | {"bundle": str(tmp_path)}


def test_a_good_bundle_makes_every_clause_true(tmp_path):
    summary = L.evaluate(filled(tmp_path, LOGGED_IN))
    assert len(summary["clauses"]) == 9 and set(summary["clauses"].values()) == {True}
    assert summary["ok"] and summary["skipped"] == {} and L.exit_code(summary) == 0
    assert summary["evidence"] == {name: list(files) for name, files in L.FILES.items()}
    assert set(summary["evidence"]) == set(summary["clauses"])
    assert summary["seat_providers"] == {"local": "claude_code", "connected": "claude_code",
                                         "a2a": "scripted", "judge": "claude_code"}  # fmt: skip
    assert summary["a2a_seat"] == "scripted" and summary["result"] == L.sections(document())
    assert not [line for line in summary["not_proven"] if "local Claude Code seat" in line]
    # What a clause is shown by: the first debate's screens only (A's turn form is the follow-up's:
    # A has no turn in the first debate), and the seat's own submits are in the service's log.
    assert summary["evidence"]["two_browsers"] == [
        f"shots/{side}-{name}.png"
        for name in ("live-room", "people", "result")
        for side in ("a", "b")
    ] + ["shots/b-turn-form.png"]
    assert summary["evidence"]["second_debate_recalls"][-1] == "shots/a-follow-up-turn-form.png"
    assert "serve.log" in summary["evidence"]["connected_seat_second_process"]


def test_the_summary_names_what_had_to_be_killed_at_the_end(tmp_path):
    assert L.evaluate(filled(tmp_path, LOGGED_IN))["killed"] == []  # nothing had to be
    killed = [
        {"log": "serve.log", "pids": [74398, 74413, 74420]}
    ]  # the service, its runner, a debater
    summary = L.evaluate(filled(tmp_path, LOGGED_IN) | {"killed": killed})
    assert summary["killed"] == killed and summary["ok"]  # said; no clause reads it


def test_a_kill_reaches_a_debater_under_the_services_own_runner():
    # fmt: off
    under = {1: [2], 2: [3, 4], 4: [5]}  # the service, its runner, a debater in its own session
    # fmt: on

    def kids(pid):  # the children a process has now, as ``pgrep -P`` lists them
        return under.get(pid, [])

    assert L.tree(1, kids) == [1, 2, 3, 4, 5]  # depth-first, each parent before its children
    assert L.tree(5, kids) == [5] and L.tree(9, kids) == [9]


def test_the_kill_walk_reaches_a_debater_of_a_real_tree_in_its_own_session():
    # The cleanup finds the tree by this, on every command line of it.
    mark = f"live-proof-kill-walk {os.getpid()}"
    sleep = f"import time; time.sleep(120)  # {mark}"
    start = (  # a process that starts one child of its own, then waits: the service, or its runner
        f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', %r]%s); {sleep}"
    )
    runner = start % (sleep, ", start_new_session=True")  # the debater: in a session of its own
    service = subprocess.Popen([sys.executable, "-c", start % (runner, "")], start_new_session=True)

    def under():  # the walk as the run makes it
        return L.tree(service.pid, L.children)

    try:
        L.until(lambda: len(under()) == 3, seconds=20)  # the service, the runner, the debater
        tree = under()
        assert (
            tree[0] == service.pid and L.children(service.pid) == tree[1:2]
        )  # its child: the runner
        assert L.children(tree[1]) == tree[2:]  # the runner's child: the debater, under the service
        for pid in tree:
            os.kill(pid, signal.SIGKILL)

        def alive(pid: int) -> bool:  # a process that is gone raises; one still there answers
            with suppress(OSError):
                os.kill(pid, 0)
                return True
            return False

        L.until(lambda: not any(alive(pid) for pid in tree[1:]), seconds=20)  # both are gone
        assert service.wait(timeout=10) == -signal.SIGKILL
    finally:  # whatever failed above, the walk included: nothing of this tree outlives the test
        service.kill()  # it can start nothing more
        service.wait(timeout=10)
        time.sleep(1)  # a child it forked as it died starts its own child within a moment
        subprocess.run(["pkill", "-KILL", "-f", mark])  # every command line of the tree carries it


def test_two_browsers_is_false_unless_two_members_follow_the_whole_debate():
    def both_one_member(facts):
        facts["browsers"][1]["member"] = facts["browsers"][0]["member"]

    def one_browser_object(facts):
        facts["browsers"][1]["browser"] = facts["browsers"][0]["browser"]

    breaks = [
        both_one_member,
        one_browser_object,
        lambda facts: facts["browsers"].pop(),  # one browser
        lambda facts: facts["browsers"][1].update(contexts=2),  # two contexts in one browser
        lambda facts: facts["browsers"][1].update(viewport="1280x720"),
        lambda facts: facts["browsers"][0].update(before=1),  # in after the first speech
        lambda facts: facts["browsers"][0].update(seen=11),  # a speech it never showed
        lambda facts: facts["browsers"][1].update(order=False),  # another order
        lambda facts: facts["browsers"][1].update(seen=13),  # a speech the debate never accepted
        lambda facts: facts.update(human={"speeches": 0}),  # nobody wrote from the turn form
        lambda facts: facts.update(human={"speeches": 3, "answers": 0, "moves": 2}),  # no duty
    ]
    for break_it in breaks:
        facts = good(NOT_LOGGED_IN)
        break_it(facts)
        assert L.evaluate(facts)["clauses"]["two_browsers"] is False
    # Logged in, the duties are the model's to put: a speech from the form is enough.
    facts = good(LOGGED_IN) | {"human": {"speeches": 3, "answers": 0, "moves": 0}}
    assert L.evaluate(facts)["clauses"]["two_browsers"] is True


def test_a_seat_that_never_spoke_fails_its_clause_and_so_does_a_failed_speech():
    def clauses(role: str, **changes) -> dict:
        facts = good(NOT_LOGGED_IN)
        facts["speeches"]["by_seat"][facts["seats"][role]] = changes.pop("spoken", 3)
        facts.get(role, {}).update(changes)
        return L.evaluate(facts)["clauses"]

    own = {"connected": "connected_seat_second_process", "a2a": "remote_a2a_seat"}
    for role, clause in own.items():
        assert [name for name, ok in clauses(role, spoken=0).items() if not ok] == [
            "local_claude_code_seat", clause]  # fmt: skip
    # The second process took other turns than the ones accepted; its token file was readable; or
    # the service's own log does not show the seat submitting each accepted turn.
    for changes in (
        {"turns": ["t1", "t2"]},
        {"served": ["t1", "t2"]},  # a submit the service's log does not show
        {"served": ["t2", "t3"]},
        {"served": []},
        {"mode": "640"},
    ):
        assert clauses("connected", **changes)["connected_seat_second_process"] is False
    assert clauses("connected", mode=0o600)["connected_seat_second_process"] is False  # a number
    assert clauses("connected", turns=["t2", "t3", "t1"])["connected_seat_second_process"] is True
    assert (
        clauses("connected", served=["t3", "t1", "t2", "t9"])["connected_seat_second_process"]
        is True
    )
    # The agent is not healthy, or the server was sent nothing, fewer turns than it spoke, or
    # no turn of this debate's.
    for changes in ({"healthy": False}, {"sends": 0}, {"sends": 2}, {"contexts": []}):
        assert clauses("a2a", **changes)["remote_a2a_seat"] is False
    # Any seat's speech failed: no seat is heard.
    for probe, names in (
        (NOT_LOGGED_IN, tuple(own.values())),
        (LOGGED_IN, ("local_claude_code_seat",)),
    ):
        facts = good(probe)
        facts["speeches"]["failed"] = 1
        assert not any(L.evaluate(facts)["clauses"][name] for name in names)


def test_a_missing_recall_fails_the_second_debate():
    breaks = [
        lambda recall: recall.update(event=None),  # no memory.recalled event
        lambda recall: recall.update(event={"status": "none", "investigations": []}),
        lambda recall: recall.update(event={"investigations": [{"id": "inv-9", "title": "other"}]}),
        lambda recall: recall.update(published=None),  # nothing was published
    ]
    for break_it in breaks:
        facts = good(LOGGED_IN)
        break_it(facts["recall"])
        summary = L.evaluate(facts)
        assert summary["clauses"]["second_debate_recalls"] is False and L.exit_code(summary) == 1
    assert L.evaluate(good(LOGGED_IN))["clauses"]["second_debate_recalls"] is True


def test_a_face_is_true_only_when_every_step_of_it_held():
    for face, steps in L.STEPS.items():
        for step in steps:
            facts = good(LOGGED_IN)
            faces = facts["faces"][face]
            faces[step]["ok"] = False
            assert L.evaluate(facts)["clauses"][face] is False, (face, step)
            del faces[step]  # a step never taken is not a pass
            assert L.evaluate(facts)["clauses"][face] is False, (face, step)
    facts = good(LOGGED_IN)
    facts["faces"]["cli"]["pause"]["ok"] = "true"  # not the boolean the run writes
    assert L.evaluate(facts)["clauses"]["cli"] is False
    assert L.STEPS["http_api"] == ("create", "stream", "intervention", "pause", "resume", "result")
    assert "read_back" in L.STEPS["cli"] and "http_face" in L.STEPS["mcp"]
    assert "events" in L.STEPS["mcp"]  # MCP follows the debate, as the watch and the stream do


# The local Claude Code seat and the exit.


def test_the_local_claude_code_seat_is_never_true_without_the_login():
    assert L.evaluate(good(LOGGED_IN))["clauses"]["local_claude_code_seat"] is True
    seated = [(NOT_LOGGED_IN, "scripted"), (NOT_LOGGED_IN, "claude_code"), (LOGGED_IN, "scripted")]
    odd = ({}, {"ready": "yes", "reason": ""}, None)  # no answer, or not a boolean
    for probe, provider in [*seated, *[(one, "claude_code") for one in odd]]:
        facts = good(NOT_LOGGED_IN) | {"probe": probe}
        facts["seat_providers"]["local"] = provider  # whatever the run says it seated
        assert L.evaluate(facts)["clauses"]["local_claude_code_seat"] is False, (probe, provider)
    facts = good(LOGGED_IN)  # logged in, the CLI seated, and Ada never spoke
    facts["speeches"]["by_seat"][facts["seats"]["local"]] = 0
    assert L.evaluate(facts)["clauses"]["local_claude_code_seat"] is False


def test_the_exit_is_3_only_when_the_missing_login_left_the_local_seat_out(tmp_path):
    summary = L.evaluate(filled(tmp_path, NOT_LOGGED_IN))
    assert [clause for clause, ok in summary["clauses"].items() if ok is False] == [L.LOGIN]
    assert list(summary["skipped"]) == [L.LOGIN]
    assert summary["skipped"][L.LOGIN] == f"{L.KEY}: {NOT_LOGGED_IN['reason']}"
    assert summary["ok"] is False and L.exit_code(summary) == 3
    assert summary["seat_providers"]["local"] == "scripted"
    assert [line for line in summary["not_proven"] if L.KEY in line]  # the run says what it hid
    # Not logged in, and another clause false too: this host could have proven that one.
    breaks = [
        lambda facts: facts["a2a"].update(healthy=False),
        lambda facts: facts["faces"]["cli"].pop("watch"),
        lambda facts: facts["browsers"][0].update(seen=11),
        lambda facts: facts["result"].update(blind_spots=0),
        lambda facts: facts["recall"].update(event=None),
        lambda facts: facts["connected"].update(mode="644"),
        lambda facts: facts["faces"]["mcp"]["pause"].update(ok=False),
    ]
    for break_it in breaks:
        facts = good(NOT_LOGGED_IN)
        break_it(facts)
        assert L.exit_code(L.evaluate(facts)) == 1
    # Logged in: nothing skipped and all true is 0; anything false is 1.
    assert L.exit_code(L.evaluate(filled(tmp_path, LOGGED_IN))) == 0
    facts = good(LOGGED_IN)
    del facts["faces"]["mcp"]["http_face"]
    assert L.exit_code(L.evaluate(facts)) == 1
    # Logged in, and a clause skipped all the same: 1, never 3.
    summary = L.evaluate(filled(tmp_path, LOGGED_IN))
    summary["skipped"] = {L.LOGIN: "SKIPPED: CLAUDE_CODE_OAUTH_TOKEN: ..."}
    assert L.exit_code(summary) == 1
    # The run broke after every fact was in: still 1, never a pass.
    for probe in (NOT_LOGGED_IN, LOGGED_IN):
        summary = L.evaluate(filled(tmp_path, probe) | {"error": "the run broke"})  # fmt: skip
        assert L.exit_code(summary) == 1 and summary["ok"] is False


# A missing tool, the redactor and the bundle.


def test_a_missing_tool_is_named(monkeypatch):
    monkeypatch.setattr(L.shutil, "which", lambda name: None)
    assert L.missing_tools() == ["the claude executable on PATH"]  # the rest is installed here
    monkeypatch.setattr(L.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setitem(sys.modules, "a2a", None)  # an SDK that cannot be imported
    assert L.missing_tools() == ["the a2a-sdk (pip install 'a2a-sdk[http-server]')"]


def test_the_redactor_hides_secrets_and_places(monkeypatch, tmp_path):
    monkeypatch.setenv("AD_DSN", "postgresql://ad_app:throwaway@127.0.0.1:5432/am")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    redactor = L.Redactor()
    text = redactor.text(
        f"at {tmp_path / 'home' / 'x'} in {L.ROOT} with {am_root()} on "
        f"{socket.gethostname()}: postgresql://ad_app:throwaway@127.0.0.1:5432/am"
    )
    for gone in ("throwaway", str(tmp_path), str(L.ROOT), str(am_root()), socket.gethostname()):
        assert gone not in text, gone
    assert text == ("at <home>/x in <agents_debate checkout> with <agents_memory checkout> on "
                    "<host>: <token>")  # fmt: skip
    assert redactor.text("nothing to hide") == "nothing to hide"
    redactor.add(
        "", "sk_ad_seat_abc123def456"
    )  # a seat token minted later; an empty value is nothing
    assert redactor.json({"token": "sk_ad_seat_abc123def456"}) == '{\n "token": "<token>"\n}'
    kept = tmp_path / "bundle"
    kept.mkdir()
    (kept / "seat.log").write_text("the seat process: sk_ad_seat_abc123def456\n")
    (kept / "shots").mkdir()
    (kept / "shots" / "a.png").write_bytes(b"\x89PNG" + b"sk_ad_seat_abc123def456")  # never read
    assert redactor.leaks(kept) == ["seat.log"]
    (kept / "seat.log").write_text(redactor.text("the seat process: sk_ad_seat_abc123def456"))
    assert redactor.leaks(kept) == []


def test_the_bundle_goes_outside_the_checkout(tmp_path, monkeypatch):
    monkeypatch.setenv("AD_LIVE_PROOF_OUT", str(tmp_path / "bundle"))
    assert L.bundle_dir() == tmp_path / "bundle" and (tmp_path / "bundle").is_dir()
    monkeypatch.setenv("AD_LIVE_PROOF_OUT", str(L.ROOT / "where-it-was-called"))
    with pytest.raises(SystemExit):
        L.bundle_dir()
    assert not (L.ROOT / "where-it-was-called").exists()

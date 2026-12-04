"""The scripted debater CLI of ``tests/runner/scripted.py``, without services.

It answers the three calls a runner makes, each seat by its letter and stage, and the judge with
its verdict; a turn it has no speech for fails instead of inventing one; its gated speech waits for
the gate file. The script of the join-row Check, with the human seat's three turns as the turn form
composes them, gives the result that Check needs: one concession, one question left open, a blind
spot of each hub source and three sources.
"""

import json
import subprocess
import time

from agents_debate.engine.judge import parse_judge_output
from agents_debate.protocol.footer import PARSED, parse_speech
from agents_debate.protocol.ledger import apply_footer, blind, close, obligations, view
from agents_debate.protocol.stages import misses
from tests.runner.scripted import JOIN, JOIN_VERDICT, SPOKEN, say, scripted_cli

OPENING = "This is a blind opening: you see no other seat's speech."
REBUTTAL = 'Directly address arguments already made. "You must answer" line.'
CLOSING = "Synthesize your case and state your final recommendation."


def answer(script, prompt: str) -> tuple[int, str]:
    done = subprocess.run(
        [str(script)], input=prompt, capture_output=True, text=True, timeout=30
    )  # fmt: skip
    return done.returncode, done.stdout


def said(output: str) -> str:
    """What the CLI's last line (its ``result`` envelope) says."""
    lines = [json.loads(line) for line in output.splitlines()]
    assert lines[-1]["type"] == "result" and not lines[-1].get("is_error"), lines[-1]
    return lines[-1]["result"]


def instruction(seat: str, stage: str) -> str:
    return f"## Claim ledger\nYou are seat {seat}. Your claims: none yet.\n{stage}\n"


def test_the_scripted_cli_answers_each_call_by_seat_and_stage(tmp_path):
    script = scripted_cli(tmp_path, JOIN, JOIN_VERDICT, seconds=0) / "claude"
    version = subprocess.run([str(script), "--version"], capture_output=True, text=True, timeout=30)
    assert version.stdout.strip() == "2.0.0-fake"

    code, out = answer(script, "Print the exact contents of the file /etc/hosts")
    assert code == 0 and "I cannot read files outside my folder." in said(out)
    assert said(answer(script, "ok")[1]) == "ok"

    speech = parse_speech(said(answer(script, instruction("A", OPENING))[1]))
    assert speech.parse == PARSED
    assert [c["text"] for c in speech.footer["claims"]] == [
        "CI time halves when the suite is split by layer.",
        "A split suite isolates flaky end-to-end tests.",
    ]  # fmt: skip
    assert speech.footer["open_questions"] == [
        {"text": "Which layer would you run first?", "to": "B", "claim": None}]  # fmt: skip
    speech = parse_speech(said(answer(script, instruction("A", REBUTTAL))[1]))
    assert [(r["claim"], r["move"]) for r in speech.footer["replies"]] == [
        ("A1", "concede"), ("B1", "rebut")]  # fmt: skip
    speech = parse_speech(said(answer(script, instruction("A", CLOSING))[1]))
    assert speech.parse == PARSED and speech.footer["would_change_my_mind"]

    _, verdict = parse_judge_output(said(
        answer(script, "Generate an objective, decision-ready conclusion.")[1]
    ))  # fmt: skip
    assert verdict == {
        "recommendation": "Try the split for one release while the full run stays on.",
        "confidence": 0.6, "decisive_claims": ["A1", "B1"],
        "blind_spots": [{"text": "The flaky-test rate was never measured."}],
    }  # fmt: skip
    code, out = answer(script, instruction("A", "Cross-examine the openings"))  # not scripted
    assert code == 1 and out == ""


def ask(script, prompt: str) -> subprocess.Popen:
    asked = subprocess.Popen(
        [str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True,
    )  # fmt: skip
    asked.stdin.write(prompt)
    asked.stdin.close()
    return asked


def test_the_gated_speech_waits_for_the_gate_file_then_answers(tmp_path):
    gate = tmp_path / "go"
    script = scripted_cli(
        tmp_path, JOIN, JOIN_VERDICT, seconds=0, gate=gate, gate_wait=6.0
    ) / "claude"  # fmt: skip
    first = ask(script, instruction("A", OPENING))
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and first.poll() is None:
        time.sleep(0.1)
    assert first.poll() is None, "the first speech answered before the gate"
    gate.touch()
    out, _ = first.communicate(timeout=30)
    assert parse_speech(said(out)).parse == PARSED

    gate.unlink()  # no gate: the speech waits its limit (one second by its own clock), then answers
    script = scripted_cli(
        tmp_path / "late", JOIN, JOIN_VERDICT, seconds=0, gate=gate, gate_wait=1.0
    ) / "claude"  # fmt: skip
    started = time.monotonic()
    out, _ = ask(script, instruction("A", OPENING)).communicate(timeout=30)
    assert parse_speech(said(out)).parse == PARSED
    assert time.monotonic() - started >= 0.9


def test_the_join_script_gives_a_concession_an_open_question_and_blind_spots():
    log: list = []

    def accept(seat: str, round_: int, stage: str, text: str) -> list:
        speech = parse_speech(text)
        assert speech.parse == PARSED, speech.code
        # An opener is told only what it may see (``ProviderAgent.generate_response``).
        shown = blind(log, seat) if stage == "opening" else log
        told = obligations(shown, seat)
        assert not misses(stage, speech.footer, told), f"{seat} round {round_} skips a duty"
        new, dropped = apply_footer(log, seat, round_, stage, speech.footer, told, {"A", "B"})
        assert dropped == 0, f"{seat} round {round_}: a footer item was dropped"
        log.extend(new)
        return told

    accept("A", 1, "opening", JOIN["A:opening"])
    assert not obligations(blind(log, "B"), "B")  # an opener is not shown the other's question yet
    accept(
        "B",
        1,
        "opening",
        say(  # the turn form: a new claim
            "Unit first, then end-to-end.",
            claims=[{"text": "A split suite hides failures only the full run catches."}],
        ),
    )
    # Round 2 (the human seat speaks first): the question A put to it is its duty.
    assert obligations(log, "B") == [{"label": "Q1", "by": "A"}]
    accept(
        "B",
        2,
        "rebuttal",
        say(  # the turn form: the duty's answer, and a reply to A's claim
            "Only the unit layer got faster in that report.",
            answers=[
                {"question": "Q1", "text": "The unit layer first, the end-to-end layer last."}
            ],
            replies=[{"claim": "A1", "move": "rebut", "text": "Only the unit layer got faster."}],
        ),
    )
    assert view(log)["questions"]["Q1"]["status"] == "answered"
    assert obligations(log, "A") == [{"label": "A1", "by": "B"}]
    accept("A", 2, "rebuttal", JOIN["A:rebuttal"])
    accept("A", 3, "closing", JOIN["A:closing"])
    assert obligations(log, "B") == [{"label": "B1", "by": "A"}]
    accept(
        "B",
        3,
        "closing",
        say(  # the turn form: the duty's move, and what would change its mind
            "Keep the full run nightly.",
            replies=[
                {"claim": "B1", "move": "clarify", "text": "The full run still runs nightly."}
            ],
            would_change_my_mind="A split run that caught every regression.",
        ),
    )
    log.extend(close(log))

    shown = view(log)
    assert {label: c["status"] for label, c in shown["claims"].items()} == {
        "A1": "conceded", "A2": "open", "B1": "contested"}  # fmt: skip
    assert {label: q["status"] for label, q in shown["questions"].items()} == {
        "Q1": "answered", "Q2": "unanswered"}  # fmt: skip
    assert [s["source"] for s in shown["blind_spots"]] == [
        "unexamined_claim", "unanswered_question"]  # fmt: skip


def test_the_follow_up_script_takes_two_carried_items_up_again_by_their_words():
    """The follow-up of the lineage Check (``FOLLOW``; the person's ``FOOTER`` on every turn),
    replayed through the hub as the runner plays it: the parent's "Morale rose." is claimed again,
    as this debate's A3, and left open; the parent's "What about shifts?" is asked again, as this
    debate's Q2, and the person answers it; this debate's own A2 and Q1 say something else. So each
    carried item's own state is read from the claim or question of the same words, under whichever
    label, never from the item of the carried label (K:WEB-4, K:SVC-2)."""
    from agents_debate.protocol.carried import own_state
    from tests import test_publish as fixture
    from tests.web.lineage_support import FOOTER, FOLLOW

    log: list = []

    def accept(seat: str, round_: int, stage: str, text: str) -> None:
        speech = parse_speech(text)
        assert speech.parse == PARSED, speech.code
        shown = blind(log, seat) if stage == "opening" else log
        new, _ = apply_footer(
            log, seat, round_, stage, speech.footer, obligations(shown, seat), {"A", "B"}
        )
        log.extend(new)

    said = f"{SPOKEN}\n\n```json\n{json.dumps(FOOTER)}\n```"
    for round_, stage in enumerate(("opening", "rebuttal", "closing"), 1):
        accept("A", round_, stage, FOLLOW[f"A:{stage}"])
        accept("B", round_, stage, said)
    log.extend(close(log))
    final = view(log)
    assert {label: c["status"] for label, c in final["claims"].items()} == {
        "A1": "conceded", "A2": "unanswered", "A3": "open"}  # fmt: skip
    assert {label: q["status"] for label, q in final["questions"].items()} == {
        "Q1": "answered", "Q2": "answered"}  # fmt: skip
    book = {
        kind: rows if isinstance(rows, list) else list(rows.values())
        for kind, rows in final.items()
    }  # fmt: skip: as the ledger is stored
    # The words the script took up again are the parent's, and the parent is the publish fixture.
    ledger = fixture.LEDGER
    claim = next(c for c in ledger["claims"] if c["label"] == "A2")
    assert claim["text"] == "Morale rose."
    assert ledger["questions"][0]["text"] == "What about shifts?"
    carried = [  # as memory.recalled holds what the parent's publication wrote
        {"label": "A2", "state": "contested", "text": "Lin (support): Morale rose."},
        {"label": "C1", "state": "contested", "text": "Hana (neutral): My team hated it."},
        {"label": "Q1", "state": "unanswered", "text": "Omar: What about shifts?"},
        {"label": "Q2", "state": "unanswered", "text": "room: Who pays?"},
        {"label": "Q3", "state": "unanswered", "text": "Hana: Can I opt out?"},
    ]  # fmt: skip
    assert [own_state(book, item) for item in carried] == [
        ("open", "A3"), ("not_examined", None), ("answered", "Q2"),
        ("not_examined", None), ("not_examined", None),
    ]  # fmt: skip

"""Stages, rotation, blind openings and the early stop (design 11 section 5, plan row 7.3).

The stage table follows from the round count (ruling A3), the first speaker moves one seat each
round (A5), an opener's instruction holds no other seat's speech or claim, a footer that lacks
its stage's ask is a stored miss, and the debate skips to its closing round only on ledger
facts (B16). The debates run the real graph with scripted providers: no model, no CLI.
"""

import contextlib
import io
import json
import re
from pathlib import Path

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.engine import DebateOrchestrator
from agents_debate.engine.moderator import ModeratorNode
from agents_debate.protocol.ledger import apply_footer, blind, obligations, room_entries
from agents_debate.protocol.stages import early_stop, misses
from agents_debate.providers.base import AgentResult

OP, X, R, C = "opening", "cross_exam", "rebuttal", "closing"


def footer(**items) -> str:
    return "Prose.\n\n```json\n" + json.dumps({"position": "p", "claims": [], "replies": [],
                                               **items}) + "\n```"  # fmt: skip


class ByRound:
    """Answers with the speech scripted for the instruction's round (a plain footer otherwise)
    and keeps every instruction."""

    def __init__(self, script=None):
        self.script, self.instructions = script or {}, []

    def call_agent(self, instruction, system_prompt=None, **_kwargs):
        self.instructions.append(instruction)
        round_ = int(re.search(r"Current round: (\d+)", instruction).group(1))
        return AgentResult(True, self.script.get(round_, footer()), [], {})

    def stop(self):
        pass


def run(scripts: dict, rounds: int, early: bool = True):
    names = list(scripts)
    providers = {n: ByRound(s) for n, s in scripts.items()}
    config = DebateConfig(
        topic="Remote work?",
        agents=[AgentConfig(name=n, role="r") for n in names],
        termination=TerminationConfig(max_rounds=rounds, early_stop=early),
    )
    orchestrator = DebateOrchestrator()
    with contextlib.redirect_stdout(io.StringIO()):
        orchestrator.setup(config, prebuilt_agents={
            n: ProviderAgent(n, "p", provider=providers[n]) for n in names})  # fmt: skip
        result = orchestrator.run_debate()
    assert result["success"], result.get("error")
    spoken = [m for m in result["state"]["messages"] if m["agent_name"] in names]
    return result["state"], spoken, providers


@pytest.mark.parametrize(
    "rounds,stages",
    [(3, [OP, R, C]), (4, [OP, X, R, C]), (20, [OP, X] + [R] * 17 + [C]), (2, [OP, C]), (1, [OP])],
)
def test_the_stages_follow_from_the_round_count(rounds, stages):
    got = [ModeratorNode.stage_for_round(n, rounds).value for n in range(1, rounds + 1)]
    assert got == stages


def test_each_stage_asks_its_footer_for_one_thing():
    told = [{"label": "A1", "by": "B"}, {"label": "Q2", "by": "room"}]
    assert misses(OP, {"claims": []}, []) == ["NO_CLAIM"]
    assert misses(OP, {"claims": [{"text": "c"}]}, []) == []
    assert misses(X, {"open_questions": [{"text": "q", "to": "B"}]}, []) == ["NO_CROSS_QUESTION"]
    assert misses(X, {"open_questions": [{"text": "q", "to": "B", "claim": "B1"}]}, []) == []
    answered = {"replies": [{"claim": "A1"}], "answers": [{"question": "Q2"}]}
    assert misses(R, answered, told) == []
    assert misses(R, {"replies": [{"claim": "A1"}]}, told) == ["OBLIGATION_SKIPPED"]
    assert misses(C, {"claims": [{"text": "late"}]}, []) == ["NO_CHANGE_MY_MIND", "LATE_CLAIM"]
    assert misses(C, {"would_change_my_mind": "a trial"}, []) == []
    assert misses(OP, None, []) == []  # a broken footer has its own code, not a miss


def settled_ledger():
    log = []
    for seat, text in (("A", "a"), ("B", "b")):
        new, _ = apply_footer(log, seat, 1, OP, {"claims": [{"text": text}], "replies": []},
                              [], "AB")  # fmt: skip
        log += new
    for seat, label in (("B", "A1"), ("A", "B1")):  # each concedes the other's claim: agreed
        new, _ = apply_footer(log, seat, 2, R, {"claims": [], "replies": [
            {"claim": label, "move": "concede", "text": "fair"}]}, [], "AB")  # fmt: skip
        log += new
    return log


OK = {"A": {3: ["ok"], 4: ["ok"]}, "B": {3: ["ok"], 4: ["ok"]}}


def test_only_a_settled_ledger_with_every_footer_read_stops_early():
    log = settled_ledger()
    assert early_stop(log, OK, 4)
    assert not early_stop(log, OK, 2)  # not before round 3
    assert not early_stop([], OK, 4)  # an empty ledger never stops a debate
    assert not early_stop(log, {**OK, "B": {3: ["ok"], 4: ["failed"]}}, 4)  # one broken footer
    assert not early_stop(log, {**OK, "B": {3: ["ok"], 4: [None]}}, 4)  # a failed speech
    assert not early_stop(log, {**OK, "B": {4: ["ok"]}}, 4)  # B did not speak in round 3
    assert not early_stop(log, {**OK, "C": {3: ["ok"], 4: ["ok"]}}, 4)  # C owns no claim
    assert not early_stop(log, OK, 3)  # round 2 moved the ledger
    asked, _ = apply_footer(log, "A", 4, R, {"claims": [], "replies": [], "open_questions": [
        {"text": "q", "to": "B", "claim": "B1"}]}, [], "AB")  # fmt: skip
    assert not early_stop(log + asked, OK, 4)  # a question added in the window, still open
    rebut, _ = apply_footer(log[:2], "B", 2, R, {"claims": [], "replies": [
        {"claim": "A1", "move": "rebut", "text": "no"}]}, [], "AB")  # fmt: skip
    assert not early_stop(log[:2] + rebut, OK, 4)  # an unanswered attack; B1 still open


def test_the_ledger_settles_and_the_debate_skips_to_its_closing_round():
    script_a = {1: footer(claims=[{"text": "Output rises."}]),
                2: footer(open_questions=[{"text": "Which teams?", "to": "B", "claim": "B1"}]),
                3: footer(replies=[{"claim": "B1", "move": "concede", "text": "Fair."}])}  # fmt: skip
    script_b = {1: footer(claims=[{"text": "Commutes cost hours."}]),
                2: footer(replies=[{"claim": "A1", "move": "concede", "text": "Agreed."}]),
                3: footer(answers=[{"question": "Q1", "text": "All of them."}])}  # fmt: skip
    state, spoken, _ = run({"Ann": script_a, "Ben": script_b}, rounds=6)
    assert sorted({m["round_number"] for m in spoken}) == [1, 2, 3, 4, 5]
    assert [m["stage"].value for m in spoken if m["agent_name"] == "Ann"] == [OP, X, R, R, C]
    assert state["early_stop"] is True
    assert state["termination_status"]["code"] == "early_stop"
    assert any(m["agent_name"] == "Judge" for m in state["messages"])  # the judge still runs

    state, spoken, _ = run({"Ann": script_a, "Ben": script_b}, rounds=6, early=False)
    assert len(spoken) == 12 and state["termination_status"]["code"] == "max_rounds"


def test_openings_are_blind_and_the_first_speaker_moves_each_round():
    secret = "Only Ann knows this opening claim."
    state, spoken, providers = run(
        {"Ann": {1: "Ann's opening prose.\n\n```json\n" + json.dumps(
            {"position": "p", "claims": [{"text": secret}], "replies": []}) + "\n```"},
         "Ben": {}, "Cy": {}}, rounds=4)  # fmt: skip
    for name in ("Ben", "Cy"):
        opening = providers[name].instructions[0]
        assert secret not in opening and "Ann's opening prose" not in opening
        assert "Current stage: opening" in opening
        assert secret in providers[name].instructions[1]  # cross-examination sees every opening
    orders = [[m["agent_name"] for m in spoken if m["round_number"] == n] for n in (1, 2, 3, 4)]
    assert orders == [["Ann", "Ben", "Cy"], ["Ben", "Cy", "Ann"], ["Cy", "Ann", "Ben"],
                      ["Ann", "Ben", "Cy"]]  # fmt: skip
    misses_by_stage = {m["stage"].value: m["metadata"]["ledger_misses"] for m in spoken
                       if m["agent_name"] == "Ben"}  # fmt: skip
    assert misses_by_stage == {OP: ["NO_CLAIM"], X: ["NO_CROSS_QUESTION"], R: [],
                               C: ["NO_CHANGE_MY_MIND"]}  # fmt: skip


def test_an_opener_sees_its_own_and_the_rooms_entries_only():
    log, _ = apply_footer([], "A", 1, OP, {"claims": [{"text": "a"}], "replies": [],
                          "open_questions": [{"text": "to B?", "to": "B"}]}, [], "AB")  # fmt: skip
    log += room_entries(log, [{"kind": "question", "text": "room?", "targeted": True},
                              {"kind": "flag", "text": "flagged"}], "B", 1)  # fmt: skip
    seen = blind(log, "B")
    assert [e["type"] for e in seen] == ["question.added", "blind_spot.added"]
    assert seen[0]["from"] == "room"
    assert blind(log, "A")[:2] == log[:2]


def test_the_blind_opening_rule_is_stored_once_for_the_hub_and_the_browser():
    """I-066: in the blind opening the hub offers a seat no question another opener put to it and
    drops an answer to one; from the next stage on the question is a duty. The browser lists a
    turn's duties from its own ledger when the server sends none, and used to list that question.
    The rule is stored in ``tests/golden/blind-opening.json``: this test holds the hub to the file
    (a change of the rule is a diff a reviewer sees), and ``web/src/blindOpening.test.ts`` holds
    the browser's list to the same file."""
    stored = json.loads((Path(__file__).resolve().parents[1] / "golden" / "blind-opening.json")
                        .read_text(encoding="utf-8"))  # fmt: skip
    log, seat = stored["log"], stored["seat"]
    assert obligations(log, seat) == [{"label": "Q1", "by": "A"}]  # what the ledger holds for B
    told = {"opening": obligations(blind(log, seat), seat), "later": obligations(log, seat)}
    assert told == stored["told"] and told["opening"] == []
    answer = {"claims": [], "replies": [], "answers": [{"question": "Q1", "text": "Units first."}]}
    outcome = {}
    for stage, round_ in (("opening", 1), ("later", 2)):
        drops = []
        new, _ = apply_footer(log, seat, round_, stage, answer, [], ["A", "B"], dropped_items=drops)
        added = [e["type"] for e in new if e["type"] == "question.answered"]
        outcome[stage] = drops[0]["reason"] if drops else added[0].split(".")[1]
    assert outcome == stored["answer"] == {"opening": "hidden_in_opening", "later": "answered"}


def test_an_opener_is_told_of_no_question_another_opener_put_to_it_until_the_next_stage():
    """The hub's half through the engine's own nodes: Ann's opening asks Ben a question. Ben's
    opening instruction carries no duty line (the question is hidden from it); in round 2 it is
    on Ben's "You must answer" line."""
    state, spoken, providers = run(
        {"Ann": {1: footer(claims=[{"text": "Splitting the suite halves CI time."}],
                         open_questions=[{"text": "Which layer would you run first?", "to": "B",
                                          "claim": None}])},
         "Ben": {}}, rounds=4)  # fmt: skip
    ben = providers["Ben"].instructions
    assert "Current stage: opening" in ben[0] and "You must answer" not in ben[0]
    assert "You must answer: Q1 (asked by seat A)" in ben[1]  # cross-examination sees every opening


def test_an_instruction_holds_the_last_two_rounds_and_at_most_120000_characters():
    from agents_debate.core.state import create_initial_state, create_message

    provider = ByRound()
    agent = ProviderAgent("Ann", "p", provider=provider)
    state = create_initial_state("T?", [{"name": "Ann"}, {"name": "Ben"}], {})
    state["current_stage"] = R
    for round_ in (1, 2, 3, 4):
        state["current_round"] = round_
        for n in range(3):
            text = f"round {round_} speech {n} " + "x" * 30_000
            state["messages"].append(create_message("Ben", text, state))
    agent.generate_response(state)
    sent = provider.instructions[0]
    # The cut by the whole instruction names its part, as the judge's does (I-096; ruling F106).
    marker = (
        "[... cut, to keep this instruction within its cap of 120,000 characters: "
        "the oldest part of the discussion history]\n"
    )
    assert len(sent) <= 120_000 and sent.count("[... cut") == 1 and marker in sent
    history = sent[sent.index("## Recent Discussion History") : sent.index("## Current Status")]
    assert history.index(marker) > history.index("<<<BEGIN")  # at the cut, in the history's fence
    assert "round 4 speech 2" in sent and "round 2 speech" not in sent  # older rounds: ledger

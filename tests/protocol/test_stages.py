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
from agents_debate.engine.accept import room_context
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
    # The cut by the whole instruction names its part and counts its whole entries, as the
    # judge's does (I-096, ruling F106; I-104).
    marker = (
        "[... cut, to keep this instruction within its cap of 120,000 characters: "
        "the oldest 3 entries of the discussion history]\n"
    )
    assert len(sent) <= 120_000 and sent.count("[... cut") == 1 and marker in sent
    history = sent[sent.index("## Recent Discussion History") : sent.index("## Current Status")]
    assert history.index(marker) > history.index("<<<BEGIN")  # at the cut, in the history's fence
    assert "round 4 speech 2" in sent and "round 2 speech" not in sent  # older rounds: ledger


def test_an_empty_view_says_no_discussion_record_yet_for_the_first_opener_and_a_later_one():
    """An opener's view with no room message (``stage_view`` drops every seat's speech in the
    blind opening): the first opener's, and a later one's after another seat opened. An empty
    view says what the tree always said, ``(No discussion record yet)``, as the judge's
    transcript does; handed an empty string, the instruction's template fell to its own line,
    "you are speaking first", untrue for every opener after the first."""
    from agents_debate.core.state import create_initial_state, create_message

    def opening_sent(name: str) -> str:
        provider = ByRound()
        state = create_initial_state("T?", [{"name": "Ann"}, {"name": "Ben"}], {})
        state["current_stage"], state["current_round"] = OP, 1
        if name == "Ben":
            state["messages"].append(create_message("Ann", "Ann's opening speech.", state))
        ProviderAgent(name, "p", provider=provider).generate_response(state)
        return provider.instructions[0]

    for name in ("Ann", "Ben"):
        opening = opening_sent(name)
        assert "Current stage: opening" in opening and "Ann's opening speech" not in opening
        assert history_sent(opening) == "(No discussion record yet)"
        assert "speaking first" not in opening


def history_sent(sent: str) -> str:
    """The discussion history as the instruction's fence holds it, the cut's marker included."""
    block = sent[sent.index("## Recent Discussion History") : sent.index("## Current Status")]
    begin = block.index("<<<BEGIN")
    return block[block.index("\n", begin) + 1 : block.rindex("\n<<<END")]


def test_a_cut_that_falls_inside_an_entry_leaves_whole_entries_only():
    """I-104 (NEW-737): the oldest ``over`` characters used to go, so the first line after the
    marker could be the end of a speech with no speaker's name on it. Whole entries give way
    now, as the judge's transcript does: the entry the cut falls inside is left out whole, the
    marker sits where the cut was, inside the history's fence, and counts the entries that went;
    the newest entries stay whole, the fewest go, and the cap is held."""
    from agents_debate.core.state import create_initial_state, create_message

    provider = ByRound()
    agent = ProviderAgent("Ann", "p", provider=provider)
    state = create_initial_state("T?", [{"name": "Ann"}, {"name": "Ben"}], {})
    state["current_stage"], state["current_round"] = R, 2
    for n in range(4):
        text = f"<{n}> speech {n} " + "x" * 40_000 + f" end {n} </{n}>"
        state["messages"].append(create_message("Ben", text, state))
    agent.generate_response(state)
    sent = provider.instructions[0]
    history = history_sent(sent)

    assert len(sent) <= 120_000  # the cap still held
    for n in range(4):  # whole or gone: none stays in part
        assert (f"<{n}> speech {n} " in history, f" end {n} </{n}>" in history) == (
            n >= 2, n >= 2)  # fmt: skip
    marker = (
        "[... cut, to keep this instruction within its cap of 120,000 characters: "
        "the oldest 2 entries of the discussion history]\n"
    )
    assert history.startswith(marker)  # the marker where the cut was: first inside the fence
    assert len(sent) + len(state["messages"][1]["content"]) > 120_000  # the fewest went


def test_where_no_whole_entry_fits_the_room_the_newest_one_s_end_stays_under_the_cap():
    """The one case whole entries cannot decide (I-104): a newest speech longer than the room the
    cap leaves. It is not left out, which would leave the seat with no history at all, and the cap
    is held: the end of the newest entry stays, cut by character as every cut was before, after
    the marker that says a part of the history went."""
    from agents_debate.core.state import create_initial_state, create_message

    provider = ByRound()
    agent = ProviderAgent("Ann", "p", provider=provider)
    state = create_initial_state("T?", [{"name": "Ann"}, {"name": "Ben"}], {})
    state["current_stage"], state["current_round"] = R, 2
    state["messages"].append(create_message("Ben", "a short older speech", state))
    state["messages"].append(
        create_message("Ben", "<1> head " + "y" * 116_000 + " tail </1>", state))  # fmt: skip
    agent.generate_response(state)
    sent = provider.instructions[0]
    history = history_sent(sent)

    marker = (
        "[... cut, to keep this instruction within its cap of 120,000 characters: "
        "the oldest part of the discussion history]\n"
    )
    assert history.startswith(marker) and "a short older speech" not in history
    kept = history[len(marker) :]
    assert kept.endswith(" tail </1>") and "<1> head " not in kept  # the newest entry's end
    assert len(sent) == 120_000  # the most that fits: the cap held to its last character


WHOLE = (
    "[... cut, to keep this instruction within its cap of 120,000 characters: "
    "the whole of the discussion history]\n"
)
PART = WHOLE.replace("the whole of", "the oldest part of")


def waiting(count, size=2_000):
    """What the runner hands one seat: every intervention waiting for it, each at its most."""
    return room_context(
        [{"id": f"i{n}", "sender": "ana", "kind": "comment", "text": "x" * size} for n in range(count)]
    )  # fmt: skip


def test_where_no_character_of_the_newest_entry_stays_the_marker_says_the_whole_history_went():
    """WS-4 (the whole-system review of wave O): where the room the cap left was smaller than the
    marker itself (ruling F109's corner: 50 waiting interventions of 2,000 characters and a brief at
    its most), the newest entry's end was empty and the marker still said the oldest ``part`` went:
    the seat was told a part was cut and found an empty fence. It names the whole history now, and
    a room a few characters wider still keeps what fits of the newest entry's end."""
    from agents_debate.agents.provider_agent import history_under_cap
    from agents_debate.core.state import create_initial_state, create_message

    provider = ByRound()
    agent = ProviderAgent("Ann", "p", provider=provider)
    state = create_initial_state("T?", [{"name": "Ann"}, {"name": "Ben"}], {})
    state["current_stage"], state["current_round"] = R, 2
    state["description"] = "d" * 20_000  # the most a brief may be
    state["messages"].append(create_message("Ben", "a short older speech", state))
    state["messages"].append(
        create_message("Ben", "<1> head " + "y" * 116_000 + " tail </1>", state))  # fmt: skip
    agent.generate_response(state, extra_context=waiting(50))
    assert history_sent(provider.instructions[0]) == WHOLE  # the marker alone: nothing after it

    entries = ["a" * 100, "b" * 65_625]
    assert history_under_cap(entries, 65_625) == WHOLE  # a room no wider than the marker itself
    assert history_under_cap(["b" * 65_625], 65_625) == WHOLE  # one entry, gone whole
    # A few characters more: what fits of the newest entry's end stays, after the part's marker.
    whole = sum(map(len, entries)) + len(entries) - 1  # the history's own length
    room = len(PART) + 12
    assert history_under_cap(entries, whole - room) == PART + "b" * 12


def test_an_opener_with_no_history_cuts_nothing_however_much_the_room_has_to_say():
    """WS-4: an opener whose view holds no entry, with a brief, recalled lines and waiting
    interventions that put its instruction over the cap: nothing is cut, there being no history to
    give (ruling F109), and the fence keeps the line it always had, where it read the marker that
    said a part of a history went."""
    from agents_debate.core.state import create_initial_state

    provider = ByRound()
    state = create_initial_state("T?", [{"name": "Ann"}, {"name": "Ben"}], {})
    state["current_stage"], state["current_round"] = OP, 1
    state["description"] = "d" * 20_000
    ProviderAgent("Ann", "p", provider=provider).generate_response(
        state, memory_context="AGREED | an earlier debate | 2026-11-01 | " + "r" * 12_000,
        extra_context=waiting(50))  # fmt: skip
    sent = provider.instructions[0]
    assert len(sent) > 120_000  # over its cap, as F109 dates: no cut makes room
    assert "[... cut" not in sent
    at = sent.index("## Recent Discussion History")  # the history's fence ends before the recall's
    assert sent[at : sent.index("<<<END", at)].endswith("(No discussion record yet)\n")

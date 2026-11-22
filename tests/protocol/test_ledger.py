"""The claim ledger and answer obligations (design 11 section 4, plan row 7.2).

The scripted case of 4.4 runs through the engine's own agent node and judge node with a
provider that answers each turn with a fixed speech (no model, no CLI): A claims A1; B rebuts
A1; C asks Q1 of B and claims C1; A speaks again and ignores the attack; B never answers. The
rest pins each guard of 4.2 on the pure functions.
"""

import json
import re

from agents_debate.agents.provider_agent import ProviderAgent, ledger_section
from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.engine.judge import JudgeNode
from agents_debate.engine.speaker import create_agent_node
from agents_debate.protocol.ledger import apply_footer, close, obligations, room_entries, view
from agents_debate.providers.base import AgentResult

ACTIVE = ["A", "B", "C"]


def speech(**footer) -> str:
    footer = {"position": "p", "claims": [], "replies": [], **footer}
    return "Prose.\n\n```json\n" + json.dumps(footer) + "\n```"


class Scripted:
    """Answers each call with the next speech and keeps the instructions it was given."""

    def __init__(self, *speeches):
        self.speeches, self.instructions = list(speeches), []

    def call_agent(self, instruction, system_prompt=None, **_kwargs):
        self.instructions.append(instruction)
        return AgentResult(True, self.speeches.pop(0), [], {})

    def stop(self):
        pass


def step(state, node):
    return {**state, **node(state).update}


def test_the_scripted_debate_ends_with_three_blind_spots_one_of_each_ledger_source():
    a = Scripted(speech(claims=[{"text": "Remote work raises output."}]), speech())
    b = Scripted(speech(replies=[{"claim": "A1", "move": "rebut", "text": "Studies differ."}]),
                 speech())  # fmt: skip
    c = Scripted(speech(claims=[{"text": "Commutes cost hours."}],
                        open_questions=[{"text": "Which studies?", "to": "B", "claim": "A1"}]))  # fmt: skip
    seats = [("Ann", a), ("Ben", b), ("Cy", c)]
    state = create_initial_state("Remote work?", [{"name": n} for n, _ in seats], {})
    state["current_stage"], state["current_round"] = DebateStage.OPENING, 1
    nodes = {n: create_agent_node(ProviderAgent(n, "p", provider=p)) for n, p in seats}
    for name in ("Ann", "Ben", "Cy"):
        state = step(state, nodes[name])
    state["current_stage"], state["current_round"] = DebateStage.CLOSING, 2
    state = step(state, nodes["Ann"])
    state = step(state, nodes["Ben"])
    state = step(state, JudgeNode(None))

    lines = a.instructions[1].splitlines()
    assert "You must answer: A1 (attacked by seat B)" in lines
    assert not any(line.startswith("You must answer") for line in a.instructions[0].splitlines())
    assert "You must answer: Q1 (asked by seat C)" in b.instructions[1].splitlines()
    v = view(state["ledger"])
    assert {k: c["status"] for k, c in v["claims"].items()} == {"A1": "unanswered", "C1": "open"}
    assert v["questions"]["Q1"]["status"] == "unanswered"
    assert sorted((s["source"], s["basis"][0]) for s in v["blind_spots"]) == [
        ("unanswered_attack", "A1"), ("unanswered_question", "Q1"), ("unexamined_claim", "C1"),
    ]  # fmt: skip
    told = [m["metadata"]["obligations"] for m in state["messages"] if m["agent_name"] == "Ann"]
    assert told == [[], [{"label": "A1", "by": "B"}]]


def claim(log, seat="A", text="x", round_=1, stage="opening"):
    new, _ = apply_footer(log, seat, round_, stage, {"claims": [{"text": text}], "replies": []},
                          [], ACTIVE)  # fmt: skip
    return log + new


def reply(log, seat, label, move, round_=2, active=ACTIVE):
    footer = {"claims": [], "replies": [{"claim": label, "move": move, "text": "r"}]}
    told = obligations(log, seat)
    new, dropped = apply_footer(log, seat, round_, "rebuttal", footer, told, active)
    return log + new, dropped


def test_a_reply_moves_a_claim_through_its_states():
    log = claim([])
    log, _ = reply(log, "B", "A1", "rebut")
    assert view(log)["claims"]["A1"]["status"] == "contested"
    assert obligations(log, "A") == [{"label": "A1", "by": "B"}]
    answered, _ = reply(log, "A", "A1", "clarify", 3)
    assert obligations(answered, "A") == []
    assert view(answered + close(answered))["claims"]["A1"]["status"] == "contested"
    conceded, _ = reply(log, "A", "A1", "concede", 3)
    assert view(conceded)["claims"]["A1"]["status"] == "conceded"
    log, _ = reply(log, "B", "A1", "concede", 3)
    assert view(log)["claims"]["A1"]["status"] == "contested"  # C has not conceded yet
    assert obligations(log, "A") == []  # B's rebut is withdrawn
    log, _ = reply(log, "C", "A1", "concede", 3)
    assert view(log)["claims"]["A1"]["status"] == "agreed"


def test_items_a_footer_cannot_apply_are_dropped_and_counted():
    log = claim([])
    assert reply(log, "A", "A1", "rebut")[1] == 1  # the owner rebuts its own open claim
    assert reply(log, "B", "Z9", "rebut")[1] == 1  # a label the hub never gave
    final, _ = reply(log, "A", "A1", "concede")
    assert reply(final, "B", "A1", "rebut")[1] == 1  # a claim in a final state
    new, dropped = apply_footer(log, "A", 3, "closing", {"claims": [{"text": "late"}],
                                "replies": []}, [], ACTIVE)  # fmt: skip
    assert (new, dropped) == ([], 1)  # LATE_CLAIM
    asked = log + apply_footer(log, "C", 2, "rebuttal", {"claims": [], "replies": [],
                               "open_questions": [{"text": "q", "to": "B"}]}, [], ACTIVE)[0]  # fmt: skip
    to_self = {"claims": [], "replies": [], "open_questions": [{"text": "q", "to": "C"}]}
    assert apply_footer(log, "C", 2, "rebuttal", to_self, [], ACTIVE)[1] == 1
    footer = {"claims": [], "replies": [], "answers": [{"question": "Q1", "text": "a"}]}
    assert apply_footer(asked, "A", 3, "rebuttal", footer, [], ACTIVE)[1] == 1  # put to B
    new, dropped = apply_footer(asked, "B", 3, "rebuttal", footer, [], ACTIVE)
    assert dropped == 0 and new[0]["type"] == "question.answered"


def test_a_broken_footer_keeps_the_duty_and_an_attack_after_the_last_turn_stays_contested():
    log, _ = reply(claim([]), "B", "A1", "rebut")
    told = obligations(log, "A")
    new, dropped = apply_footer(log, "A", 3, "rebuttal", None, told, ACTIVE)
    assert (new[0]["type"], dropped) == ("told", 0)
    assert view(log + new + close(log + new))["claims"]["A1"]["status"] == "unanswered"
    assert view(log + close(log))["claims"]["A1"]["status"] == "contested"  # never told


def test_the_room_asks_and_flags_and_its_question_is_a_duty():
    notes = [{"id": "i1", "kind": "question", "text": "Cost?", "targeted": True},
             {"id": "i2", "kind": "flag", "text": "Nobody priced it."},
             {"id": "i3", "kind": "comment", "text": "Nice."}]  # fmt: skip
    log = room_entries([], notes, "B", 2)
    assert [e["type"] for e in log] == ["question.added", "blind_spot.added"]
    assert obligations(log, "B") == [{"label": "Q1", "by": "room"}]
    assert log[1]["source"] == "room_flag"


def test_obligations_are_oldest_first_and_at_most_eight():
    log = []
    for _ in range(10):
        log = claim(log)
    for n in range(10, 0, -1):
        log, _ = reply(log, "B", f"A{n}", "rebut")
    assert [i["label"] for i in obligations(log, "A")] == [f"A{n}" for n in range(10, 2, -1)]


ITEM = r"([A-H][1-9][0-9]?|Q[1-9][0-9]{0,2}) \((attacked|asked) by (seat [A-H]|the room)\)"


def test_every_ledger_text_is_fenced_and_the_duty_line_holds_labels_only():
    mark = "ZZ-UNFENCED"
    log = claim([], text=f"{mark} claim")
    log, _ = reply(log, "B", "A1", "rebut")
    log += room_entries(log, [{"id": "i", "kind": "question", "text": f"{mark} q",
                               "targeted": True}], "A", 2)  # fmt: skip
    block = ledger_section("A", log, obligations(log, "A"))
    begin = re.search(r"<<<BEGIN (EXTERNAL_INPUT_[0-9a-f]{32})>>>", block)
    assert begin and block.index(f"<<<END {begin.group(1)}>>>") > block.rindex(mark)
    assert block.index(mark) > begin.start()
    duty = next(line for line in block.splitlines() if line.startswith("You must answer"))
    assert re.fullmatch(rf"You must answer: {ITEM}(, {ITEM})*", duty)
    assert duty == "You must answer: A1 (attacked by seat B), Q1 (asked by the room)"

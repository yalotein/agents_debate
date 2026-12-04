"""The claim ledger and answer obligations (design 11 section 4, plan row 7.2).

The scripted case of 4.4 runs through the engine's own agent node and judge node with a
provider that answers each turn with a fixed speech (no model, no CLI): in the blind opening A
claims A1 and C claims C1; in the rebuttal B rebuts A1 and C asks Q1 of B; in the closing A
ignores the attack and B never answers. The rest pins each guard of 4.2 on the pure functions.
"""

import json
import re
from pathlib import Path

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
    b = Scripted(speech(), speech(replies=[{"claim": "A1", "move": "rebut", "text": "Studies differ."}]),
                 speech())  # fmt: skip
    c = Scripted(speech(claims=[{"text": "Commutes cost hours."}]),
                 speech(open_questions=[{"text": "Which studies?", "to": "B", "claim": "A1"}]))  # fmt: skip
    seats = [("Ann", a), ("Ben", b), ("Cy", c)]
    state = create_initial_state("Remote work?", [{"name": n} for n, _ in seats], {})
    nodes = {n: create_agent_node(ProviderAgent(n, "p", provider=p)) for n, p in seats}
    for stage, round_, names in ((DebateStage.OPENING, 1, ("Ann", "Ben", "Cy")),
                                 (DebateStage.REBUTTAL, 2, ("Ben", "Cy")),
                                 (DebateStage.CLOSING, 3, ("Ann", "Ben"))):  # fmt: skip
        state["current_stage"], state["current_round"] = stage, round_
        for name in names:
            state = step(state, nodes[name])
    state = step(state, JudgeNode(None))

    lines = a.instructions[1].splitlines()
    assert "You must answer: A1 (attacked by seat B)" in lines
    assert not any(line.startswith("You must answer") for line in a.instructions[0].splitlines())
    assert "You must answer: Q1 (asked by seat C)" in b.instructions[2].splitlines()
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
    # F52: no rebut stands, so A1 is open again; C has not conceded, so it is not agreed.
    assert view(log)["claims"]["A1"]["status"] == "open"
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


def test_a_seats_duties_stay_inside_the_fence_when_the_ledger_is_cut():
    """W7-01: the newest items and every question used to sit past the 12,000-character cut."""
    log = []
    for seat in "ABC":
        for n in range(8):
            log = claim(log, seat=seat, text=f"{seat}{n + 1} " + "x" * 585)
    footer = {"claims": [], "replies": [],
              "open_questions": [{"text": "QUESTION TEXT", "to": "A", "claim": "A1"}]}  # fmt: skip
    log += apply_footer(log, "B", 2, "cross_exam", footer, [], ACTIVE)[0]
    told = obligations(log, "A")
    assert told == [{"label": "Q1", "by": "B"}]
    block = ledger_section("A", log, told)
    # The 12,000-character cut names its part (I-096; ruling F106): the marker is the ledger's
    # last line inside the fence.
    marker = "[... cut, at 12,000 characters: the end of the claim ledger]"
    assert block.count("[... cut") == 1 and marker in block
    fence = block[block.index("<<<BEGIN") :]
    assert "QUESTION TEXT" in fence and "A1 [open] seat A" in fence
    assert fence.splitlines()[-2] == marker


def test_an_opener_cannot_reply_to_or_ask_about_a_claim_it_was_not_shown():
    """W7-06: labels are predictable; a guessed B1 in the blind opening is dropped."""
    log = claim([], seat="B")
    footer = {"claims": [], "replies": [{"claim": "B1", "move": "rebut", "text": "r"}],
              "open_questions": [{"text": "q", "to": "B", "claim": "B1"}]}  # fmt: skip
    new, dropped = apply_footer(log, "A", 1, "opening", footer, [], ACTIVE)
    assert (new, dropped) == ([], 2)
    assert view(log)["claims"]["B1"]["status"] == "open"
    assert apply_footer(log, "A", 2, "rebuttal", footer, [], ACTIVE)[1] == 0  # shown later


def test_a_seat_cannot_answer_its_own_question():
    """W7-10."""
    asked = apply_footer([], "B", 2, "rebuttal", {"claims": [], "replies": [],
                         "open_questions": [{"text": "q", "to": None}]}, [], ACTIVE)[0]  # fmt: skip
    footer = {"claims": [], "replies": [], "answers": [{"question": "Q1", "text": "a"}]}
    assert apply_footer(asked, "B", 3, "rebuttal", footer, [], ACTIVE) == ([], 1)
    assert apply_footer(asked, "C", 3, "rebuttal", footer, [], ACTIVE)[1] == 0


def test_an_untargeted_room_question_is_a_duty_of_the_seat_it_is_delivered_to():
    """W7-05: it used to be put to nobody, so no seat was ever told to answer it."""
    log = room_entries([], [{"id": "i", "kind": "question", "text": "Why?"}], "B", 2)
    assert obligations(log, "B") == [{"label": "Q1", "by": "room"}]


def test_a_person_is_told_its_duties_without_a_footer():
    """W7-11: a human seat writes no footer, so it is not told to answer in one."""
    log, _ = reply(claim([]), "B", "A1", "rebut")
    block = ledger_section("A", log, obligations(log, "A"), human=True)
    assert "You must answer: A1 (attacked by seat B)" in block
    assert "footer" not in block.lower()


def test_a_claim_whose_every_rebut_is_withdrawn_goes_back_to_open():
    """F52: open again while a rebut stands from nobody; contested while one still stands."""
    log, _ = reply(claim([]), "B", "A1", "rebut")
    log, _ = reply(log, "C", "A1", "rebut")
    log, _ = reply(log, "B", "A1", "concede", 3)
    assert view(log)["claims"]["A1"]["status"] == "contested"  # C's rebut stands
    log, _ = reply(log, "C", "A1", "clarify", 3)
    assert view(log)["claims"]["A1"]["status"] == "contested"
    two = [*ACTIVE, "D"]  # D never conceded, so C's concession cannot make it agreed
    log, _ = reply(log, "C", "A1", "concede", 4, active=two)
    assert view(log)["claims"]["A1"]["status"] == "open"


def test_only_a_claim_no_other_seat_replied_to_is_an_unexamined_blind_spot():
    """F52: a claim reopened by withdrawn rebuts was examined; one nobody touched was not."""
    log, _ = reply(claim(claim([]), seat="B"), "C", "A1", "rebut")
    log, _ = reply(log, "C", "A1", "concede", 3, active=[*ACTIVE, "D"])
    claims = view(log)["claims"]
    examined = [(c["status"], c["examined"]) for c in claims.values()]
    assert examined == [("open", True), ("open", False)]
    assert [(e["source"], e["basis"]) for e in close(log)] == [("unexamined_claim", ["B1"])]


def test_the_guides_definition_of_an_open_claim_is_the_ledger_s():
    """R2 fixes:ADFIX-2-5: the guide said a claim stays open when every reply was answered or
    withdrawn. The ledger keeps a claim contested while its owner's answer stands unanswered by
    any ruling (the guide's own Contested entry calls that Defended), and sends it back to open
    when every rebut against it is withdrawn (F52). The guide says so, in English and in Chinese."""
    log, _ = reply(claim([]), "B", "A1", "rebut")
    answered, _ = reply(log, "A", "A1", "clarify", 3)
    withdrawn, _ = reply(log, "B", "A1", "concede", 3, active=[*ACTIVE, "D"])
    assert [view(each)["claims"]["A1"]["status"] for each in (log, answered, withdrawn)] == [
        "contested", "contested", "open",
    ]  # fmt: skip

    english = Path("docs/user_guide.md").read_text(encoding="utf-8")
    chinese = Path("docs/user_guide_zh.md").read_text(encoding="utf-8")

    def definition(text: str, pattern: str) -> str:
        found = re.search(pattern, text)
        assert found is not None, pattern
        return found.group(1)  # what the guide says, inside the brackets, of the open state

    opened = definition(english, r"Open \(no rebut stands against it:([^)]*)\)")
    assert "every rebut against it was withdrawn" in opened and not re.search("answered", opened)
    opened_zh = definition(chinese, r"未决（没有成立的反驳：([^）]*)）")
    assert "针对它的反驳都已撤回" in opened_zh and "答复" not in opened_zh

"""NEW-173 (silent-seat reply guard & brief) and NEW-224 / F53 (human structured footers).

Covers:
1. Replying to a seat that never spoke (e.g., turns failed AGENT_OFFLINE) or an unknown claim
   is dropped by the claim ledger and recorded with clear reasons (``silent_seat``,
   ``unknown_claim``) on both message metadata and ``speech.accepted.payload.ledger``.
2. Post-opening turn instructions name silent seats by seat letter only (F2/B15, never raw
   display names) in both ``en`` and ``zh``, across local CLI, connected, a2a, and human seats,
   while keeping blind openings silent about other seats.
3. A human seat submitting a fenced ``speech-footer/2`` block discharges attack & question
   obligations, strips the footer from display prose, and participates in early stop, while
   plain human prose with no footer is still accepted cleanly.
4. ``turns.next`` returns ``obligations`` and ``turns.submit`` measures ``HUMAN_MAX`` against
   prose when a human submits a valid structured footer.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.engine import DebateOrchestrator
from agents_debate.engine.accept import failed_speech_command
from agents_debate.engine.speaker import create_agent_node
from agents_debate.errors import ApiError
from agents_debate.protocol.footer import parse_speech
from agents_debate.protocol.ledger import apply_footer, obligations, view
from agents_debate.providers.a2a import A2AProvider
from agents_debate.providers.base import AgentResult
from agents_debate.providers.offered import OfferedProvider
from agents_debate.runner import accepted, store
from agents_debate.service import turns


def speech(prose: str = "My argument.", **footer) -> str:
    body = {"position": "p", "claims": [], "replies": [], **footer}
    return f"{prose}\n\n```json\n{json.dumps(body)}\n```"


class Scripted:
    def __init__(self, *answers, kind=None):
        self.answers, self.instructions = list(answers), []
        if kind:
            self.kind = kind

    def call_agent(self, instruction, system_prompt=None, **_kwargs):
        self.instructions.append(instruction)
        nxt = self.answers.pop(0)
        if isinstance(nxt, AgentResult):
            return nxt
        return AgentResult(True, nxt, [], {})

    def stop(self):
        pass


def step(state, node):
    return {**state, **node(state).update}


def test_reply_targeting_silent_seat_and_unknown_claim_are_dropped_with_reasons(monkeypatch):
    """NEW-173 (a): replies/questions referencing a silent seat or unknown claim are refused
    and recorded in ledger metadata and speech.accepted payload.ledger."""
    dropped: list[dict[str, str]] = []
    log, _ = apply_footer([], "C", 1, "opening", {"claims": [{"text": "C spoke."}], "replies": []},
                          [], ["A", "B", "C"], silent=["A"])  # fmt: skip
    new, count = apply_footer(
        log, "B", 2, "rebuttal",
        {
            "claims": [],
            "replies": [
                {"claim": "A1", "move": "rebut", "text": "Ada's point about rot is wrong."},
                {"claim": "C9", "move": "rebut", "text": "Nonexistent claim from C."},
            ],
            "open_questions": [{"text": "Why rot?", "to": "A", "claim": "A1"}],
        },
        [], ["A", "B", "C"], silent=["A"], dropped_items=dropped,
    )  # fmt: skip
    assert new == [] and count == 3
    assert dropped == [
        {"kind": "reply", "label": "A1", "reason": "silent_seat"},
        {"kind": "reply", "label": "C9", "reason": "unknown_claim"},
        {"kind": "question", "label": "A1", "reason": "silent_seat"},
    ]

    # End-to-end through the speaker node and the accept transaction's payload:
    state = create_initial_state(
        "Should we migrate?",
        [{"name": "Ada"}, {"name": "Bo"}, {"name": "Cy"}],
        {"language": "en"},
    )
    ada = ProviderAgent(
        "Ada", "p", provider=Scripted(AgentResult(False, "", [], {}, error="AGENT_OFFLINE"))
    )
    bo = ProviderAgent(
        "Bo",
        "p",
        provider=Scripted(
            speech("Bo opens.", claims=[{"text": "Bo claim."}]),
            speech(
                "Bo replies to ghost.",
                replies=[
                    {"claim": "A1", "move": "rebut", "text": "Ada's point."},
                    {"claim": "C9", "move": "rebut", "text": "Ghost C claim."},
                ],
            ),
        ),
    )
    cy = ProviderAgent(
        "Cy", "p", provider=Scripted(speech("Cy opens.", claims=[{"text": "Cy claim."}]))
    )
    nodes = {a.name: create_agent_node(a) for a in (ada, bo, cy)}

    state["current_stage"], state["current_round"] = DebateStage.OPENING, 1
    state = step(state, nodes["Ada"])  # fails AGENT_OFFLINE: Ada never speaks
    state = step(state, nodes["Bo"])
    state = step(state, nodes["Cy"])
    state["current_stage"], state["current_round"] = DebateStage.REBUTTAL, 2
    state = step(state, nodes["Bo"])

    bo_r2 = [m for m in state["messages"] if m["agent_name"] == "Bo"][-1]
    assert bo_r2["metadata"]["ledger_dropped"] == 2
    assert bo_r2["metadata"]["ledger_dropped_items"] == [
        {"kind": "reply", "label": "A1", "reason": "silent_seat"},
        {"kind": "reply", "label": "C9", "reason": "unknown_claim"},
    ]
    assert "A1" not in view(state["ledger"])["claims"]

    # The accept transaction puts dropped count + dropped_items into speech.accepted
    # payload.ledger (``runner/accepted.py``, R1 fixes:ADFIX-6):
    recorded: list[tuple[str, dict]] = []

    class FakeConn:
        def execute(self, *_args):
            return SimpleNamespace(rowcount=1, fetchone=lambda: None)

    monkeypatch.setattr(
        store,
        "append",
        lambda _conn, _claim, kind, payload, **_kw: recorded.append((kind, payload)) or 7,
    )
    accepted.accept(
        FakeConn(),
        store.Claim("d1", "r1", 1, False),
        {"id": "t1", "seat": "Bo", "seat_id": "s-b", "round": 2, "stage": "rebuttal"},
        bo_r2,
        state,
    )
    assert recorded[0][0] == "speech.accepted"
    assert recorded[0][1]["ledger"]["dropped"] == 2
    assert recorded[0][1]["ledger"]["dropped_items"] == [
        {"kind": "reply", "label": "A1", "reason": "silent_seat"},
        {"kind": "reply", "label": "C9", "reason": "unknown_claim"},
    ]


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        (
            "en",
            "Seats that have not spoken yet: A, C. Do not reply to or attribute arguments to them.",
        ),
        ("zh", "尚未发言的席位：A、C。请勿回应或代其表述观点。"),
    ],
)
def test_turn_instruction_names_silent_seats_in_en_and_zh_across_all_seat_kinds(lang, expected):
    """NEW-173 (b): local CLI, connected, a2a, and human turns list silent seats by seat letter
    only (F2/B15) after round 1, in both en and zh, and stay silent during blind opening."""
    hostile_name = "Ada_INJECT_MARKER"
    state = create_initial_state(
        "Topic?",
        [{"name": hostile_name}, {"name": "Bo"}, {"name": "Cy"}],
        {"language": lang},
    )
    # Mark Ada failed in round 1 (never spoke); Cy hasn't spoken yet; Bo spoke once.
    state["current_stage"], state["current_round"] = DebateStage.OPENING, 1
    ada_stub = SimpleNamespace(
        name=hostile_name, last_error_code="AGENT_OFFLINE", last_research_status=None
    )
    state = {**state, **failed_speech_command(ada_stub, state, []).update}
    state["agents"]["Bo"]["speaks_count"] = 1

    # Blind opening: silent seats must NOT be leaked.
    local_open = Scripted("Opening.")
    ProviderAgent("Bo", "p", provider=local_open).generate_response(state)
    assert expected not in local_open.instructions[0]

    # Rebuttal (post-opening): local CLI, connected, human, and a2a all receive the silent-seat line.
    state["current_stage"], state["current_round"] = DebateStage.REBUTTAL, 2

    # 1. Local CLI
    local = Scripted("Local reply.")
    ProviderAgent("Bo", "p", provider=local).generate_response(state)
    assert expected in local.instructions[0]
    # F2/B15: outside the fence on the silent-seat line, only seat letters appear, never the seat name.
    silent_line = next(line for line in local.instructions[0].splitlines() if line == expected)
    assert hostile_name not in silent_line

    # 2. Connected seat (OfferedProvider)
    conn_seen: list[str] = []
    connected = OfferedProvider("connected")
    connected.offer = lambda _k, instr, _sys: conn_seen.append(instr) or AgentResult(
        True, "Connected.", [], {}
    )
    ProviderAgent("Bo", "p", provider=connected).generate_response(state)
    assert expected in conn_seen[0]

    # 3. Human seat (OfferedProvider)
    human_seen: list[str] = []
    human = OfferedProvider("human")
    human.offer = lambda _k, instr, _sys: human_seen.append(instr) or AgentResult(
        True, "Human.", [], {}
    )
    ProviderAgent("Bo", "p", provider=human).generate_response(state)
    assert expected in human_seen[0]
    assert "footer" not in human_seen[0].lower()

    # 4. A2A seat (A2AProvider)
    a2a_seen: list[str] = []

    class RecordingA2A(A2AProvider):
        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            a2a_seen.append(instruction)
            return AgentResult(True, "Remote A2A.", [], {})

    ProviderAgent("Bo", "p", provider=RecordingA2A()).generate_response(state)
    assert expected in a2a_seen[0]


def test_human_turn_with_footer_discharges_obligations_and_plain_prose_still_works():
    """NEW-224 / F53: a human seat submitting a fenced speech-footer/2 block enters claims,
    discharges attack & question duties, and strips the footer from display prose; plain prose
    with no footer is still accepted cleanly. Regression guard, not a statement of row J.2: it holds at a136134 too. What it guards is the engine contract
    the human turn form depends on."""
    human_provider = OfferedProvider("human")
    human_replies = iter(
        [
            speech(
                "Remote work boosts focus.",
                claims=[{"text": "Focus hours rise by 20%.", "sources": [1]}],
                sources=[{"url": "https://example.org/focus", "title": "Focus study"}],
            ),
            speech(
                "Clarifying my metric and answering the question.",
                replies=[{"claim": "B1", "move": "clarify", "text": "Measured over 6 months."}],
                answers=[{"question": "Q1", "text": "Engineering teams of 50+."}],
                open_questions=[{"text": "What about onboarding?", "to": "A", "claim": "A1"}],
            ),
            "Plain human closing statement without any structured footer.",
        ]
    )
    human_provider.offer = lambda _k, _i, _s: AgentResult(True, next(human_replies), [], {})

    agent_a = ProviderAgent(
        "Ada",
        "p",
        provider=Scripted(
            speech("Ada opens.", claims=[{"text": "Office collaboration matters."}]),
            speech(
                "Ada challenges B1.",
                replies=[{"claim": "B1", "move": "rebut", "text": "Short pilot window."}],
                open_questions=[{"text": "Which team size?", "to": "B", "claim": "B1"}],
            ),
        ),
    )
    agent_b = ProviderAgent("Lin", "p", provider=human_provider)
    state = create_initial_state(
        "Remote work?",
        [
            {"name": "Ada", "stance": "support", "provider": "claude_code"},
            {"name": "Lin", "stance": "oppose", "provider": "human"},
        ],
        {"language": "en"},
    )
    node_a, node_b = create_agent_node(agent_a), create_agent_node(agent_b)

    # Round 1: both claim
    state["current_stage"], state["current_round"] = DebateStage.OPENING, 1
    state = step(state, node_a)
    state = step(state, node_b)

    lin_r1 = [m for m in state["messages"] if m["agent_name"] == "Lin"][-1]
    assert lin_r1["content"] == "Remote work boosts focus."  # footer stripped from display prose
    assert "```json" not in lin_r1["content"]
    assert lin_r1["metadata"]["ledger_parse"] == "ok"
    assert lin_r1["metadata"]["evidence"][0]["grounded"] is None
    assert "B1" in view(state["ledger"])["claims"]

    # Round 2: Ada attacks B1 and asks Q1 of human seat B; human B discharges both!
    state["current_stage"], state["current_round"] = DebateStage.REBUTTAL, 2
    state = step(state, node_a)
    assert obligations(state["ledger"], "B") == [
        {"label": "B1", "by": "A"},
        {"label": "Q1", "by": "A"},
    ]
    state = step(state, node_b)

    assert obligations(state["ledger"], "B") == []  # BOTH duties discharged!
    v = view(state["ledger"])
    assert v["questions"]["Q1"]["status"] == "answered"
    assert v["claims"]["B1"]["replies"][0]["answered_round"] == 2
    assert "Q2" in v["questions"] and v["questions"]["Q2"]["to"] == "A"

    # Round 3: human submits plain prose with NO footer -> still accepted cleanly!
    state["current_stage"], state["current_round"] = DebateStage.CLOSING, 3
    state = step(state, node_b)
    lin_r3 = [m for m in state["messages"] if m["agent_name"] == "Lin"][-1]
    assert lin_r3["content"] == "Plain human closing statement without any structured footer."
    assert lin_r3["metadata"]["ledger_parse"] == "absent"
    assert "speech_failed" not in lin_r3["metadata"]


def test_human_seat_with_structured_footers_participates_in_early_stop():
    """NEW-224 / F53: a human seat submitting structured footers discharges duties and lets B16
    early stop fire instead of blocking it. Regression guard, not a statement of row J.2: it holds at a136134 too. What it guards is the engine contract the
    human turn form depends on."""

    class ByRound:
        def __init__(self, script):
            self.script = script

        def call_agent(self, instruction, system_prompt=None, **_kw):
            r = int(re.search(r"Current round: (\d+)", instruction).group(1))
            return AgentResult(True, self.script.get(r, speech("Done.")), [], {})

        def stop(self):
            pass

    human = OfferedProvider("human")
    human_script = {
        1: speech("Human opens.", claims=[{"text": "Commutes cost hours."}]),
        2: speech(
            "Human concedes A1.", replies=[{"claim": "A1", "move": "concede", "text": "Fair."}]
        ),
        3: speech("Human answers Q1.", answers=[{"question": "Q1", "text": "All teams."}]),
    }
    human.offer = lambda _k, instr, _s: AgentResult(
        True,
        human_script.get(int(re.search(r"Current round: (\d+)", instr).group(1)), speech("Done.")),
        [],
        {},
    )
    a_script = {
        1: speech("Agent opens.", claims=[{"text": "Output rises."}]),
        2: speech(
            "Agent asks Q1.", open_questions=[{"text": "Which teams?", "to": "B", "claim": "B1"}]
        ),
        3: speech(
            "Agent concedes B1.", replies=[{"claim": "B1", "move": "concede", "text": "Agreed."}]
        ),
    }
    config = DebateConfig(
        topic="Remote work?",
        agents=[
            AgentConfig(name="Ada", stance="support", provider="claude_code"),
            AgentConfig(name="Lin", stance="oppose", provider="human"),
        ],
        termination=TerminationConfig(max_rounds=6, early_stop=True),
    )
    orch = DebateOrchestrator()
    with contextlib.redirect_stdout(io.StringIO()):
        orch.setup(
            config,
            prebuilt_agents={
                "Ada": ProviderAgent("Ada", "p", provider=ByRound(a_script)),
                "Lin": ProviderAgent("Lin", "p", provider=human),
            },
        )
        result = orch.run_debate()
    assert result["success"], result.get("error")
    assert result["state"]["early_stop"] is True
    assert result["state"]["termination_status"]["code"] == "early_stop"


def test_turns_next_returns_obligations_and_submit_allows_human_prose_plus_footer(monkeypatch):
    """Service layer: turns.next exposes obligations on Offered; turns.submit caps human prose
    at HUMAN_MAX while permitting a valid structured speech-footer/2 block."""
    tid, did, sid = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    now = datetime.now(timezone.utc)
    duties = [{"label": "B1", "by": "A"}, {"label": "Q1", "by": "room"}]

    class FakeConn:
        def __init__(self):
            self.submitted: list[tuple] = []

        def execute(self, sql, params=None):
            if "SELECT t.id" in sql:
                row = (
                    tid,
                    did,
                    sid,
                    "Lin",
                    "human",
                    2,
                    "rebuttal",
                    "instr",
                    "sys",
                    {"web_search": False},
                    duties,
                    now,
                    "offered",
                    1,
                )
                return SimpleNamespace(fetchone=lambda: row)
            if "FOR UPDATE OF t" in sql:  # the turn Lin has not answered yet
                row = ("claimed", "user:usr_1", "digest", True, None, "human", None, None)
                return SimpleNamespace(fetchone=lambda: row)
            if "SET status = 'submitted'" in sql:
                self.submitted.append(params)
            return SimpleNamespace(fetchone=lambda: None)

    conn = FakeConn()
    ctx = SimpleNamespace(conn=conn, user_id="usr_1", workspace="w1", role="member", agent_id=None)
    monkeypatch.setattr(turns, "_append_event", lambda *_a, **_kw: 1)

    got = turns._take(ctx, turns.NextRequest(debate_id=did, seat_id=sid))
    assert got is not None
    assert [(o.label, o.by) for o in got.obligations] == [("B1", "A"), ("Q1", "room")]

    monkeypatch.setattr(turns, "_claimed", lambda *_a: "human")
    # 7,500 chars prose + valid structured footer (> 8,000 combined chars, < 64 KiB) -> accepted!
    big_prose = "a" * 7500
    valid_with_footer = speech(
        big_prose,
        claims=[{"text": "c" * 400}, {"text": "d" * 400}],
        replies=[{"claim": "B1", "move": "clarify", "text": "e" * 400}],
    )
    assert len(valid_with_footer) > turns.HUMAN_MAX
    assert parse_speech(valid_with_footer).parse == "ok"
    res = turns.submit(
        ctx, turns.SubmitRequest(turn_id=tid, turn_token="tok", text=valid_with_footer)
    )
    assert res.status == "submitted" and conn.submitted[-1][0] == valid_with_footer

    # Plain prose over HUMAN_MAX -> still rejected!
    with pytest.raises(ApiError) as exc:
        turns.submit(ctx, turns.SubmitRequest(turn_id=tid, turn_token="tok", text="x" * 8001))
    assert exc.value.code == "VALIDATION_ERROR"

    # Prose over HUMAN_MAX even with a valid footer -> still rejected!
    with pytest.raises(ApiError) as exc2:
        turns.submit(
            ctx, turns.SubmitRequest(turn_id=tid, turn_token="tok", text=speech("x" * 8001))
        )
    assert exc2.value.code == "VALIDATION_ERROR"

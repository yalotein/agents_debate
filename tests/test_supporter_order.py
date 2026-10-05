"""Speaker-order construction in create_initial_state.

The order is a stable partition of the declared participants: supporters
in declared order, then neutrals, then opposers (review 2026-10-04 L-01:
insert(0, ...) reversed the supporters).
"""

from agents_debate.core.state import create_initial_state


def _agent(name: str, stance: str) -> dict:
    return {"name": name, "stance": stance, "role": f"{stance} expert"}


def test_supporters_keep_their_declared_order():
    state = create_initial_state(
        topic="T",
        agents=[_agent("S1", "support"), _agent("S2", "support")],
        config={},
    )
    assert state["agent_order"] == ["S1", "S2"]


def test_full_partition_is_stable_within_each_stance():
    state = create_initial_state(
        topic="T",
        agents=[
            _agent("N1", "neutral"),
            _agent("S1", "support"),
            _agent("O1", "oppose"),
            _agent("S2", "support"),
            _agent("N2", "neutral"),
            _agent("O2", "oppose"),
        ],
        config={},
    )
    assert state["agent_order"] == ["S1", "S2", "N1", "N2", "O1", "O2"]
    # The original order mirrors the resolved speaking order at creation.
    assert state["original_agent_order"] == ["S1", "S2", "N1", "N2", "O1", "O2"]

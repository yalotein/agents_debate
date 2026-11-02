"""Behavioral checks for round-level speaker-order shuffling."""

import random

from agents_debate.nodes.moderator_node import ModeratorNode


def make_state(*, enabled=True, seed=7, round_number=1, messages=None):
    return {
        "config": {"shuffle_speakers": enabled, "shuffle_seed": seed},
        "current_round": round_number,
        "agent_order": ["A", "B", "C", "D"],
        "messages": messages or [],
        "shuffle_history": [],
    }


def test_shuffle_is_a_reproducible_permutation_and_records_round():
    node = ModeratorNode(None)

    order, update = node._maybe_shuffle_order(make_state())

    assert order == ["A", "C", "D", "B"]
    assert sorted(order) == ["A", "B", "C", "D"]
    assert update is not None
    assert update["agent_order"] == order
    assert update["shuffle_history"][0]["round"] == 1
    assert update["shuffle_history"][0]["order"] == order


def test_shuffle_does_not_mutate_process_global_random_state():
    random.seed(91)
    expected_next_value = random.Random(91).random()
    node = ModeratorNode(None)

    node._maybe_shuffle_order(make_state())

    assert random.random() == expected_next_value


def test_shuffle_is_not_repeated_after_a_speaker_started_the_round():
    state = make_state(
        messages=[{"agent_name": "A", "round_number": 1}],
    )

    order, update = ModeratorNode(None)._maybe_shuffle_order(state)

    assert order == state["agent_order"]
    assert update is None


def test_shuffle_disabled_preserves_order_and_history():
    state = make_state(enabled=False)

    order, update = ModeratorNode(None)._maybe_shuffle_order(state)

    assert order == state["agent_order"]
    assert update is None
    assert state["shuffle_history"] == []

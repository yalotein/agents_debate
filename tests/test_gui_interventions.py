"""GUI intervention acceptance must gate provider and transcript side effects."""

from types import SimpleNamespace

import pytest

from agents_debate.core.config import MAX_INTERRUPT_CHARS
from agents_debate.core.message_gateway import MessageGateway
from gui.interventions import submit_gui_intervention


class StopProbe:
    def __init__(self):
        self.stop_calls = 0

    def stop(self):
        self.stop_calls += 1


@pytest.mark.parametrize("rejection", ["oversized", "stopped"])
def test_rejected_intervention_has_no_provider_or_transcript_side_effects(rejection):
    gateway = MessageGateway()
    if rejection == "stopped":
        gateway.request_stop()
        content = "valid input"
    else:
        content = "x" * (MAX_INTERRUPT_CHARS + 1)
    probe = StopProbe()
    orchestrator = SimpleNamespace(agents={"Alice": SimpleNamespace(provider=probe)})

    result, transcript_entry = submit_gui_intervention(
        gateway, orchestrator, content, "Alice", current_round=3
    )

    assert result == "rejected"
    assert transcript_entry is None
    assert probe.stop_calls == 0
    assert gateway.check_interrupt() is None
    assert not gateway.pending_messages


def test_blank_intervention_is_rejected_before_gateway_or_provider_side_effects():
    gateway = MessageGateway()
    probe = StopProbe()
    orchestrator = SimpleNamespace(agents={"Alice": SimpleNamespace(provider=probe)})

    result, transcript_entry = submit_gui_intervention(
        gateway, orchestrator, " \n\t", "Alice", current_round=1
    )

    assert (result, transcript_entry) == ("empty", None)
    assert probe.stop_calls == 0
    assert gateway.check_interrupt() is None
    assert not gateway.pending_messages


def test_accepted_targeted_intervention_stops_provider_and_matches_gateway_transcript():
    gateway = MessageGateway()
    probe = StopProbe()
    orchestrator = SimpleNamespace(agents={"Alice": SimpleNamespace(provider=probe)})
    payload = "**correct this** https://example.test\n```text```\x01"

    result, transcript_entry = submit_gui_intervention(
        gateway, orchestrator, payload, "Alice", current_round=4
    )

    assert result == "accepted"
    assert transcript_entry["content"] == payload
    assert transcript_entry["round_number"] == 4
    assert transcript_entry["metadata"] == {"target": "Alice"}
    assert gateway.check_interrupt()["message"] == payload
    assert gateway.check_interrupt()["target_agent"] == "Alice"
    assert gateway.get_pending_messages("Alice")[0]["content"] == payload
    assert probe.stop_calls == 1

"""MessageGateway control semantics.

Pause was a no-op for the life of the GUI: `request_pause` set a flag nobody
read while `wait_if_paused` waited on an event nobody cleared. These tests
fail if that regresses.
"""

import threading
import time
from datetime import datetime, timezone

import pytest

from agents_debate.core.message_gateway import (
    MessageGateway,
    get_message_gateway,
    reset_message_gateway,
)

# A blocked thread has to be observed for longer than one poll interval.
POLL = 0.05
SETTLE = 0.3


@pytest.fixture
def gateway():
    reset_message_gateway()
    yield MessageGateway()
    reset_message_gateway()


def _wait_in_thread(gateway: MessageGateway, sink: dict) -> threading.Thread:
    thread = threading.Thread(
        target=lambda: sink.setdefault("returned", gateway.wait_if_paused(poll_seconds=POLL)),
        daemon=True,
    )
    thread.start()
    return thread


class TestPause:
    def test_wait_returns_immediately_when_not_paused(self, gateway):
        assert gateway.wait_if_paused(poll_seconds=POLL) is False

    def test_pause_blocks_until_resume(self, gateway):
        sink: dict = {}
        gateway.request_pause()
        thread = _wait_in_thread(gateway, sink)

        time.sleep(SETTLE)
        assert thread.is_alive(), "wait_if_paused returned while paused"

        gateway.resume()
        thread.join(timeout=2.0)
        assert not thread.is_alive(), "resume did not release the debate"
        assert sink["returned"] is False, "resume must not look like a stop"

    def test_status_reports_paused(self, gateway):
        assert gateway.get_status()["pause_requested"] is False
        gateway.request_pause()
        assert gateway.get_status()["pause_requested"] is True
        gateway.resume()
        assert gateway.get_status()["pause_requested"] is False

    def test_resume_reports_whether_it_did_anything(self, gateway):
        assert gateway.resume() is False
        gateway.request_pause()
        assert gateway.resume() is True


class TestStop:
    def test_stop_while_paused_releases_and_reports_stop(self, gateway):
        sink: dict = {}
        gateway.request_pause()
        thread = _wait_in_thread(gateway, sink)
        time.sleep(SETTLE)
        assert thread.is_alive()

        gateway.request_stop()
        thread.join(timeout=2.0)
        assert not thread.is_alive(), "stop did not wake a paused debate"
        assert sink["returned"] is True, "caller must learn the debate should stop"

    def test_reset_clears_pause(self, gateway):
        gateway.request_pause()
        gateway.reset()
        assert gateway.wait_if_paused(poll_seconds=POLL) is False

    def test_resume_after_stop_does_not_cancel_stop(self, gateway):
        gateway.request_pause()
        gateway.request_stop()

        # Late control requests may release the pause event, but only reset()
        # starts a new debate and clears the terminal stop request.
        assert gateway.resume() is False
        assert gateway.check_stop() is True
        assert gateway.wait_if_paused(poll_seconds=POLL) is True

    def test_repeated_stop_and_late_pause_remain_stopped_until_reset(self, gateway):
        assert gateway.request_stop() is True
        assert gateway.request_stop() is True
        assert gateway.request_pause() is False
        assert gateway.request_interrupt("stale post-stop input") is False
        assert gateway.wait_if_paused(poll_seconds=POLL) is True

        gateway.reset()
        assert gateway.check_stop() is False
        assert gateway.wait_if_paused(poll_seconds=POLL) is False


class TestInterrupt:
    @pytest.mark.parametrize("length, accepted", [(1999, True), (2000, True), (2001, False)])
    def test_gui_intervention_character_limit_is_inclusive(self, gateway, length, accepted):
        from agents_debate.core.config import MAX_INTERRUPT_CHARS

        assert MAX_INTERRUPT_CHARS == 2000
        payload = "x" * length
        assert gateway.request_human_intervention(payload) is accepted
        if accepted:
            assert gateway.check_interrupt()["message"] == payload
        else:
            assert gateway.check_interrupt() is None

    def test_gui_intervention_rejection_is_atomic_for_oversized_input(self, gateway):
        from agents_debate.core.config import MAX_INTERRUPT_CHARS

        oversized = "x" * (MAX_INTERRUPT_CHARS + 1)
        assert gateway.request_human_intervention(oversized, target_agent="Alice") is False
        assert gateway.check_interrupt() is None
        assert not gateway.pending_messages

    def test_gui_intervention_atomically_routes_targeted_message(self, gateway):
        payload = "URL https://example.test/a?b=1\n```code```\t\x01"
        assert gateway.request_human_intervention(payload, target_agent="Alice") is True
        interrupt = gateway.check_interrupt()
        assert interrupt["message"] == payload
        assert interrupt["target_agent"] == "Alice"
        queued = gateway.get_pending_messages("Alice")
        assert queued[0]["content"] == payload

    def test_gui_intervention_does_not_queue_after_stop(self, gateway):
        gateway.request_stop()
        assert gateway.request_human_intervention("late", target_agent="Alice") is False
        assert gateway.check_interrupt() is None
        assert not gateway.pending_messages

    def test_interrupt_round_trip(self, gateway):
        assert gateway.check_interrupt() is None
        gateway.request_interrupt("hold on", source="test", target_agent="Alice")

        peeked = gateway.check_interrupt()
        assert peeked["message"] == "hold on"
        assert peeked["target_agent"] == "Alice"
        # check_interrupt peeks; ghost mode depends on it not consuming.
        assert gateway.check_interrupt() is not None

        taken = gateway.check_and_clear_interrupt()
        assert taken["message"] == "hold on"
        assert gateway.check_interrupt() is None

    def test_oversized_interrupt_is_rejected_without_logging_content(self, gateway, capsys):
        from agents_debate.core.config import MAX_INTERRUPT_CHARS

        secret_marker = "PRIVATE_INPUT_MARKER"
        assert gateway.request_interrupt(secret_marker + "x" * MAX_INTERRUPT_CHARS) is False
        assert gateway.check_interrupt() is None
        assert secret_marker not in capsys.readouterr().out

    def test_interrupt_log_never_contains_user_content(self, gateway, capsys):
        secret_marker = "PRIVATE_INPUT_MARKER"
        assert gateway.request_interrupt(secret_marker) is True
        assert secret_marker not in capsys.readouterr().out

    def test_second_interrupt_queues_instead_of_overwriting(self, gateway):
        assert gateway.request_interrupt("first", source="human") is True
        assert gateway.request_human_intervention("second", target_agent="Alice") is True
        assert gateway.resume_with_message("third", source="cli_resume") == "resumed"

        assert gateway.check_interrupt()["message"] == "first"  # peek keeps the head
        taken = [gateway.check_and_clear_interrupt() for _ in range(3)]

        assert [item["message"] for item in taken] == ["first", "second", "third"]
        assert taken[1]["target_agent"] == "Alice"
        assert gateway.interrupt_requested is False

    def test_interventions_past_the_cap_are_refused(self, gateway):
        from agents_debate.core.config import MAX_INTERVENTIONS_PER_DEBATE

        for index in range(MAX_INTERVENTIONS_PER_DEBATE):
            submit = gateway.request_interrupt if index % 2 else gateway.request_human_intervention
            assert submit(f"note {index}") is True
        while gateway.check_and_clear_interrupt():  # all 50 stay queued; drain them
            pass
        assert gateway.request_interrupt("one too many") is False
        assert gateway.request_human_intervention("one too many") is False
        assert gateway.queue_message_for_agent("Alice", {"content": "one too many"}) is False
        gateway.request_pause()
        # The cap refuses the message but must not leave the debate paused.
        assert gateway.resume_with_message("one too many") == "message_refused"
        assert gateway.pause_event.is_set()
        assert gateway.check_interrupt() is None
        assert gateway.resume_with_message("") == "resumed"  # a bare resume still works
        gateway.reset()
        assert gateway.request_interrupt("new debate") is True

    def test_queued_mentions_spend_intervention_slots(self, gateway):
        from agents_debate.core.config import MAX_INTERVENTIONS_PER_DEBATE

        for index in range(MAX_INTERVENTIONS_PER_DEBATE):
            assert gateway.queue_message_for_agent("Alice", {"content": f"@{index}"}) is True
        assert gateway.request_interrupt("one too many") is False
        assert gateway.queue_message_for_agent("Bob", {"content": "late"}) is False
        gateway.reset()
        gateway.request_stop()
        assert gateway.queue_message_for_agent("Alice", {"content": "after stop"}) is False

    def test_pending_messages_are_queued_per_agent(self, gateway):
        gateway.queue_message_for_agent("Alice", {"content": "your turn"})
        assert gateway.has_pending_messages("Alice") is True
        assert gateway.has_pending_messages("Bob") is False

        drained = gateway.get_pending_messages("Alice")
        assert [m["content"] for m in drained] == ["your turn"]
        assert datetime.fromisoformat(
            drained[0]["queued_at"]
        ).utcoffset() == timezone.utc.utcoffset(None)
        assert gateway.has_pending_messages("Alice") is False

    def test_pending_message_size_and_target_count_are_bounded(self, gateway):
        from agents_debate.core.config import MAX_INTERRUPT_CHARS

        oversized = "x" * (MAX_INTERRUPT_CHARS + 1)
        assert gateway.queue_message_for_agent("Alice", {"content": oversized}) is False
        assert not gateway.pending_messages
        for index in range(6):
            assert (
                gateway.queue_message_for_agent(
                    f"Agent{index}",
                    {"content": "x", "sender_id": "sender", "raw_event": "x" * 100_000},
                )
                is True
            )
        assert gateway.queue_message_for_agent("Seventh", {"content": "x"}) is False
        assert len(gateway.pending_messages) == 6
        queued = gateway.pending_messages["Agent0"][0]
        assert queued["content"] == "x"
        assert queued["sender_id"] == "sender"
        assert set(queued) == {"content", "sender_id", "queued_at"}


def test_singleton_resets_between_debates():
    reset_message_gateway()
    first = get_message_gateway()
    first.request_pause()
    reset_message_gateway()
    second = get_message_gateway()
    assert second is not first
    assert second.wait_if_paused(poll_seconds=POLL) is False


def test_run_debate_gives_each_debate_its_own_gateway_and_resets_it_at_the_end():
    """RC-20: one process-wide gateway let a stop from one run abort the next."""
    from types import SimpleNamespace

    from agents_debate.core.config import DebateConfig
    from agents_debate.core.message_gateway import live_gateways
    from agents_debate.orchestrator import DebateOrchestrator

    get_message_gateway().request_stop()  # stale stop left by an earlier run
    orchestrator = DebateOrchestrator()
    assert orchestrator.message_gateway is not get_message_gateway()
    orchestrator.config = DebateConfig(topic="gateway lifecycle")
    seen = {}

    def invoke(state, config):
        seen["live"] = live_gateways()
        seen["current"] = get_message_gateway()
        get_message_gateway().request_stop()  # e.g. a CLI /stop mid-run
        get_message_gateway().request_interrupt("late human note")
        return {**state, "messages": []}

    orchestrator.graph = SimpleNamespace(invoke=invoke)
    orchestrator.run_debate()

    gateway = orchestrator.message_gateway
    assert seen == {"live": [gateway], "current": gateway}
    assert live_gateways() == []
    assert gateway.check_stop() is False and gateway.check_interrupt() is None
    assert get_message_gateway() is not gateway

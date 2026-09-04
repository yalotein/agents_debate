"""MessageGateway control semantics.

Pause was a no-op for the life of the GUI: `request_pause` set a flag nobody
read while `wait_if_paused` waited on an event nobody cleared. These tests
fail if that regresses.
"""

import threading
import time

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


class TestInterrupt:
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

    def test_pending_messages_are_queued_per_agent(self, gateway):
        gateway.queue_message_for_agent("Alice", {"content": "your turn"})
        assert gateway.has_pending_messages("Alice") is True
        assert gateway.has_pending_messages("Bob") is False

        drained = gateway.get_pending_messages("Alice")
        assert [m["content"] for m in drained] == ["your turn"]
        assert gateway.has_pending_messages("Alice") is False


def test_singleton_resets_between_debates():
    reset_message_gateway()
    first = get_message_gateway()
    first.request_pause()
    reset_message_gateway()
    second = get_message_gateway()
    assert second is not first
    assert second.wait_if_paused(poll_seconds=POLL) is False

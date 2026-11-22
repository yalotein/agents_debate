"""Message Gateway: the in-process GUI's control channel into one running debate.

Pause, resume, stop and the GUI's interventions. The runner path uses the ``interventions``
table and the debate row instead; this module goes with Streamlit (plan row 6.5).
"""

import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from agents_debate.core.config import MAX_INTERRUPT_CHARS, MAX_INTERVENTIONS_PER_DEBATE


class MessageGateway:
    """Handles external messages (human input, commands) during debate

    Thread-safe gateway for:
    - Human interrupt requests
    - Pause/resume commands
    - External messages to inject into debate
    """

    def __init__(self):
        """Initialize message gateway"""
        self.stop_requested: bool = False
        # Human interrupts wait in arrival order; a second one no longer
        # overwrites the first. The intervention cap keeps it below maxlen.
        self._interrupts: deque = deque(maxlen=MAX_INTERVENTIONS_PER_DEBATE)
        self.current_speaker = None  # Track current speaker for @trigger
        self.pending_messages: Dict[str, list] = {}  # Queue messages for specific agents
        self.interventions_accepted = 0  # capped so the graph step budget holds
        # Pause is a threading.Event: set = running, cleared = paused.
        # Debate nodes block on it between speeches; stop also releases it.
        self.pause_event = threading.Event()
        self.pause_event.set()
        self._lock = threading.Lock()
        self._callbacks: Dict[str, list] = {"interrupt": [], "pause": [], "stop": [], "message": []}

    def request_human_intervention(
        self, message: str, target_agent: Optional[str] = None, source: str = "gui_user"
    ) -> bool:
        """Atomically accept a GUI intervention and its optional target queue.

        The GUI must not stop providers or persist a transcript entry when the
        gateway rejects an intervention. Keeping validation, targeted enqueue,
        and interrupt registration under one lock prevents half-accepted input.
        """
        if (
            not isinstance(message, str)
            or len(message) > MAX_INTERRUPT_CHARS
            or (
                target_agent is not None
                and (
                    not isinstance(target_agent, str) or not target_agent or len(target_agent) > 80
                )
            )
        ):
            return False

        with self._lock:
            if self.stop_requested or not self._take_intervention_slot():
                return False

            if target_agent is not None:
                if target_agent not in self.pending_messages and len(self.pending_messages) >= 6:
                    return False
                queue = self.pending_messages.setdefault(target_agent, [])
                if len(queue) >= 50:
                    queue.pop(0)
                queue.append(
                    {
                        "content": message,
                        "sender_id": "",
                        "queued_at": datetime.now(timezone.utc).isoformat(),
                    }
                )

            self._enqueue_interrupt(message, source, target_agent)
            return True

    @property
    def interrupt_requested(self) -> bool:
        """True while at least one human interrupt waits to be delivered."""
        return bool(self._interrupts)

    def _enqueue_interrupt(self, message: str, source: str, target_agent: Optional[str]) -> None:
        """Queue one interrupt and notify listeners (caller holds lock)."""
        item = {"message": message, "source": source, "target_agent": target_agent}
        self._interrupts.append(item)
        self._trigger_callbacks("interrupt", dict(item))

    def _take_intervention_slot(self) -> bool:
        """Count one accepted intervention; False once the cap is used up (caller holds lock)."""
        if self.interventions_accepted >= MAX_INTERVENTIONS_PER_DEBATE:
            return False
        self.interventions_accepted += 1
        return True

    def set_current_speaker(self, speaker_name: str):
        """Set current speaker (for @trigger detection)

        Args:
            speaker_name: Name of current speaking agent
        """
        with self._lock:
            self.current_speaker = speaker_name

    def get_pending_messages(
        self, agent_name: str, max_age_seconds: int = 3600, limit: Optional[int] = None
    ) -> list:
        """Get pending messages for an agent with timeout filtering

        Args:
            agent_name: Name of agent
            max_age_seconds: Maximum age of messages (default 1 hour)
            limit: Take at most this many; the rest stay queued for a later turn

        Returns:
            List of pending messages (filtered by age)
        """
        with self._lock:
            all_messages = self.pending_messages.get(agent_name, [])

            # Filter messages by age
            current_time = datetime.now(timezone.utc)
            valid_messages = []

            for msg in all_messages:
                if isinstance(msg, dict) and "queued_at" in msg:
                    try:
                        queued_time = datetime.fromisoformat(msg["queued_at"])
                        age = (current_time - queued_time).total_seconds()

                        if age <= max_age_seconds:
                            valid_messages.append(msg)
                        else:
                            print(f"Dropping expired mention (age: {age:.0f}s)")
                    except Exception:
                        # If we can't parse time, keep the message
                        valid_messages.append(msg)
                else:
                    # Messages without timestamp are always valid
                    valid_messages.append(msg)

            # Expired messages are dropped; untaken valid ones stay queued.
            taken = valid_messages if limit is None else valid_messages[:limit]
            self.pending_messages[agent_name] = valid_messages[len(taken) :]
            return taken

    def has_pending_messages(self, agent_name: str) -> bool:
        """Check if agent has pending messages (without clearing)

        Args:
            agent_name: Name of agent

        Returns:
            True if agent has pending messages
        """
        with self._lock:
            return len(self.pending_messages.get(agent_name, [])) > 0

    def request_pause(self) -> bool:
        """Request debate pause.

        Clears ``pause_event`` so ``wait_if_paused`` blocks between speeches.
        ``resume()`` or ``request_stop()`` release it.

        Returns:
            Whether request was registered successfully
        """
        with self._lock:
            if self.stop_requested:
                return False
            self.pause_event.clear()
            self._trigger_callbacks("pause", {})
            return True

    def resume(self) -> bool:
        """Release a paused debate.

        Returns:
            Whether the debate was paused before this call
        """
        with self._lock:
            if self.stop_requested:
                return False
            was_paused = not self.pause_event.is_set()
            self.pause_event.set()
            return was_paused

    def request_stop(self) -> bool:
        """Request debate stop/termination

        Returns:
            Whether request was registered successfully
        """
        with self._lock:
            self.stop_requested = True
            # Release a paused debate so the stop can be observed
            self.pause_event.set()
            self._trigger_callbacks("stop", {})
            return True

    def check_interrupt(self) -> Optional[Dict[str, Any]]:
        """Peek at the oldest queued interrupt WITHOUT removing it (for ghost mode)

        Returns:
            Dict with interrupt info if interrupt was requested, None otherwise
        """
        with self._lock:
            if not self._interrupts:
                return None
            return {
                "requested": True,
                **self._interrupts[0],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def clear_interrupt(self) -> None:
        """Drop the oldest queued interrupt without returning data"""
        with self._lock:
            if self._interrupts:
                self._interrupts.popleft()

    def check_and_clear_interrupt(self) -> Optional[Dict[str, Any]]:
        """Take the oldest queued interrupt (called by coordinator)

        Returns:
            Dict with interrupt info if interrupt was requested, None otherwise
        """
        with self._lock:
            if not self._interrupts:
                return None
            return {
                "requested": True,
                **self._interrupts.popleft(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def wait_if_paused(self, poll_seconds: float = 0.5) -> bool:
        """Block while paused, until resumed or stopped.

        Debate nodes call this between speeches so a GUI pause actually
        holds the debate instead of being silently ignored.

        Args:
            poll_seconds: How often to re-check the stop flag while paused

        Returns:
            True if the debate should stop (stop requested while paused),
            False if debate should continue (resumed)
        """
        while not self.pause_event.wait(timeout=poll_seconds):
            if self.check_stop():
                return True
        # request_stop() also sets pause_event to wake us; report the stop.
        return self.check_stop()

    def check_stop(self) -> bool:
        """Check if stop is requested

        Returns:
            True if stop was requested
        """
        with self._lock:
            return self.stop_requested

    def register_callback(self, event: str, callback: Callable[[Dict[str, Any]], None]):
        """Register callback for event

        Args:
            event: Event type (interrupt, pause, stop, message)
            callback: Callback function
        """
        if event in self._callbacks:
            with self._lock:
                self._callbacks[event].append(callback)

    def unregister_callback(self, event: str, callback: Callable[[Dict[str, Any]], None]):
        """Remove one previously registered callback without disturbing peers."""
        if event in self._callbacks:
            with self._lock:
                try:
                    self._callbacks[event].remove(callback)
                except ValueError:
                    pass

    def _trigger_callbacks(self, event: str, data: Dict[str, Any]):
        """Trigger all callbacks for event"""
        for callback in self._callbacks.get(event, []):
            try:
                callback(data)
            except Exception:
                print("Error in message gateway callback")

    def reset(self):
        """Reset all flags (used when starting new debate)"""
        with self._lock:
            self._interrupts.clear()
            self.stop_requested = False
            self.current_speaker = None
            self.pending_messages.clear()
            self.interventions_accepted = 0
            self.pause_event.set()  # New debate starts unpaused

    def get_status(self) -> Dict[str, Any]:
        """Get current gateway status

        Returns:
            Dict with current status
        """
        with self._lock:
            return {
                "interrupt_requested": self.interrupt_requested,
                "pause_requested": not self.pause_event.is_set(),
                "stop_requested": self.stop_requested,
                "current_speaker": self.current_speaker,
                "has_pending_message": self.interrupt_requested,
                "pending_messages_count": sum(len(msgs) for msgs in self.pending_messages.values()),
                "paused": not self.pause_event.is_set(),
            }

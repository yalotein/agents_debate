"""Message Gateway - Handle external messages during debate

Provides interface for human intervention and external commands.
"""

import threading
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
        self.interrupt_requested = False
        self.interrupt_message = None
        self.interrupt_source = None
        self.interrupt_target = None  # Track target agent for @mention interrupt
        self.current_speaker = None  # Track current speaker for @trigger
        self.pending_messages: Dict[str, list] = {}  # Queue messages for specific agents
        self.interventions_accepted = 0  # capped so the graph step budget holds
        # Pause is a threading.Event: set = running, cleared = paused.
        # Debate nodes block on it between speeches; stop also releases it.
        self.pause_event = threading.Event()
        self.pause_event.set()
        self._lock = threading.Lock()
        self._callbacks: Dict[str, list] = {"interrupt": [], "pause": [], "stop": [], "message": []}

    def request_interrupt(
        self, message: str, source: str = "unknown", target_agent: Optional[str] = None
    ) -> bool:
        """Request debate interrupt with message

        Args:
            message: Message from human to inject into debate
            source: Source of interrupt (at_trigger, human, etc.)
            target_agent: Optional agent who was @mentioned and should speak next

        Returns:
            Whether request was registered successfully
        """
        if (
            not isinstance(message, str)
            or len(message) > MAX_INTERRUPT_CHARS
            or (target_agent is not None and len(target_agent) > 80)
        ):
            return False
        with self._lock:
            # A terminal stop belongs to the current debate. Do not let late
            # control/message events masquerade as work for that stopped run.
            if self.stop_requested or not self._take_intervention_slot():
                return False
            self.interrupt_requested = True
            self.interrupt_message = message
            self.interrupt_source = source
            self.interrupt_target = target_agent  # Store target agent
            print("[MessageGateway] Interrupt requested")
            self._trigger_callbacks(
                "interrupt", {"message": message, "source": source, "target_agent": target_agent}
            )
            return True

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

            self.interrupt_requested = True
            self.interrupt_message = message
            self.interrupt_source = source
            self.interrupt_target = target_agent
            self._trigger_callbacks(
                "interrupt", {"message": message, "source": source, "target_agent": target_agent}
            )
            return True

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

    def queue_message_for_agent(
        self, agent_name: str, message_data: Dict[str, Any], max_queue_size: int = 50
    ) -> bool:
        """Queue message for a specific agent with size limit

        Args:
            agent_name: Name of target agent
            message_data: Message data dict
            max_queue_size: Maximum queue size (default 50)
        """
        content = message_data.get("content") if isinstance(message_data, dict) else None
        if (
            not isinstance(agent_name, str)
            or not agent_name
            or len(agent_name) > 80
            or not isinstance(content, str)
            or len(content) > MAX_INTERRUPT_CHARS
        ):
            return False
        # Retain only the two fields consumed by the mention node. Feishu's
        # full raw_event can be up to the webhook body limit and must not be
        # duplicated 50 times in each target queue.
        message_data = {
            "content": content,
            "sender_id": str(message_data.get("sender_id", ""))[:128],
        }
        max_queue_size = max(1, min(max_queue_size, 50))
        with self._lock:
            if agent_name not in self.pending_messages:
                if len(self.pending_messages) >= 6:
                    return False
                self.pending_messages[agent_name] = []

            # Check queue size limit
            if len(self.pending_messages[agent_name]) >= max_queue_size:
                # Remove oldest message if queue is full
                self.pending_messages[agent_name].pop(0)
                print("Mention queue full; removed oldest message")

            # Add timestamp to message_data for timeout handling
            if isinstance(message_data, dict):
                message_data["queued_at"] = datetime.now(timezone.utc).isoformat()

            self.pending_messages[agent_name].append(message_data)
            print("Queued message for agent")
            return True

    def get_pending_messages(self, agent_name: str, max_age_seconds: int = 3600) -> list:
        """Get pending messages for an agent with timeout filtering

        Args:
            agent_name: Name of agent
            max_age_seconds: Maximum age of messages (default 1 hour)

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

            # Clear queue and return only valid messages
            self.pending_messages[agent_name] = []
            return valid_messages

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

    def resume_with_message(self, message: str = "", source: str = "unknown") -> bool:
        """Atomically register resume input before releasing a paused graph.

        If the pause event were set before the interrupt fields were stored,
        the next agent could wake, pass its interrupt check, and start a speech
        without seeing the human's resume argument. Both operations therefore
        happen under the same lock, with the event released last.

        Returns whether the request was accepted. Empty *message* is a normal
        message-free resume; terminal stops and invalid input are rejected.
        """
        if not isinstance(message, str) or len(message) > MAX_INTERRUPT_CHARS:
            return False

        with self._lock:
            if self.stop_requested or (message and not self._take_intervention_slot()):
                return False
            if message:
                self.interrupt_requested = True
                self.interrupt_message = message
                self.interrupt_source = source
                self.interrupt_target = None
                self._trigger_callbacks(
                    "interrupt", {"message": message, "source": source, "target_agent": None}
                )
            self.pause_event.set()
            return True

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
        """Check for interrupt WITHOUT clearing flag (for ghost mode)

        Returns:
            Dict with interrupt info if interrupt was requested, None otherwise
        """
        with self._lock:
            if self.interrupt_requested:
                return {
                    "requested": True,
                    "message": self.interrupt_message,
                    "source": self.interrupt_source,
                    "target_agent": self.interrupt_target,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            return None

    def clear_interrupt(self) -> None:
        """Clear interrupt flag without returning data"""
        with self._lock:
            self.interrupt_requested = False
            self.interrupt_message = None
            self.interrupt_source = None
            self.interrupt_target = None

    def check_and_clear_interrupt(self) -> Optional[Dict[str, Any]]:
        """Check for interrupt and clear flag (called by coordinator)

        Returns:
            Dict with interrupt info if interrupt was requested, None otherwise
        """
        with self._lock:
            if self.interrupt_requested:
                result = {
                    "requested": True,
                    "message": self.interrupt_message,
                    "source": self.interrupt_source,
                    "target_agent": self.interrupt_target,  # Include target agent
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.interrupt_requested = False
                self.interrupt_message = None
                self.interrupt_source = None
                self.interrupt_target = None
                return result
            return None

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
            self.interrupt_requested = False
            self.interrupt_message = None
            self.interrupt_source = None
            self.interrupt_target = None  # Reset target agent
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


# Global message gateway instance
_message_gateway: Optional[MessageGateway] = None


def get_message_gateway() -> MessageGateway:
    """Get global message gateway instance

    Returns:
        Global MessageGateway instance
    """
    global _message_gateway
    if _message_gateway is None:
        _message_gateway = MessageGateway()
    return _message_gateway


def reset_message_gateway():
    """Reset global message gateway"""
    global _message_gateway
    if _message_gateway:
        _message_gateway.reset()
    _message_gateway = None

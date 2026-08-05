"""Message Gateway - Handle external messages during debate

Provides interface for human intervention and external commands.
"""

import threading
from typing import Optional, Dict, Any, Callable
from datetime import datetime


class MessageGateway:
    """Handles external messages (human input, commands) during debate

    Thread-safe gateway for:
    - Human interrupt requests
    - Pause/resume commands
    - External messages to inject into debate
    """

    def __init__(self):
        """Initialize message gateway"""
        self.interrupt_requested = False
        self.interrupt_message = None
        self.pause_requested = False
        self.stop_requested = False
        self._lock = threading.Lock()
        self._callbacks: Dict[str, list] = {
            "interrupt": [],
            "pause": [],
            "stop": [],
            "message": []
        }

    def request_interrupt(self, message: str) -> bool:
        """Request debate interrupt with message

        Args:
            message: Message from human to inject into debate

        Returns:
            Whether request was registered successfully
        """
        with self._lock:
            self.interrupt_requested = True
            self.interrupt_message = message
            self._trigger_callbacks("interrupt", {"message": message})
            return True

    def request_pause(self) -> bool:
        """Request debate pause

        Returns:
            Whether request was registered successfully
        """
        with self._lock:
            self.pause_requested = True
            self._trigger_callbacks("pause", {})
            return True

    def request_stop(self) -> bool:
        """Request debate stop/termination

        Returns:
            Whether request was registered successfully
        """
        with self._lock:
            self.stop_requested = True
            self._trigger_callbacks("stop", {})
            return True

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
                    "timestamp": datetime.utcnow().isoformat()
                }
                self.interrupt_requested = False
                self.interrupt_message = None
                return result
            return None

    def check_pause(self) -> bool:
        """Check if pause is requested

        Returns:
            True if pause was requested
        """
        with self._lock:
            if self.pause_requested:
                self.pause_requested = False
                return True
            return False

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
            self._callbacks[event].append(callback)

    def _trigger_callbacks(self, event: str, data: Dict[str, Any]):
        """Trigger all callbacks for event"""
        for callback in self._callbacks.get(event, []):
            try:
                callback(data)
            except Exception as e:
                print(f"Error in callback: {e}")

    def reset(self):
        """Reset all flags (used when starting new debate)"""
        with self._lock:
            self.interrupt_requested = False
            self.interrupt_message = None
            self.pause_requested = False
            self.stop_requested = False

    def get_status(self) -> Dict[str, Any]:
        """Get current gateway status

        Returns:
            Dict with current status
        """
        with self._lock:
            return {
                "interrupt_requested": self.interrupt_requested,
                "pause_requested": self.pause_requested,
                "stop_requested": self.stop_requested,
                "has_pending_message": self.interrupt_requested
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

"""Agent Provider Abstract Interface

Define a unified interface for provider integrations.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from agents_debate.utils.display import print_warning

#: A speech is at most 64 KiB in UTF-8 (design 11 section 3); the turns.text CHECK counts bytes.
SPEECH_BYTES = 65536


@dataclass
class AgentResult:
    """Agent Execution Result"""

    success: bool  # Whether successful
    result: str  # Final output (for debate speech)
    trajectory: List[Dict]  # Complete execution trajectory (optional, for debugging)
    metadata: Dict[str, Any]  # Metadata
    error: Optional[str] = None  # Error message (if failed)

    # Execution statistics
    duration_ms: int = 0  # Execution duration (milliseconds)
    num_turns: int = 0  # Conversation rounds
    cost_usd: float = 0.0  # Cost (USD)
    session_id: Optional[str] = None  # Session ID


class AgentProvider(ABC):
    """Agent Provider Abstract Interface

    Implemented and future agent integrations implement this interface. The
    Claude Code CLI and Codex CLI implement this contract.
    """

    #: The hub sees this provider's tool events, so a source's ``grounded`` can be measured
    #: (design 11 section 6). False: the seat's tools are out of sight, ``grounded`` is null.
    sees_tools = False

    @abstractmethod
    def get_name(self) -> str:
        """Get Provider name"""

    @abstractmethod
    def call_agent(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ) -> AgentResult:
        """Call Agent

        Args:
            instruction: User instruction (contains task, context, etc.)
            system_prompt: System prompt (optional, for setting persona, etc.)
            work_dir: Working directory (optional, Agent can read/write files)

        Returns:
            AgentResult containing final result and trajectory
        """

    @abstractmethod
    def is_available(self) -> bool:
        """Check if Provider is available"""

    def readiness(self) -> Tuple[bool, str]:
        """Return (ready, reason). CLI providers override this with a real probe."""
        if self.is_available():
            return True, "ready"
        return False, f"{self.get_name()} is not available"

    def stop(self) -> None:
        """Interrupt an in-flight call_agent (no-op by default).

        Hosts call this from stop buttons and signal handlers; providers
        that run subprocesses override it to kill the process tree.
        """

    def cleanup(self) -> None:
        """Release resources (subprocess handles, scratch dirs).

        Called once when the debate ends or the host shuts down. Default:
        just stop an in-flight call.
        """
        self.stop()

    def get_available_tools(self) -> List[str]:
        """Get available tools list (optional)"""
        return []

    def supports_web_research(self) -> bool:
        """Whether this provider invocation has an explicitly enabled web search tool."""
        return False


def validate_agent_result(result: AgentResult) -> Optional[str]:
    """Return why ``result`` violates the AgentResult contract, or None.

    Contract: success carries a non-empty result string and no error;
    failure carries an error message. Any provider — shipped or custom —
    passes through here before its output reaches a debate speech.
    """
    if result.success:
        if not isinstance(result.result, str) or not result.result.strip():
            return "success must carry a non-empty result string"
        if result.error is not None:
            return "success must not set error"
    elif not result.error:
        return "failure must set error"
    return None


def enforce_agent_result_contract(result: AgentResult, context: str = "") -> AgentResult:
    """Validate a provider result; log and degrade violations, never raise.

    A provider that breaks the contract (success with an empty result,
    failure with no error) must not crash the debate: the result becomes a
    failure the speech path already knows how to handle (the circuit breaker
    counts it like any failed speech). Plan M5.4.
    """
    violation = validate_agent_result(result)
    if violation is None:
        return result
    # Keep context for caller compatibility, but never echo identifiers into
    # logs: provider contexts commonly contain user-configured agent names.
    print_warning(
        f"Provider broke the AgentResult contract ({violation}); "
        "degrading this speech to a failure"
    )
    return AgentResult(
        success=False,
        result="",
        trajectory=[],
        metadata={},
        error=f"AgentResult contract violation: {violation}",
    )

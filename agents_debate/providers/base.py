"""Agent Provider Abstract Interface

Define unified Provider interface, supporting different Agent systems (Claude Code, Codex, etc.).
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class AgentResult:
    """Agent Execution Result"""
    success: bool                          # Whether successful
    result: str                            # Final output (for debate speech)
    trajectory: List[Dict]                 # Complete execution trajectory (optional, for debugging)
    metadata: Dict[str, Any]               # Metadata
    error: Optional[str] = None            # Error message (if failed)

    # Execution statistics
    duration_ms: int = 0                   # Execution duration (milliseconds)
    num_turns: int = 0                     # Conversation rounds
    cost_usd: float = 0.0                   # Cost (USD)
    session_id: Optional[str] = None        # Session ID


class AgentProvider(ABC):
    """Agent Provider Abstract Interface

    All Agent systems (Claude Code, Codex, etc.) need to implement this interface.
    """

    @abstractmethod
    def get_name(self) -> str:
        """Get Provider name"""
        pass

    @abstractmethod
    def call_agent(
        self,
        instruction: str,
        system_prompt: Optional[str] = None,
        work_dir: Optional[str] = None
    ) -> AgentResult:
        """Call Agent

        Args:
            instruction: User instruction (contains task, context, etc.)
            system_prompt: System prompt (optional, for setting persona, etc.)
            work_dir: Working directory (optional, Agent can read/write files)

        Returns:
            AgentResult containing final result and trajectory
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if Provider is available"""
        pass

    def get_available_tools(self) -> List[str]:
        """Get available tools list (optional)"""
        return []

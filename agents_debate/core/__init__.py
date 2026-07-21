"""Core data structures and configuration"""

from agents_debate.core.state import DebateState, DebateMessage, DebateStage, AgentStance
from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig

__all__ = [
    "DebateState",
    "DebateMessage",
    "DebateStage",
    "AgentStance",
    "DebateConfig",
    "AgentConfig",
    "TerminationConfig",
]

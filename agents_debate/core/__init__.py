"""Core data structures and configuration"""

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    TerminationConfig,
)
from agents_debate.core.state import (
    AgentStance,
    DebateMessage,
    DebateStage,
    DebateState,
    Resource,
    ResourceType,
)

__all__ = [
    "AgentConfig",
    "AgentStance",
    "DebateConfig",
    "DebateMessage",
    "DebateStage",
    "DebateState",
    "Resource",
    "ResourceType",
    "TerminationConfig",
]

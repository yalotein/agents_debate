"""agents_debate - Multi-Agent Debate Platform

A LangGraph-based multi-agent debate system.
"""

__version__ = "0.1.0"
__author__ = "xiaozhou"

from agents_debate.core.config import (
    AgentConfig,
    DebateConfig,
    FlowControlConfig,
    MemoryConfig,
    TerminationConfig,
)
from agents_debate.core.state import DebateMessage, DebateStage, DebateState
from agents_debate.orchestrator import DebateOrchestrator

__all__ = [
    "AgentConfig",
    "DebateConfig",
    "DebateMessage",
    "DebateOrchestrator",
    "DebateStage",
    "DebateState",
    "FlowControlConfig",
    "MemoryConfig",
    "TerminationConfig",
]

"""agents_debate - Multi-Agent Debate Platform

A LangGraph-based multi-agent debate system.
"""

__version__ = "0.1.0"
__author__ = "xiaozhou"

from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.core.state import DebateState, DebateMessage, DebateStage
from agents_debate.core.config import DebateConfig, AgentConfig

__all__ = [
    "DebateOrchestrator",
    "DebateState",
    "DebateMessage",
    "DebateStage",
    "DebateConfig",
    "AgentConfig",
]

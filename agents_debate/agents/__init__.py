"""Agent implementations

Debaters run on an agent CLI (Claude Code or Codex) through ProviderAgent; a person takes a
seat through the runner's offered turns (``providers/offered.py``).
"""

from agents_debate.agents.base import BaseAgent
from agents_debate.agents.provider_agent import ProviderAgent, create_provider_agent

__all__ = [
    "BaseAgent",
    "ProviderAgent",
    "create_provider_agent",
]

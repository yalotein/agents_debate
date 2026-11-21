"""Agent implementations

Debaters run on an agent CLI (Claude Code or Codex) through ProviderAgent;
HumanAgent lets a person take a seat.
"""

from agents_debate.agents.base import BaseAgent
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.agents.provider_agent import ProviderAgent, create_provider_agent

__all__ = [
    "BaseAgent",
    "HumanAgent",
    "ProviderAgent",
    "create_provider_agent",
]

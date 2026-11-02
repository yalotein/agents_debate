"""Agent implementations

Provides multiple agent systems:
1. Legacy: Stance-based agents (DebateAgent) - Backward compatible
2. New: Persona-based agents (PersonaAgent)
3. Provider version: Uses the implemented Claude Code provider; Codex remains reserved
"""

from agents_debate.agents.base import BaseAgent
from agents_debate.agents.debate_agent import DebateAgent
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.agents.persona_agent import PersonaAgent
from agents_debate.agents.provider_agent import ProviderAgent, create_provider_agent

__all__ = [
    "BaseAgent",
    "DebateAgent",
    "HumanAgent",
    "PersonaAgent",
    "ProviderAgent",
    "create_provider_agent",
]

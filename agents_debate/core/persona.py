"""Persona System

Debate configuration based on user-defined personas.
All participants are configured by the user with no preset factions.
"""

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class AgentType(str, Enum):
    """Participant kind. ``create_initial_state_v2`` reads it as ``agent_type``."""

    AI = "ai"
    HUMAN = "human"


class PersonaConfig(BaseModel):
    """Persona Configuration

    Define participant's identity, background, values, etc.
    All fields are optional with sensible defaults.
    """

    name: str = Field(default="", description="Participant name (empty for auto-generated)")
    persona: str = Field(default="辩论参与者", description="Persona description")
    agent_type: AgentType = Field(default=AgentType.AI, description="AI or human participant")

    # Optional detailed dimensions
    background: Optional[str] = Field(
        default=None, description="Background: profession, experience, expertise, etc."
    )
    values: Optional[str] = Field(default=None, description="Values: core beliefs, priorities")
    perspective: Optional[str] = Field(
        default=None, description="Perspective: angle of viewing issues, focus areas"
    )

    # AI-specific configuration
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Generation temperature: affects speaking style diversity",
    )
    system_prompt: Optional[str] = Field(
        default=None, description="Custom system prompt (overrides default persona-driven)"
    )

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def get_full_persona(self) -> str:
        """Get complete persona description"""
        parts = []

        if self.background:
            parts.append(f"Background: {self.background}")
        if self.values:
            parts.append(f"Values: {self.values}")
        if self.perspective:
            parts.append(f"Perspective: {self.perspective}")

        if parts:
            return f"{self.persona}\n" + "\n".join(parts)
        return self.persona


class DebateConfigV2(BaseModel):
    """New Debate Configuration - Persona-based"""

    # Core configuration
    topic: str = Field(description="Debate topic")
    description: Optional[str] = Field(
        default=None,
        description="Human decision brief: decision goal, context, constraints, priorities, and requested output",
    )

    # Participant configuration
    participants: List[PersonaConfig] = Field(
        default_factory=list, description="Participant list (persona-based, no preset stance)"
    )

    # Debate flow configuration
    max_rounds: int = Field(default=5, ge=1, le=20, description="Maximum debate rounds")
    max_messages_per_round: int = Field(
        default=10, ge=1, description="Maximum messages per round before moving to next round"
    )

    # Other configuration
    ai_provider: str = Field(default="openrouter", description="AI Provider")
    model: str = Field(default="anthropic/claude-3-5-sonnet:beta", description="Model to use")
    api_key: Optional[str] = Field(default=None, description="API key")

    timeout: int = Field(default=300, ge=30, description="Single round timeout (seconds)")
    verbose: bool = Field(default=True, description="Whether to output detailed logs")

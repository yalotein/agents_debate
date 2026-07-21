"""Persona System

Debate configuration based on personas, replacing the original fixed stance system.
Participants only have identities and viewpoints, no preset factions.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class AgentType(str, Enum):
    """Agent Type"""
    AI = "ai"                    # AI Agent
    HUMAN = "human"              # Human Participant


class PersonaConfig(BaseModel):
    """Persona Configuration

    Define participant's identity, background, values, etc., allowing viewpoints to form naturally.
    """
    name: str = Field(description="Participant name")
    agent_type: AgentType = Field(
        default=AgentType.AI,
        description="Participant type"
    )
    persona: str = Field(
        description="Persona description: identity, background, values, concerns, etc."
    )

    # Optional detailed dimensions
    background: Optional[str] = Field(
        default=None,
        description="Background: profession, experience, expertise, etc."
    )
    values: Optional[str] = Field(
        default=None,
        description="Values: core beliefs, priorities"
    )
    perspective: Optional[str] = Field(
        default=None,
        description="Perspective: angle of viewing issues, focus areas"
    )

    # AI-specific configuration
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Generation temperature: affects speaking style diversity"
    )
    system_prompt: Optional[str] = Field(
        default=None,
        description="Custom system prompt (overrides default persona-driven)"
    )

    class Config:
        arbitrary_types_allowed = True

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
        description="Detailed topic description/background information"
    )

    # Participant configuration
    participants: List[PersonaConfig] = Field(
        default_factory=list,
        description="Participant list (persona-based, no preset stance)"
    )

    # Debate flow configuration
    max_rounds: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum debate rounds"
    )
    max_messages_per_round: int = Field(
        default=10,
        ge=1,
        description="Maximum messages per round before moving to next round"
    )

    # Other configuration
    ai_provider: str = Field(
        default="openrouter",
        description="AI Provider"
    )
    model: str = Field(
        default="anthropic/claude-3-5-sonnet:beta",
        description="Model to use"
    )
    api_key: Optional[str] = Field(
        default=None,
        description="API key"
    )

    timeout: int = Field(
        default=300,
        ge=30,
        description="Single round timeout (seconds)"
    )
    verbose: bool = Field(
        default=True,
        description="Whether to output detailed logs"
    )


# Preset persona templates
PRESET_PERSONAS = {
    "economist": {
        "name": "Economist",
        "persona": "A senior economist",
        "background": "Researches macroeconomics and market mechanisms",
        "values": "Values efficiency, growth, free markets",
        "perspective": "Analyzes issues from cost-benefit and incentive perspectives"
    },
    "environmentalist": {
        "name": "Environmentalist",
        "persona": "An environmental activist",
        "background": "Long-term concern for climate change and sustainable development",
        "values": "Values ecological protection, intergenerational equity, sustainable development",
        "perspective": "Analyzes issues from environmental impact and long-term consequences"
    },
    "entrepreneur": {
        "name": "Entrepreneur",
        "persona": "A tech company founder",
        "background": "Founded multiple startups, familiar with business operations",
        "values": "Values innovation, competition, freedom, entrepreneurship",
        "perspective": "Analyzes from business feasibility, incentive effects, economic impact"
    },
    "philosopher": {
        "name": "Philosopher",
        "persona": "A scholar of ethics and political philosophy",
        "background": "Focuses on justice, rights, moral theory",
        "values": "Values fairness, dignity, human rights",
        "perspective": "Analyzes from ethical principles, justice, value conflicts"
    },
    "worker_rep": {
        "name": "Labor Representative",
        "persona": "A union representative",
        "background": "Represents workers in negotiations with management",
        "values": "Values worker rights, work-life balance, fair compensation",
        "perspective": "Analyzes from worker interests, working conditions"
    },
    "technologist": {
        "name": "Technology Expert",
        "persona": "A technology architect",
        "background": "Years of software development and system design experience",
        "values": "Values innovation, practicality, technical feasibility",
        "perspective": "Analyzes from technical implementation, efficiency, scalability"
    },
    "legal_expert": {
        "name": "Legal Scholar",
        "persona": "A law professor",
        "background": "Researches constitutional and administrative law",
        "values": "Values rule of law, procedural justice, rights protection",
        "perspective": "Analyzes from legality, rights boundaries, legal consequences"
    },
    "sociologist": {
        "name": "Sociologist",
        "persona": "A social researcher",
        "background": "Studies social change and group behavior",
        "values": "Values social fairness, group welfare, social stability",
        "perspective": "Analyzes from social impact, group relations, cultural change"
    }
}


def create_persona_from_preset(preset_name: str, custom_name: Optional[str] = None) -> PersonaConfig:
    """Create persona configuration from preset"""
    if preset_name not in PRESET_PERSONAS:
        available = ", ".join(PRESET_PERSONAS.keys())
        raise ValueError(f"Unknown preset: {preset_name}. Available: {available}")

    preset = PRESET_PERSONAS[preset_name].copy()
    if custom_name:
        preset["name"] = custom_name

    return PersonaConfig(**preset)


def get_available_presets() -> Dict[str, str]:
    """Get all available presets and their descriptions"""
    return {
        key: value["persona"]
        for key, value in PRESET_PERSONAS.items()
    }

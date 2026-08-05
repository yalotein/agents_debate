"""Debate configuration management

Defines various configuration options for debates.

Provides two configuration systems:
1. Legacy: Stance-based configuration (AgentConfig + DebateConfig) - Backward compatible
2. New: Persona-based configuration (PersonaConfig + DebateConfigV2) - Recommended
"""

from typing import Literal, Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

# New persona configuration system
from agents_debate.core.persona import (
    PersonaConfig,
    DebateConfigV2,
    AgentType,
    PRESET_PERSONAS,
    create_persona_from_preset,
    get_available_presets
)


class AIProvider(str, Enum):
    """AI Provider type"""
    OPENROUTER = "openrouter"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    MINIMAX = "minimax"


class TerminationCondition(str, Enum):
    """Termination condition type"""
    CONSENSUS = "consensus"              # Consensus reached
    MAX_ROUNDS = "max_rounds"            # Maximum rounds reached
    CONVERGENCE = "convergence"          # Viewpoint convergence
    EXPLICIT = "explicit"                # Explicit termination


class TerminationConfig(BaseModel):
    """Termination condition configuration"""
    max_rounds: int = Field(default=5, ge=1, le=20, description="Maximum debate rounds")
    consensus_threshold: float = Field(
        default=0.8, ge=0.0, le=1.0,
        description="Consensus threshold (0-1), above this value indicates consensus reached"
    )
    convergence_threshold: float = Field(
        default=0.85, ge=0.0, le=1.0,
        description="Convergence threshold (0-1), above this value indicates viewpoints have converged"
    )
    idle_rounds: int = Field(
        default=2, ge=1, le=5,
        description="Terminate after this many consecutive rounds with no new viewpoints"
    )
    enable_early_termination: bool = Field(
        default=True,
        description="Allow early termination (when consensus or convergence is reached)"
    )


class AgentConfig(BaseModel):
    """Single agent configuration"""
    name: str = Field(description="Agent name")
    stance: Literal["support", "oppose", "neutral"] = Field(
        default="neutral",
        description="Stance: support(support), oppose(oppose), neutral(neutral)"
    )
    role: str = Field(default="Participant", description="Role description")
    is_human: bool = Field(
        default=False,
        description="Whether this is a human participant (human inputs statements interactively)"
    )
    system_prompt: Optional[str] = Field(
        default=None,
        description="Custom system prompt (overrides default)"
    )
    temperature: float = Field(
        default=0.7, ge=0.0, le=1.0,
        description="Generation temperature"
    )
    model: Optional[str] = Field(
        default=None,
        description="Specify the model to use (overrides global configuration)"
    )


class MemoryConfig(BaseModel):
    """agents_memory configuration"""
    enabled: bool = Field(default=False, description="Enable shared memory")
    dsn: Optional[str] = Field(default=None, description="Database connection string")
    api_key: Optional[str] = Field(default=None, description="API key")
    tenant: str = Field(default="default", description="Tenant name")
    user: str = Field(default="debate_system", description="Username")
    auto_store: bool = Field(
        default=True,
        description="Automatically store important arguments"
    )


class WorkspaceConfig(BaseModel):
    """Workspace configuration for pre-debate background information"""
    background_docs: List[str] = Field(
        default_factory=list,
        description="Background documents/text for context"
    )
    reference_links: List[str] = Field(
        default_factory=list,
        description="Reference links/URLs"
    )
    initial_facts: List[str] = Field(
        default_factory=list,
        description="Initial facts or data points"
    )


class DebateConfig(BaseModel):
    """Complete debate configuration"""
    # Core configuration
    topic: str = Field(description="Debate topic")
    description: Optional[str] = Field(
        default=None,
        description="Detailed topic description"
    )

    # Agent configuration
    agents: List[AgentConfig] = Field(
        default_factory=list,
        description="List of agents participating in the debate"
    )

    # Termination conditions
    termination: TerminationConfig = Field(
        default_factory=TerminationConfig,
        description="Termination condition configuration"
    )

    # AI Provider configuration
    ai_provider: AIProvider = Field(
        default=AIProvider.OPENROUTER,
        description="AI Provider"
    )
    model: str = Field(
        default="anthropic/claude-3-5-sonnet:beta",
        description="Model to use"
    )
    api_key: Optional[str] = Field(
        default=None,
        description="API key (environment variables take priority)"
    )

    # Shared memory configuration
    memory: MemoryConfig = Field(
        default_factory=MemoryConfig,
        description="Shared memory configuration"
    )

    # Workspace configuration
    workspace: Optional[WorkspaceConfig] = Field(
        default=None,
        description="Pre-debate background information and context"
    )

    # Speaker order configuration
    shuffle_speakers: bool = Field(
        default=False,
        description="Randomize speaker order each round (reduces order bias)"
    )
    shuffle_seed: Optional[int] = Field(
        default=None,
        description="Random seed for reproducibility (None = use timestamp for true random)"
    )

    # Other configuration
    timeout: int = Field(
        default=300,
        ge=30,
        description="Single round timeout (seconds)"
    )
    verbose: bool = Field(
        default=True,
        description="Output detailed logs"
    )

    class Config:
        arbitrary_types_allowed = True


def create_default_config(topic: str, agent_names: List[str]) -> DebateConfig:
    """Create default configuration

    Args:
        topic: Debate topic
        agent_names: List of agent names (stances will be automatically assigned)
    """
    agents = []
    n = len(agent_names)

    for i, name in enumerate(agent_names):
        # Automatically assign stances: first supports, last opposes, others neutral
        if i == 0:
            stance = "support"
        elif i == n - 1:
            stance = "oppose"
        else:
            stance = "neutral"

        agents.append(AgentConfig(
            name=name,
            stance=stance,
            role=f"{stance} expert"
        ))

    return DebateConfig(
        topic=topic,
        agents=agents
    )

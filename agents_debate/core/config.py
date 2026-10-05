"""Debate configuration management

Defines various configuration options for debates.

Configuration system:
- Stance-based configuration (AgentConfig + DebateConfig)
- All participants are user-configurable with sensible defaults
"""

from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class AIProvider(str, Enum):
    """AI Provider type"""

    OPENROUTER = "openrouter"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    MINIMAX = "minimax"


class TerminationCondition(str, Enum):
    """Termination condition type"""

    CONSENSUS = "consensus"  # Consensus reached
    MAX_ROUNDS = "max_rounds"  # Maximum rounds reached
    CONVERGENCE = "convergence"  # Viewpoint convergence
    EXPLICIT = "explicit"  # Explicit termination


class TerminationConfig(BaseModel):
    """Termination condition configuration"""

    max_rounds: int = Field(default=5, ge=1, le=20, description="Maximum debate rounds")
    consensus_threshold: float = Field(
        default=0.8,
        ge=0.0,
        le=1.0,
        description="Consensus threshold (0-1), above this value indicates consensus reached",
    )
    convergence_threshold: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Convergence threshold (0-1), above this value indicates viewpoints have converged",
    )
    idle_rounds: int = Field(
        default=2,
        ge=1,
        le=5,
        description="Terminate after this many consecutive rounds with no new viewpoints",
    )
    enable_early_termination: bool = Field(
        default=True,
        description="Allow early termination (when consensus or convergence is reached)",
    )


class AgentConfig(BaseModel):
    """Single agent configuration

    All fields have sensible defaults - can be instantiated empty.
    """

    name: str = Field(
        default="", description="Agent name (empty for auto-generated Agent_1, Agent_2...)"
    )
    stance: Literal["support", "oppose", "neutral"] = Field(
        default="neutral", description="Stance: support, oppose, neutral (default: neutral)"
    )
    role: str = Field(
        default="辩论参与者", description="Role description (default: generic participant)"
    )
    is_human: bool = Field(
        default=False,
        description="Whether this is a human participant (human inputs statements interactively)",
    )
    system_prompt: Optional[str] = Field(
        default=None, description="Custom system prompt (overrides default)"
    )
    temperature: float = Field(default=0.7, ge=0.0, le=1.0, description="Generation temperature")
    model: Optional[str] = Field(
        default=None, description="Specify the model to use (overrides global configuration)"
    )


class MemoryConfig(BaseModel):
    """agents_memory configuration"""

    enabled: bool = Field(default=False, description="Enable shared memory")
    dsn: Optional[str] = Field(default=None, description="Database connection string")
    api_key: Optional[str] = Field(default=None, description="API key")
    tenant: str = Field(default="agents_debate", description="Tenant name")
    user: str = Field(default="debate_system", description="Username")
    auto_store: bool = Field(default=True, description="Automatically store important arguments")


class FlowControlConfig(BaseModel):
    """LLM used for debate flow control (early-stop judgment + final summary).

    Debate participants are ProviderAgents (Claude Code CLI) and never use
    this. A separate lightweight LLM call judges whether the debate has
    converged (early termination) and writes the final conclusion. When no
    key is configured, everything falls back to the built-in heuristics.
    """

    provider: str = Field(
        default="openrouter",
        description="LLM provider: openrouter | anthropic | openai | minimax",
    )
    model: Optional[str] = Field(default=None, description="Model name (provider-specific)")
    api_key: Optional[str] = Field(default=None, description="API key (env var takes priority)")


class WorkspaceConfig(BaseModel):
    """Workspace configuration for pre-debate background information"""

    background_docs: List[str] = Field(
        default_factory=list, description="Background documents/text for context"
    )
    reference_links: List[str] = Field(default_factory=list, description="Reference links/URLs")
    initial_facts: List[str] = Field(
        default_factory=list, description="Initial facts or data points"
    )


class DebateConfig(BaseModel):
    """Complete debate configuration"""

    # Core configuration
    topic: str = Field(description="Debate topic")
    description: Optional[str] = Field(default=None, description="Detailed topic description")

    # Agent configuration
    agents: List[AgentConfig] = Field(
        default_factory=list, description="List of agents participating in the debate"
    )

    # Termination conditions
    termination: TerminationConfig = Field(
        default_factory=TerminationConfig, description="Termination condition configuration"
    )

    # AI Provider configuration
    ai_provider: AIProvider = Field(default=AIProvider.OPENROUTER, description="AI Provider")
    model: str = Field(default="anthropic/claude-3-5-sonnet:beta", description="Model to use")
    api_key: Optional[str] = Field(
        default=None, description="API key (environment variables take priority)"
    )
    provider_config: Optional[dict] = Field(
        default=None,
        description="Provider Agent configuration (e.g. {'model': 'sonnet', 'timeout': 300, 'allowed_tools': [...]})",
    )

    # Shared memory configuration
    memory: MemoryConfig = Field(
        default_factory=MemoryConfig, description="Shared memory configuration"
    )

    # Flow-control LLM configuration (early-stop judgment + final summary)
    flow_control: Optional[FlowControlConfig] = Field(
        default=None,
        description="Optional LLM for termination judgment and conclusion; "
        "None = heuristics only",
    )

    # Workspace configuration
    workspace: Optional[WorkspaceConfig] = Field(
        default=None, description="Pre-debate background information and context"
    )

    # Speaker order configuration
    shuffle_speakers: bool = Field(
        default=False, description="Randomize speaker order each round (reduces order bias)"
    )
    shuffle_seed: Optional[int] = Field(
        default=None,
        description="Random seed for reproducibility (None = use timestamp for true random)",
    )

    # Other configuration
    enable_research: bool = Field(
        default=True,
        description="Let agents research before speaking (web tools for ProviderAgent, "
        "a research prompt for DebateAgent)",
    )
    timeout: int = Field(default=300, ge=30, description="Single round timeout (seconds)")
    verbose: bool = Field(default=True, description="Output detailed logs")

    model_config = ConfigDict(arbitrary_types_allowed=True)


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

        agents.append(AgentConfig(name=name, stance=stance, role=f"{stance} expert"))

    return DebateConfig(topic=topic, agents=agents)

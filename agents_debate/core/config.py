"""Debate configuration management

Defines various configuration options for debates.

Configuration system:
- Stance-based configuration (AgentConfig + DebateConfig)
- All participants are user-configurable with sensible defaults
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agents_debate.i18n import resolve_debate_language, tr

#: The limits the engine, the debate service and the web form share (I-061), named once here: the
#: service's request bounds are read from them, and the web form's from the service's schema.
#: Debater seats: 2 to 8 (design 10 section 6, design 11 section 5); the judge is not counted.
MAX_AGENTS = 8
MAX_TOPIC_CHARS = 2_000
MAX_BRIEF_CHARS = 20_000  # the decision brief (design 10 section 4)
MAX_ROLE_CHARS = 3_000
#: Speaker names the engine writes its own transcript lines under, in the case they are compared
#: in: the room's notes (Human), its notices (System, Moderator) and the verdict (Judge). An agent
#: may not take one, or those lines are read as the agent's speeches and its turns are passed
#: over (ADENG-6).
ENGINE_LINE_NAMES = ("human", "system", "moderator", "judge")


class TerminationConfig(BaseModel):
    """Termination condition configuration.

    The word-overlap early stop is gone (decision B16). The early stop reads
    claim-ledger facts only and never fires on an empty ledger (design 11
    section 5): it skips to the closing round, and the judge still runs.
    """

    model_config = ConfigDict(extra="forbid")

    max_rounds: int = Field(default=5, ge=1, le=20, description="Maximum debate rounds")
    early_stop: bool = Field(
        default=True, description="Skip to the closing round once the claim ledger settles"
    )


class AgentConfig(BaseModel):
    """Single agent configuration

    All fields have sensible defaults - can be instantiated empty.
    Unknown fields are an error, so a misspelt setting never runs silently.
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        default="",
        max_length=80,
        description="Agent name (empty for auto-generated Agent_1, Agent_2...)",
    )
    stance: Literal["support", "oppose", "neutral"] = Field(
        default="neutral", description="Stance: support, oppose, neutral (default: neutral)"
    )
    role: str = Field(
        default="",
        max_length=MAX_ROLE_CHARS,
        description="Role description (empty: the debate language's generic participant)",
    )
    system_prompt: Optional[str] = Field(
        default=None,
        max_length=12_000,
        description="Custom system prompt (overrides the generated default)",
    )
    system_rules: Optional[str] = Field(
        default=None,
        max_length=12_000,
        description="Per-agent fixed system rules; defaults to the shared built-in rule text",
    )
    provider: Optional[Literal["claude_code", "codex", "connected", "human", "a2a"]] = Field(
        default=None,
        description="Agent CLI for this seat; None uses the debate's provider. connected and"
        " human seats are answered through turns.submit, a2a seats by a remote A2A server; all"
        " three run only in the runner",
    )
    model: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Model for this seat's CLI (overrides provider_config['model'])",
    )


class WorkspaceConfig(BaseModel):
    """Workspace configuration for pre-debate background information"""

    model_config = ConfigDict(extra="forbid")

    background_docs: List[str] = Field(
        default_factory=list,
        max_length=20,
        description="Background documents/text for context",
    )
    reference_links: List[str] = Field(
        default_factory=list, max_length=50, description="Reference links/URLs"
    )
    initial_facts: List[str] = Field(
        default_factory=list, max_length=50, description="Initial facts or data points"
    )

    @field_validator("background_docs")
    @classmethod
    def validate_background_doc_sizes(cls, values: List[str]) -> List[str]:
        if any(len(value) > 40_000 for value in values):
            raise ValueError("each background document must be at most 40000 characters")
        return values

    @field_validator("reference_links")
    @classmethod
    def validate_reference_link_sizes(cls, values: List[str]) -> List[str]:
        if any(len(value) > 2_048 for value in values):
            raise ValueError("each reference link must be at most 2048 characters")
        return values

    @field_validator("initial_facts")
    @classmethod
    def validate_initial_fact_sizes(cls, values: List[str]) -> List[str]:
        if any(len(value) > 4_000 for value in values):
            raise ValueError("each initial fact must be at most 4000 characters")
        return values


class DebateConfig(BaseModel):
    """Complete debate configuration"""

    # Core configuration
    topic: str = Field(max_length=MAX_TOPIC_CHARS, description="Debate topic")
    description: Optional[str] = Field(
        default=None,
        max_length=MAX_BRIEF_CHARS,
        description="Human decision brief: decision goal, context, constraints, priorities, and requested output",
    )

    language: Optional[Literal["en", "zh"]] = Field(
        default=None,
        description="Debate language; left out it is settled from the topic (Han character: zh)",
    )

    # Agent configuration
    agents: List[AgentConfig] = Field(
        default_factory=list, description="List of agents participating in the debate"
    )

    # Termination conditions
    termination: TerminationConfig = Field(
        default_factory=TerminationConfig, description="Termination condition configuration"
    )

    # Agent CLI configuration
    provider_config: Optional[dict] = Field(
        default=None,
        description="Debate CLI settings: only model, web_search and timeout (e.g. {'model': 'sonnet', 'timeout': 300})",
    )

    # Workspace configuration
    workspace: Optional[WorkspaceConfig] = Field(
        default=None, description="Pre-debate background information and context"
    )

    # Other configuration
    timeout: int = Field(default=300, ge=30, le=600, description="Single round timeout (seconds)")
    verbose: bool = Field(default=True, description="Output detailed logs")

    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid")

    @model_validator(mode="after")
    def validate_debate_identity(self) -> "DebateConfig":
        """Normalize required identity fields before orchestration uses them as keys."""
        self.topic = self.topic.strip()
        if not self.topic:
            raise ValueError("topic must not be empty")

        if len(self.agents) > MAX_AGENTS:
            raise ValueError(f"agents must contain at most {MAX_AGENTS} participants")

        # Settled once, here: the reply and the stored state carry en or zh.
        self.language = resolve_debate_language(self.language, self.topic)
        for index, agent in enumerate(self.agents, start=1):
            agent.name = agent.name.strip() or f"Agent_{index}"
            if not agent.role.strip():
                agent.role = tr("prompt.default_role", self.language)

        normalized_names = [agent.name.casefold() for agent in self.agents]
        if len(normalized_names) != len(set(normalized_names)):
            raise ValueError("agent names must be unique (case-insensitive)")
        for name in normalized_names:
            if name in ENGINE_LINE_NAMES:
                raise ValueError(
                    f"agent name {name!r} is one the engine writes its own lines under"
                )
        return self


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
            stance: Literal["support", "oppose", "neutral"] = "support"
        elif i == n - 1:
            stance = "oppose"
        else:
            stance = "neutral"

        agents.append(AgentConfig(name=name, stance=stance, role=f"{stance} expert"))

    return DebateConfig(topic=topic, agents=agents)

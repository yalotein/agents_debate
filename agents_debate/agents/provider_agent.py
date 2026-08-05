"""Provider-based Agent

Generate statements using Provider Agent like Claude Code / Codex.
"""

from typing import Optional, Tuple, List
from agents_debate.agents.base import BaseAgent
from agents_debate.core.state import (
    DebateState, get_debate_history, Resource,
    extract_resources_from_text
)
from agents_debate.providers.base import AgentProvider
from agents_debate.providers import create_provider


class ProviderAgent(BaseAgent):
    """Agent using Provider

    Generate statements through Provider Agent like Claude Code or Codex,
    rather than simple LLM calls.
    """

    def __init__(
        self,
        name: str,
        persona: str,
        provider: AgentProvider,
        background: Optional[str] = None,
        values: Optional[str] = None,
        perspective: Optional[str] = None
    ):
        """Initialize Provider Agent

        Args:
            name: Participant name
            persona: Persona description
            provider: Agent Provider instance
            background: Background description
            values: Values description
            perspective: Perspective description
        """
        # Save basic information
        self.name = name
        self.persona = persona
        self.background = background
        self.values = values
        self.perspective = perspective
        self.provider = provider

        # Build full persona
        self.full_persona = self._build_full_persona()

        # For compatibility with BaseAgent, set some placeholder values
        super().__init__(
            name=name,
            stance="neutral",  # Placeholder
            role=persona,      # Placeholder
            llm_client=None,   # Not used
            temperature=0.0
        )

    def _build_full_persona(self) -> str:
        """Build full persona description"""
        parts = [self.persona]

        if self.background:
            parts.append(f"Background: {self.background}")
        if self.values:
            parts.append(f"Values: {self.values}")
        if self.perspective:
            parts.append(f"Perspective: {self.perspective}")

        return "\n".join(parts)

    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None
    ) -> Tuple[str, List[Resource]]:
        """Generate response - through Provider Agent

        Args:
            state: Debate state
            memory_context: Optional memory context (not used for provider agents)

        Returns:
            Tuple of (response_text, resources_list)
        """
        topic = state["topic"]
        description = state.get("description", "")
        current_round = state["current_round"]
        history = get_debate_history(state, max_messages=10)

        # Build instruction
        instruction = self._build_instruction(
            topic, description, history, current_round
        )

        # Build system prompt (for setting persona)
        system_prompt = self._build_system_prompt()

        # Call Provider
        result = self.provider.call_agent(
            instruction=instruction,
            system_prompt=system_prompt
        )

        if not result.success:
            return f"({self.name} failed to speak: {result.error})", []

        response = result.result

        # Extract resources
        resources = extract_resources_from_text(response)

        return response, resources

    def _build_instruction(
        self,
        topic: str,
        description: str,
        history: str,
        current_round: int
    ) -> str:
        """Build instruction to send to Agent"""
        instruction = f"""## Debate Topic
{topic}

{description}

## Recent Discussion History
{history or "(No discussion records yet, this is your first statement)"}

## Current Status
This is round {current_round} of the discussion

Please express your views on this topic based on your persona. You can use any available tools to support your arguments.

Please output your statement directly, length 150-300 words.
"""
        return instruction

    def _build_system_prompt(self) -> str:
        """Build system prompt (for reinforcing persona)"""
        return f"""You are {self.name}.

{self.full_persona}

[IMPORTANT] Please always maintain the above identity setting.
Each of your viewpoints should be from the perspective of {self.name}.
"""

    def get_description(self) -> str:
        """Get participant description"""
        return f"{self.name} ({self.persona})"

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "persona": self.persona,
            "background": self.background,
            "values": self.values,
            "perspective": self.perspective,
            "full_persona": self.full_persona,
            "provider": self.provider.get_name(),
            "is_human": False
        }


def create_provider_agent(
    name: str,
    persona: str,
    provider_type: str = "claude_code",
    provider_config: Optional[dict] = None,
    **persona_kwargs
) -> ProviderAgent:
    """Convenience function to create Provider Agent

    Args:
        name: Participant name
        persona: Persona description
        provider_type: Provider type ("claude_code" or "codex")
        provider_config: Provider configuration
        **persona_kwargs: Persona parameters (background, values, perspective)

    Returns:
        ProviderAgent instance
    """
    # Create Provider
    if provider_config is None:
        provider_config = {}
    provider = create_provider(provider_type, **provider_config)

    # Create Agent
    return ProviderAgent(
        name=name,
        persona=persona,
        provider=provider,
        **persona_kwargs
    )

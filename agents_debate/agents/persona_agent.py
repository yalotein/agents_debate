"""Persona-based Debate Agent

AI participant driven by persona rather than stance.
"""

from typing import List, Optional, Tuple

from agents_debate.agents.base import BaseAgent
from agents_debate.core.state import (
    DebateState,
    Resource,
    extract_resources_from_text,
    get_debate_history,
)
from agents_debate.prompts.persona_prompts import (
    get_persona_system_prompt,
    get_speaking_prompt,
)
from agents_debate.utils.prompt_boundary import (
    decision_brief_block,
    external_input_block,
    mention_context_block,
    persona_context_block,
)


class PersonaAgent(BaseAgent):
    """Persona-based debate agent

    Does not preset fixed stance, but forms viewpoints naturally based on persona.
    """

    def __init__(
        self,
        name: str,
        persona: str,
        llm_client,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        background: Optional[str] = None,
        values: Optional[str] = None,
        perspective: Optional[str] = None,
    ):
        """Initialize persona agent

        Args:
            name: Participant name
            persona: Persona description
            llm_client: LLM client
            temperature: Generation temperature
            system_prompt: Custom system prompt (optional)
            background: Background description
            values: Values description
            perspective: Perspective description
        """
        # Build full persona
        full_persona = persona
        parts = []
        if background:
            parts.append(f"Background: {background}")
        if values:
            parts.append(f"Values: {values}")
        if perspective:
            parts.append(f"Perspective: {perspective}")
        if parts:
            full_persona = f"{persona}\n" + "\n".join(parts)

        # Call parent class initialization (stance set to neutral as placeholder)
        super().__init__(
            name=name,
            stance="neutral",  # Placeholder, not actually used
            role=full_persona,  # Use role to store persona
            llm_client=llm_client,
            temperature=temperature,
            system_prompt=system_prompt,
        )

        # Store original persona information
        self.persona = persona
        self.background = background
        self.values = values
        self.perspective = perspective
        self.full_persona = full_persona

        # Use persona system prompt (if no custom provided)
        if not self.system_prompt:
            self.system_prompt = get_persona_system_prompt(full_persona)

    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None,
        extra_context: Optional[str] = None,
    ) -> Tuple[str, List[Resource]]:
        """Generate response - based on persona rather than stance

        Returns:
            Tuple of (response_text, resources_list)
        """
        topic = state["topic"]
        description = state.get("description") or ""
        current_round = state["current_round"]
        history = get_debate_history(state, max_messages=10)

        # Get speaking count
        agent_state = state["agents"].get(self.name)
        speak_count = agent_state["speaks_count"] if agent_state else 0

        # Build speaking prompt
        prompt = get_speaking_prompt(
            topic=external_input_block(topic),
            persona=persona_context_block(self.full_persona),
            history=external_input_block(history),
            round=current_round,
            speak_count=speak_count,
            description=(
                decision_brief_block(description)
                if description
                else "(No decision brief supplied)"
            ),
        )
        if extra_context:
            prompt += "\n\n" + mention_context_block(extra_context)

        # Generate response
        if self.llm_client is None:
            raise RuntimeError("PersonaAgent requires an LLM client to generate a response")
        response = self.llm_client.generate(
            prompt=prompt, system_prompt=self.system_prompt, temperature=self.temperature
        )

        # Extract resources
        resources = extract_resources_from_text(response)

        return response.strip(), resources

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
            "temperature": self.temperature,
            "is_human": False,
        }

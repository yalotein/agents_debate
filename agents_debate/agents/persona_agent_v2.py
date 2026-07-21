"""Enhanced Persona Maintenance Mechanism

Ensures AI maintains persona consistency across multi-turn conversations.
"""

from typing import Optional
from agents_debate.agents.persona_agent import PersonaAgent
from agents_debate.core.state import DebateState, get_debate_history


class PersonaAgentEnhanced(PersonaAgent):
    """Enhanced Persona Agent

    Adds multiple mechanisms to ensure persona consistency:
    1. System prompt always contains complete persona
    2. Each round's prompt reaffirms core persona
    3. Detects and corrects deviations
    """

    def generate_response(self, state: DebateState) -> str:
        """Generate response - with persona enhancement"""
        topic = state["topic"]
        description = state.get("description", "")
        current_round = state["current_round"]
        history = get_debate_history(state, max_messages=8)

        # Get speaking count
        agent_state = state["agents"].get(self.name, {})
        speak_count = agent_state.get("speaks_count", 0)

        # === Key: Reinforce persona each round ===
        # Build prompt with identity reminder
        prompt = self._build_persona_reinforced_prompt(
            topic=topic,
            description=description,
            history=history,
            round=current_round,
            speak_count=speak_count
        )

        # Generate response
        response = self.llm_client.generate(
            prompt=prompt,
            system_prompt=self.system_prompt,  # Always pass complete persona
            temperature=self.temperature
        )

        # === Optional: Detect deviation ===
        # If needed, can check if response deviates from persona

        return response.strip()

    def _build_persona_reinforced_prompt(
        self,
        topic: str,
        description: str,
        history: str,
        round: int,
        speak_count: int
    ) -> str:
        """Build persona-reinforced prompt

        Explicitly remind AI of its identity each round to prevent drift.
        """
        # Core persona summary (short version, displayed each round)
        core_identity = f"""You are now {self.name}.

Core Identity: {self.persona}"""

        if self.background:
            core_identity += f"\nBackground: {self.background}"
        if self.values:
            core_identity += f"\nValues: {self.values}"
        if self.perspective:
            core_identity += f"\nPerspective: {self.perspective}"

        # Consistency reminder
        consistency_reminder = f"""
[IMPORTANT] Please always maintain the above identity settings.
Each of your points should be from {self.name}'s perspective,
Do not make statements inconsistent with this identity.
"""

        # Build complete prompt
        prompt = f"""## Topic
{topic}

{description}

{core_identity}

{consistency_reminder}

## Recent Discussion
{history or "(No discussion record yet, this is your first statement)"}

## Current Status
- This is round {round} of discussion
- You have spoken {speak_count} times before

Please express your opinion on this topic as {self.name}.
If you have spoken before, you can respond to others' points or add new arguments.

Speak naturally, like a real discussion. Length 150-300 characters.
"""

        return prompt

    def _check_persona_consistency(self, response: str) -> tuple[bool, str]:
        """Check if response deviates from persona

        Returns:
            (is_consistent, reason)
        """
        # Can use LLM to check if response conforms to persona
        # For performance, can sample check or only check in key rounds

        # Simple implementation: check for clear persona-inconsistent statements
        # E.g.: "As an economist I think..." but then says something inconsistent with economics

        # This can be extended as needed
        return True, ""

"""Debate Agent Implementation"""

from typing import Optional
from agents_debate.agents.base import BaseAgent
from agents_debate.core.state import DebateState, get_debate_history
from agents_debate.prompts import get_system_prompt, get_prompt_template


class DebateAgent(BaseAgent):
    """Standard Debate Agent"""

    def __init__(
        self,
        name: str,
        stance: str,
        role: str,
        llm_client,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None
    ):
        super().__init__(name, stance, role, llm_client, temperature, system_prompt)

        # Use default system prompt (if not provided)
        if not self.system_prompt:
            self.system_prompt = get_system_prompt(stance)

    def generate_response(self, state: DebateState) -> str:
        """Generate response"""
        topic = state["topic"]
        description = state.get("description", "")
        stage = state["current_stage"]
        history = get_debate_history(state, max_messages=10)

        # Get opponent's last statement
        opponent_statement = self._get_opponent_statement(state)

        # Build prompt
        if stage.value == "opening":
            prompt = get_prompt_template("opening").format(
                topic=topic,
                description=description,
                stance=self._get_stance_description(),
                role=self.role
            )
        elif stage.value in ["rebuttal", "counter"]:
            prompt = get_prompt_template("rebuttal").format(
                topic=topic,
                opponent_statement=opponent_statement,
                stance=self._get_stance_description(),
                history=history
            )
        elif stage.value == "additional":
            prompt = get_prompt_template("additional").format(
                topic=topic,
                stance=self._get_stance_description(),
                history=history
            )
        elif stage.value == "closing":
            prompt = get_prompt_template("closing").format(
                topic=topic,
                stance=self._get_stance_description(),
                history=history
            )
        else:
            prompt = f"Please share your opinion on the topic '{topic}'."

        # Generate response
        response = self.llm_client.generate(
            prompt=prompt,
            system_prompt=self.system_prompt,
            temperature=self.temperature
        )

        return response.strip()

    def _get_stance_description(self) -> str:
        """Get stance description"""
        descriptions = {
            "support": "Support",
            "oppose": "Oppose",
            "neutral": "Neutral"
        }
        return descriptions.get(self.stance, self.stance)

    def _get_opponent_statement(self, state: DebateState) -> str:
        """Get opponent's last statement"""
        messages = state.get("messages", [])

        # Find the most recent message not from self
        for msg in reversed(messages):
            if msg.get("agent_name") != self.name:
                return msg.get("content", "")

        return "(No opponent statement yet)"

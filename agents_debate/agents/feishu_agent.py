"""Feishu Agent - Agent that communicates via Feishu bot

Integrates debate agents with Feishu group chat functionality.
"""

from typing import Any, Dict, Optional

from agents_debate.agents.base import BaseAgent
from agents_debate.core.state import DebateState


class FeishuAgent(BaseAgent):
    """Agent that communicates via Feishu bot

    This agent sends its responses to a Feishu group and can receive
    input from the group.
    """

    def __init__(
        self,
        name: str,
        feishu_provider,
        chat_id: str,
        stance: str = "neutral",
        role: str = "Feishu Bot",
        **kwargs,
    ):
        """Initialize Feishu Agent

        Args:
            name: Agent name
            feishu_provider: FeishuBotProvider instance
            chat_id: Target Feishu group chat ID
            stance: Agent stance (support/oppose/neutral)
            role: Agent role description
            **kwargs: Additional arguments passed to BaseAgent
        """
        super().__init__(name=name, stance=stance, role=role, **kwargs)

        self.feishu = feishu_provider
        self.chat_id = chat_id
        self.last_message: Optional[str] = None

    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None,
        extra_context: Optional[str] = None,
    ) -> str:
        """Generate response and send via Feishu

        Args:
            state: Current debate state
            memory_context: Optional memory context

        Returns:
            Response content
        """
        response = self._generate_simple_response(state, memory_context)

        # Send to Feishu group
        try:
            self.feishu.send_message(chat_id=self.chat_id, content=response, msg_type="text")
            self.last_message = response
        except Exception:
            print("Warning: Failed to send debate response to Feishu")

        return response

    def _generate_simple_response(
        self, state: DebateState, memory_context: Optional[str] = None
    ) -> str:
        """Generate a simple response without LLM

        Args:
            state: Current debate state
            memory_context: Optional memory context

        Returns:
            Generated response
        """
        topic = state["topic"]
        stage = state["current_stage"].value

        # Simple template-based response
        if stage == "opening":
            response = f"I think {topic} is an important topic to discuss."
        elif stage == "closing":
            response = f"To summarize my position on {topic}, I believe we need more evidence."
        else:
            response = f"Regarding {topic}, I'd like to hear more perspectives."

        if memory_context:
            response += f"\n\n{memory_context}"

        return response

    def receive_feishu_message(self, message_data: Dict[str, Any]) -> Optional[str]:
        """Receive message from Feishu

        Args:
            message_data: Parsed message data from Feishu webhook

        Returns:
            Message content or None if not relevant
        """
        # Check if message is from the target chat
        if message_data.get("chat_id") != self.chat_id:
            return None

        # Check if message is from a user (not from another bot)
        if message_data.get("sender_type") != "user":
            return None

        return message_data.get("content")

    def send_to_feishu(self, content: str) -> bool:
        """Send message to Feishu group

        Args:
            content: Message content

        Returns:
            True if successful
        """
        try:
            self.feishu.send_message(chat_id=self.chat_id, content=content, msg_type="text")
            return True
        except Exception:
            print("Failed to send message to Feishu")
            return False

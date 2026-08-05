"""Feishu Agent - Agent that communicates via Feishu bot

Integrates debate agents with Feishu group chat functionality.
"""

from typing import Optional, Dict, Any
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
        **kwargs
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
        # Initialize with minimal base agent properties
        # Feishu agents don't need LLM client directly
        super().__init__(
            name=name,
            stance=stance,
            role=role,
            llm_client=None,  # No direct LLM client
            **kwargs
        )

        self.feishu = feishu_provider
        self.chat_id = chat_id
        self.last_message: Optional[str] = None

    def generate_response(self, state: DebateState, memory_context: Optional[str] = None) -> str:
        """Generate response and send via Feishu

        Args:
            state: Current debate state
            memory_context: Optional memory context

        Returns:
            Response content
        """
        # For Feishu agents, we might want to use the underlying
        # persona/debate agent logic but send via Feishu

        # If this agent has an LLM client (inherited), use it
        if self.llm_client:
            response = super().generate_response(state, memory_context)
        else:
            # Otherwise, generate a simple response
            response = self._generate_simple_response(state, memory_context)

        # Send to Feishu group
        try:
            self.feishu.send_message(
                chat_id=self.chat_id,
                content=response,
                msg_type="text"
            )
            self.last_message = response
        except Exception as e:
            print(f"Warning: Failed to send to Feishu: {e}")

        return response

    def _generate_simple_response(self, state: DebateState, memory_context: Optional[str] = None) -> str:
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
            self.feishu.send_message(
                chat_id=self.chat_id,
                content=content,
                msg_type="text"
            )
            return True
        except Exception as e:
            print(f"Failed to send to Feishu: {e}")
            return False


class FeishuDebateAgent(FeishuAgent):
    """Feishu Agent with full debate capabilities

    Combines DebateAgent functionality with Feishu communication.
    """

    def __init__(
        self,
        name: str,
        feishu_provider,
        chat_id: str,
        llm_client,
        stance: str = "neutral",
        role: str = "Feishu Debate Agent",
        temperature: float = 0.7,
        system_prompt: Optional[str] = None
    ):
        """Initialize Feishu Debate Agent

        Args:
            name: Agent name
            feishu_provider: FeishuBotProvider instance
            chat_id: Target Feishu group chat ID
            llm_client: LLM client for response generation
            stance: Agent stance
            role: Agent role
            temperature: Generation temperature
            system_prompt: Optional system prompt
        """
        # Don't call super().__init__ yet
        self.name = name
        self.stance = stance
        self.role = role
        self.llm_client = llm_client
        self.temperature = temperature
        self.system_prompt = system_prompt
        self.feishu = feishu_provider
        self.chat_id = chat_id
        self.last_message: Optional[str] = None

        # Use default system prompt if not provided
        if not self.system_prompt:
            from agents_debate.prompts import get_system_prompt
            self.system_prompt = get_system_prompt(stance)

    def generate_response(self, state: DebateState, memory_context: Optional[str] = None) -> str:
        """Generate debate response and send to Feishu

        Args:
            state: Current debate state
            memory_context: Optional memory context

        Returns:
            Generated response (for internal state tracking)
        """
        # Import DebateAgent to use its generation logic
        from agents_debate.agents.debate_agent import DebateAgent

        # Create temporary DebateAgent to generate response
        temp_agent = DebateAgent(
            name=self.name,
            stance=self.stance,
            role=self.role,
            llm_client=self.llm_client,
            temperature=self.temperature,
            system_prompt=self.system_prompt
        )

        # Generate response using DebateAgent logic
        # DebateAgent now returns tuple (response, resources)
        result = temp_agent.generate_response(state, memory_context)
        if isinstance(result, tuple):
            response, resources = result
        else:
            response, resources = result, []

        # Send to Feishu group
        try:
            print(f"[{self.name}] 📤 Sending to Feishu group...")
            self.feishu.send_message(
                chat_id=self.chat_id,
                content=response,
                msg_type="text"
            )
            print(f"[{self.name}] ✅ Sent to Feishu successfully")
            self.last_message = response
        except Exception as e:
            print(f"[{self.name}] ❌ Failed to send to Feishu: {e}")

        # Return response for compatibility
        return response

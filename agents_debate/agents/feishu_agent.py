"""Feishu Agent - Agent that communicates via Feishu bot

Integrates debate agents with Feishu group chat functionality.
"""

import time
from typing import Any, Dict, Optional

from agents_debate.agents.base import BaseAgent
from agents_debate.core.state import DebateState


class InterruptException(Exception):
    """Exception raised when agent's speech should be interrupted due to @mention"""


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
        # Initialize with minimal base agent properties
        # Feishu agents don't need LLM client directly
        super().__init__(
            name=name, stance=stance, role=role, llm_client=None, **kwargs  # No direct LLM client
        )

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
        # For Feishu agents, we might want to use the underlying
        # persona/debate agent logic but send via Feishu

        # If this agent has an LLM client (inherited), use it
        if self.llm_client:
            from agents_debate.agents.debate_agent import DebateAgent

            generator = DebateAgent(
                name=self.name,
                stance=self.stance,
                role=self.role,
                llm_client=self.llm_client,
                temperature=self.temperature,
                system_prompt=self.system_prompt,
            )
            result = generator.generate_response(
                state, memory_context=memory_context, extra_context=extra_context
            )
            response = result[0] if isinstance(result, tuple) else result
        else:
            # Otherwise, generate a simple response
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
        system_prompt: Optional[str] = None,
        post_speech_delay: float = 3.0,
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
            post_speech_delay: Delay in seconds after each speech (default 3.0)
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
        self.post_speech_delay = post_speech_delay

        # Use default system prompt if not provided
        if not self.system_prompt:
            from agents_debate.prompts import get_system_prompt

            self.system_prompt = get_system_prompt(stance)

    def generate_response(
        self,
        state: DebateState,
        memory_context: Optional[str] = None,
        extra_context: Optional[str] = None,
    ) -> str:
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
            system_prompt=self.system_prompt,
        )

        # Generate response using DebateAgent logic
        # DebateAgent now returns tuple (response, resources)
        result = temp_agent.generate_response(
            state, memory_context=memory_context, extra_context=extra_context
        )
        if isinstance(result, tuple):
            response, _resources = result
        else:
            response, _resources = result, []

        # CRITICAL: Check for @mentions BEFORE sending to Feishu
        # This ensures user interrupts are caught immediately before this agent speaks
        from agents_debate.core.message_gateway import get_message_gateway

        gateway = get_message_gateway()
        if gateway:
            # Check if anyone else was @mentioned (interrupt for them)
            # If someone else was mentioned, we should NOT send our message
            interrupt = gateway.check_interrupt()
            if interrupt and interrupt.get("requested"):
                print("Feishu mention detected; aborting current speech")
                # Clear the interrupt since we're handling it
                gateway.clear_interrupt()
                # Raise an exception to signal we should skip this speech
                raise InterruptException("Feishu mention interrupt") from None

            # Check for pending messages for other agents
            for agent_name in ["Bot_1", "Bot_2", "Bot_3"]:
                if agent_name != self.name and gateway.has_pending_messages(agent_name):
                    print("Pending mention detected; aborting current speech")
                    raise InterruptException("Pending Feishu mention interrupt") from None

        # Send to Feishu group
        try:
            print("Sending debate response to Feishu group...")
            self.feishu.send_message(chat_id=self.chat_id, content=response, msg_type="text")
            print("Debate response sent to Feishu")
            self.last_message = response

            # Add delay after sending message
            if self.post_speech_delay > 0:
                print(f"Waiting {self.post_speech_delay}s before next speaker...")
                time.sleep(self.post_speech_delay)
        except Exception:
            print("Failed to send debate response to Feishu")

        # Return response for compatibility
        return response

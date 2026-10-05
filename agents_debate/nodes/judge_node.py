"""Judge Node - Generate final conclusion"""

from typing import Literal

from langgraph.graph import END
from langgraph.types import Command

from agents_debate.core.state import DebateState, MessageRole, get_debate_history
from agents_debate.prompts import CONCLUSION_PROMPT_TEMPLATE, get_system_prompt
from agents_debate.utils.display import print_conclusion, print_info
from agents_debate.utils.llm import LLMClient


class JudgeNode:
    """Judge Node

    Generate final conclusion based on debate content.
    Send conclusion to Feishu if configured.
    """

    def __init__(
        self,
        llm_client: LLMClient,
        feishu_chat_id: str = None,
        feishu_bot_manager=None,
        memory_client=None,
    ):
        self.llm_client = llm_client
        self.feishu_chat_id = feishu_chat_id
        self.feishu_bot_manager = feishu_bot_manager
        self.memory_client = memory_client
        self._current_bot_index = 0  # Round-robin through available bots

    def _close_memory_investigation(self, conclusion: str) -> None:
        """Persist the conclusion and close the agents_memory investigation.

        Guarded: memory is optional, and a memory outage in the judge must
        never lose the conclusion itself (plan M5.1).
        """
        if not (self.memory_client and getattr(self.memory_client, "enabled", False)):
            return
        try:
            self.memory_client.close_investigation(conclusion)
        except Exception as e:
            print_info(f"[Judge] ⚠️ Failed to close memory investigation: {e}")

    def _send_to_feishu(self, content: str) -> None:
        """Send judge message to Feishu group

        Args:
            content: Message content to send
        """
        if not self.feishu_chat_id or not self.feishu_bot_manager:
            return

        try:
            # Get available bots
            bots = self.feishu_bot_manager.get_all_bots()
            bot_ids = list(bots.keys())

            if not bot_ids:
                return

            # Round-robin through bots to distribute load
            bot_id = bot_ids[self._current_bot_index % len(bot_ids)]
            bot = bots[bot_id]
            self._current_bot_index += 1

            # Send message
            bot.send_message(chat_id=self.feishu_chat_id, content=content, msg_type="text")
            print_info(f"[Judge] 📤 Sent to Feishu via {bot_id}")
        except Exception as e:
            print_info(f"[Judge] ⚠️ Failed to send to Feishu: {e}")

    def __call__(self, state: DebateState) -> Command[Literal["__end__"]]:
        """Generate final conclusion"""
        print_info("Judge is analyzing debate content...")

        topic = state["topic"]
        history = get_debate_history(state)

        # Build stance summary
        stances_summary = []
        for name, agent_state in state["agents"].items():
            stance_desc = {"support": "Support", "oppose": "Oppose", "neutral": "Neutral"}.get(
                agent_state["stance"], agent_state["stance"]
            )
            stances_summary.append(f"- {name}: {stance_desc} ({agent_state['role']})")

        prompt = CONCLUSION_PROMPT_TEMPLATE.format(
            topic=topic, history=history, stances="\n".join(stances_summary)
        )

        try:
            if self.llm_client is None:
                raise RuntimeError("No flow-control LLM configured")
            conclusion = self.llm_client.generate(
                prompt=prompt, system_prompt=get_system_prompt("judge"), temperature=0.5
            )

            conclusion = conclusion.strip()

            # Print conclusion
            consensus_level = state["termination_status"].get("consensus_level", 0.0)
            print_conclusion(conclusion, consensus_level)

            # Add to messages
            from agents_debate.core.state import create_message

            conclusion_message = create_message(
                agent_name="Judge", content=conclusion, state=state, role=MessageRole.MODERATOR
            )

            # Send to Feishu if configured
            self._send_to_feishu(conclusion)

            self._close_memory_investigation(conclusion)

            # Return end
            return Command(update={"messages": state["messages"] + [conclusion_message]}, goto=END)

        except Exception as e:
            print_info(f"Failed to generate conclusion: {e}")

            # Simple conclusion
            simple_conclusion = f"""The debate on the topic "{topic}" has been completed.

{len(state['agents'])} participants participated in {state['current_round']} rounds of discussion.
A total of {len(state['messages'])} statements were generated.

Reason for debate termination: {state['termination_status'].get('reason', 'Unknown')}

Recommendation: Based on the debate content, there are still differences on core issues. Further discussion or compromise solutions are recommended."""

            print_conclusion(simple_conclusion, 0.3)

            self._close_memory_investigation(simple_conclusion)

            # Add fallback conclusion to state so GUI/history can show it
            from agents_debate.core.state import create_message

            conclusion_message = create_message(
                agent_name="Judge",
                content=simple_conclusion,
                state=state,
                role=MessageRole.MODERATOR,
            )

            return Command(update={"messages": state["messages"] + [conclusion_message]}, goto=END)

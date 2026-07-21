"""Judge Node - Generate final conclusion"""

from typing import Dict, Any, Literal
from langgraph.types import Command
from langgraph.graph import END

from agents_debate.core.state import DebateState, MessageRole
from agents_debate.utils.llm import LLMClient
from agents_debate.prompts import CONCLUSION_PROMPT_TEMPLATE, get_system_prompt
from agents_debate.utils.display import print_conclusion, print_info
from agents_debate.core.state import get_debate_history


class JudgeNode:
    """Judge Node

    Generate final conclusion based on debate content.
    """

    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    def __call__(self, state: DebateState) -> Command[Literal["__end__"]]:
        """Generate final conclusion"""
        print_info("Judge is analyzing debate content...")

        topic = state["topic"]
        history = get_debate_history(state)

        # Build stance summary
        stances_summary = []
        for name, agent_state in state["agents"].items():
            stance_desc = {
                "support": "Support",
                "oppose": "Oppose",
                "neutral": "Neutral"
            }.get(agent_state["stance"], agent_state["stance"])
            stances_summary.append(f"- {name}: {stance_desc} ({agent_state['role']})")

        prompt = CONCLUSION_PROMPT_TEMPLATE.format(
            topic=topic,
            history=history,
            stances="\n".join(stances_summary)
        )

        try:
            conclusion = self.llm_client.generate(
                prompt=prompt,
                system_prompt=get_system_prompt("judge"),
                temperature=0.5
            )

            conclusion = conclusion.strip()

            # Print conclusion
            consensus_level = state["termination_status"].get("consensus_level", 0.0)
            print_conclusion(conclusion, consensus_level)

            # Add to messages
            from agents_debate.core.state import create_message
            conclusion_message = create_message(
                agent_name="Judge",
                content=conclusion,
                state=state,
                role=MessageRole.MODERATOR
            )

            # Return end
            return Command(
                update={
                    "messages": state["messages"] + [conclusion_message]
                },
                goto=END
            )

        except Exception as e:
            print_info(f"Failed to generate conclusion: {e}")

            # Simple conclusion
            simple_conclusion = f"""The debate on the topic "{topic}" has been completed.

{len(state['agents'])} participants participated in {state['current_round']} rounds of discussion.
A total of {len(state['messages'])} statements were generated.

Reason for debate termination: {state['termination_status'].get('reason', 'Unknown')}

Recommendation: Based on the debate content, there are still differences on core issues. Further discussion or compromise solutions are recommended."""

            print_conclusion(simple_conclusion, 0.3)

            return Command(
                goto=END
            )

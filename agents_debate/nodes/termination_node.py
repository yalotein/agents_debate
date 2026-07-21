"""Termination Node - Handle debate termination logic"""

from typing import Dict, Any
from langgraph.types import Command
from langgraph.graph import END

from agents_debate.core.state import DebateState, MessageRole, create_message
from agents_debate.utils.display import print_info


class TerminationNode:
    """Termination Node

    Handle cleanup and summary when debate ends.
    """

    def __call__(self, state: DebateState) -> Dict[str, Any]:
        """Execute termination logic"""
        termination_status = state["termination_status"]
        reason = termination_status.get("reason", "Debate ended")

        print_info(f"Debate terminated: {reason}")

        # Add system message to record termination
        system_message = create_message(
            agent_name="System",
            content=f"Debate has been terminated. Reason: {reason}",
            state=state,
            role=MessageRole.SYSTEM
        )

        # Update state
        return {
            "messages": state["messages"] + [system_message],
            "current_stage": DebateStage.CONCLUDED
        }

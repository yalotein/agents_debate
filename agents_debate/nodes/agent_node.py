"""Agent Node - Handle single agent's speech"""

from typing import Dict, Any, Callable, Optional
from langgraph.types import Command
from langgraph.graph import END

from agents_debate.core.state import DebateState, create_message, get_debate_history
from agents_debate.agents.debate_agent import DebateAgent
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.utils.display import print_debate_message, print_warning


def create_agent_node(agent: Any, memory_client: Optional[Any] = None) -> Callable:
    """Create agent node

    Args:
        agent: Debate agent instance (DebateAgent or HumanAgent)
        memory_client: agents_memory client (optional)

    Returns:
        Function usable as LangGraph node
    """

    # Detect if human agent
    is_human_agent = isinstance(agent, HumanAgent)

    def agent_node(state: DebateState) -> Dict[str, Any]:
        """Agent speaks"""
        agent_name = agent.name
        current_stage = state["current_stage"]
        current_round = state["current_round"]

        # Different prompt messages
        if is_human_agent:
            print(f"[dim]→ Waiting for {agent_name}'s input...[/dim]")
        else:
            print(f"[dim]→ {agent_name} preparing to speak...[/dim]")

        try:
            # Generate response
            response = agent.generate_response(state)

            # Create message
            message = create_message(
                agent_name=agent_name,
                content=response,
                state=state
            )

            # Print message
            print_debate_message(message, state)

            # Store to memory (if enabled and not human speech)
            # Human speech not automatically stored to memory, avoid storing irrelevant interaction info
            if memory_client and memory_client.enabled and not is_human_agent:
                try:
                    memory_client.record_finding(
                        claim=response[:500],  # Limit length
                        agent_name=agent_name,
                        stance=agent.stance,
                        status="claimed"
                    )
                except Exception as mem_err:
                    print(f"[dim]Warning: Failed to store to memory: {mem_err}[/dim]")

            # Update agent state
            updated_agents = state["agents"].copy()
            if agent_name in updated_agents:
                agent_state = updated_agents[agent_name]
                agent_state["speaks_count"] = agent_state["speaks_count"] + 1
                agent_state["last_speak_time"] = message["timestamp"]

            # Return Command jumping back to moderator
            return Command(
                update={
                    "messages": state["messages"] + [message],
                    "agents": updated_agents
                },
                goto="moderator"
            )

        except Exception as e:
            print_warning(f"{agent_name} failed to speak: {e}")

            # Create error message
            error_message = create_message(
                agent_name=agent_name,
                content=f"(Speech failed: {str(e)})",
                state=state
            )

            # Return Command jumping back to moderator
            return Command(
                update={
                    "messages": state["messages"] + [error_message]
                },
                goto="moderator"
            )

    return agent_node

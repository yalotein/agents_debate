"""Agent Node - Handle single agent's speech"""

from typing import Dict, Any, Callable, Optional
from langgraph.types import Command
from langgraph.graph import END

from agents_debate.core.state import DebateState, create_message, get_debate_history
from agents_debate.agents.debate_agent import DebateAgent
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.utils.display import print_debate_message, print_warning, print_info


def create_agent_node(agent: Any, memory_client: Optional[Any] = None,
                     message_gateway: Optional[Any] = None) -> Callable:
    """Create agent node

    Args:
        agent: Debate agent instance (DebateAgent or HumanAgent)
        memory_client: agents_memory client (optional)
        message_gateway: Message gateway for human-in-the-loop (optional)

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

        # Check for stop request
        if message_gateway and message_gateway.check_stop():
            print_info("Stop requested, terminating debate")
            return Command(
                update={
                    "termination_status": {
                        "should_terminate": True,
                        "reason": "Human requested stop via message gateway",
                        "consensus_level": 0.0,
                        "convergence_score": 0.0
                    },
                    "current_stage": DebateStage.CONCLUDED
                },
                goto="judge_node"
            )

        # Check for interrupt
        interrupt = None
        if message_gateway:
            interrupt = message_gateway.check_and_clear_interrupt()

        # Different prompt messages
        if is_human_agent:
            print(f"[dim]→ Waiting for {agent_name}'s input...[/dim]")
        else:
            print(f"[dim]→ {agent_name} preparing to speak...[/dim]")

        try:
            # If there's an interrupt, handle it
            if interrupt and interrupt.get("requested"):
                print_info(f"Human interrupt received: {interrupt.get('message', '')}")
                # Create system message about the interrupt
                interrupt_message = create_message(
                    agent_name="Human",
                    content=f"[Interrupt] {interrupt.get('message', '')}",
                    state=state
                )
                # Return to moderator to continue
                return Command(
                    update={
                        "messages": state["messages"] + [interrupt_message]
                    },
                    goto="moderator"
                )

            # Get memory context if available
            memory_context = None
            if memory_client and memory_client.enabled:
                memory_context = memory_client.get_debate_memory_summary()

            # Generate response
            # Check if agent returns tuple (response, resources) or just response
            result = agent.generate_response(state, memory_context=memory_context)
            if isinstance(result, tuple):
                response, resources = result
            else:
                response, resources = result, []

            # Create message with resources
            message = create_message(
                agent_name=agent_name,
                content=response,
                state=state,
                resources=resources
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

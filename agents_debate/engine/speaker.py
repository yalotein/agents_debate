"""Agent node: ask one seat to speak, with the room's interventions and the run's stop."""

import logging
import threading
from typing import Any, Callable, Dict, Optional, Union, cast

from langgraph.types import Command

from agents_debate.core.state import DebateState, append_messages
from agents_debate.engine.accept import (
    _store_speech_memory,
    failed_speech_command,
    ledgered,
    room_context,
    room_messages,
    speech_message,
    with_room,
)
from agents_debate.engine.termination import stop_termination_command
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import print_debate_message, print_info, print_warning

logger = logging.getLogger(__name__)


def create_agent_node(
    agent: Any,
    memory_client: Optional[Any] = None,
    stop: Optional[threading.Event] = None,
    citation_checker: Optional[Any] = None,
    room: Optional[Callable[[str], list]] = None,
) -> Callable[[DebateState], Union[Command[Any], Dict[str, Any]]]:
    """Create agent node

    Args:
        agent: Debate agent instance (a ProviderAgent)
        memory_client: agents_memory client (optional)
        stop: the run's stop (the runner sets it); a set stop ends the rounds (optional)
        citation_checker: shared CitationChecker for existence checks (optional)
        room: the runner's interventions waiting for this seat at this turn boundary (optional)

    Returns:
        Function usable as LangGraph node
    """

    def stopped() -> bool:
        return stop is not None and stop.is_set()

    def agent_node(state: DebateState) -> Union[Command[Any], Dict[str, Any]]:
        """Agent speaks"""
        agent_name = agent.name
        if stopped():
            print_info("Stop requested, terminating debate")
            return stop_termination_command()

        # Interventions already taken from the room; a failed speech still puts them in the
        # transcript.
        consumed_human_messages: list = []
        log: Optional[list] = None  # the ledger with the room's questions and flags

        print("[dim]→ Agent preparing to speak...[/dim]")

        try:
            # Get memory context if available (topic-scoped so the
            # cross-investigation index can contribute earlier findings)
            memory_context = None
            if memory_client and memory_client.enabled:
                memory_context = memory_client.get_debate_memory_summary(state.get("topic"))

            # Interventions from the room ride inside this speech's instruction and land in
            # the transcript just before it; they never cut a speech off (design 10 section 6).
            notes = room(agent_name) if room else []
            from_room = room_messages(notes, state)
            consumed_human_messages.extend(from_room)
            log = with_room(state, agent_name, notes)

            extra = {"extra_context": room_context(notes)} if notes else {}
            result = agent.generate_response(
                cast(DebateState, {**state, "ledger": log}),
                memory_context=memory_context,
                **extra,
            )
            if isinstance(result, tuple):
                response, resources = result
            else:
                response, resources = result, []

            # A stop that landed while the speech was in flight discards it and ends the rounds.
            if stopped():
                print_info("Stop requested during generation, discarding speech and terminating")
                return stop_termination_command()

            # The prose becomes the message; a missing or broken footer is marked, never fatal.
            # Its sources are link-checked before it lands, so transcript, memory and exports
            # see one truth.
            message = speech_message(agent, response, state, resources, citation_checker)
            resources = message["resources"]
            print_debate_message(message, state)
            ledger = ledgered(agent, message, state, log)

            _store_speech_memory(memory_client, agent, message["content"], resources)

            # Update agent state
            updated_agents = state["agents"].copy()
            if agent_name in updated_agents:
                agent_state = updated_agents[agent_name]
                agent_state["speaks_count"] = agent_state["speaks_count"] + 1
                agent_state["last_speak_time"] = message["timestamp"]
                agent_state["consecutive_failures"] = 0
                agent_state["footer_code"] = message["metadata"].get("footer_code")
                agent_state["circuit_state"] = "closed"
                agent_state["circuit_reopen_round"] = None

            return Command(
                update={
                    "messages": append_messages(state, *from_room, message),
                    "agents": updated_agents,
                    "ledger": ledger,
                },
                goto="moderator",
            )

        except Exception:
            if stopped():  # the stop killed the CLI child: not a failed speech
                print_info("Speech stopped; discarding")
                return stop_termination_command()
            print_warning("Agent failed to speak; exception details omitted")
            log_failure(logger, "Agent failed to speak")

            return failed_speech_command(agent, state, consumed_human_messages, log)

    return agent_node

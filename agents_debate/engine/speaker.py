"""Agent node: ask one seat to speak, with @mentions, interrupts and stops."""

import logging
from typing import Any, Callable, Dict, Optional, Union

from langgraph.types import Command

from agents_debate.agents.base import InterruptException
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.core.state import DebateState, append_messages, create_message
from agents_debate.engine.accept import (
    _store_speech_memory,
    failed_speech_command,
    human_interrupt_message,
    precheck_speech,
    room_context,
    room_messages,
)
from agents_debate.engine.termination import stop_termination_command
from agents_debate.i18n import state_lang, tr
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import print_debate_message, print_info, print_warning
from agents_debate.utils.speech_compliance import speech_tag_compliance

logger = logging.getLogger(__name__)


def create_agent_node(
    agent: Any,
    memory_client: Optional[Any] = None,
    message_gateway: Optional[Any] = None,
    citation_checker: Optional[Any] = None,
    room: Optional[Callable[[str], list]] = None,
) -> Callable[[DebateState], Union[Command[Any], Dict[str, Any]]]:
    """Create agent node

    Args:
        agent: Debate agent instance (ProviderAgent or HumanAgent)
        memory_client: agents_memory client (optional)
        message_gateway: Message gateway for human-in-the-loop (optional)
        citation_checker: shared CitationChecker for existence checks (optional)
        room: the runner's interventions waiting for this seat at this turn boundary (optional)

    Returns:
        Function usable as LangGraph node
    """

    # Detect if human agent
    is_human_agent = isinstance(agent, HumanAgent)

    def _verify_resources(resources):
        """Existence-check resources before they land in the transcript.

        The checker is shared per debate, so its request budget bounds the
        whole debate; any failure here leaves verified=False — a link check
        must never block or break a speech.
        """
        if citation_checker is None or not resources:
            return resources
        try:
            return citation_checker.check_resources(resources)
        except Exception:
            print_warning("Citation existence check failed; verified stays False")
            return resources

    # Helper function to handle pending @mention messages
    def _handle_pending_mention(
        agent,
        mention_data,
        state,
        message_gateway,
        interrupt_message,
        is_human_agent,
        memory_client,
        existing_message=None,
    ) -> Command[Any]:
        """Handle @mention message for agent

        Args:
            agent: The agent instance
            mention_data: The mention message data
            state: Current debate state
            message_gateway: Message gateway
            interrupt_message: Optional interrupt message to include
            is_human_agent: Whether this is a human agent
            memory_client: Memory client
            existing_message: Optional message that was already generated (before interrupt)

        Returns:
            Command for LangGraph
        """
        # Extract mention content
        mention_content = mention_data.get("content", "")
        sender_name = mention_data.get("sender_id", "Someone")

        print("Processing @mention input")

        # Build response based on the mention
        _resources = []
        generated_response = False
        if is_human_agent:
            # Human agent - just acknowledge
            response = tr(
                "transcript.mention.received",
                state_lang(state),
                sender=sender_name,
                content=mention_content,
            )
        else:
            # AI agent - generate response. A failure or abort raises to
            # agent_node's handler; never record a canned reply as a speech.
            # Get memory context if available (topic-scoped so the
            # cross-investigation index can contribute earlier findings)
            memory_context = None
            if memory_client and memory_client.enabled:
                memory_context = memory_client.get_debate_memory_summary(state.get("topic"))

            # Generate response with mention context
            context_prompt = f"""You were mentioned by {sender_name} who said: "{mention_content}"

Please respond to this comment while maintaining your role in the debate.
Your stance: {agent.stance}
Your role: {agent.role}

Keep your response focused and relevant."""

            # The mention text travels as delimited external input in the
            # instruction (it used to be written to state["context"],
            # which no agent class ever read - review 2026-10-04 H-05).
            result = agent.generate_response(
                state, memory_context=memory_context, extra_context=context_prompt
            )
            generated_response = True
            if isinstance(result, tuple):
                response, _resources = result
            else:
                response, _resources = result, []
            _resources = _verify_resources(_resources)
            print_info(f"Generated mention response: {len(response)} chars")

        print_info("Creating mention response message")
        # Create message (carrying the resources the reply extracted).
        # Mention replies obey the same round+evidence tag contract.
        message = create_message(
            agent_name=agent.name, content=response, state=state, resources=_resources
        )
        research_status = getattr(agent, "last_research_status", None)
        if generated_response and research_status:
            message["metadata"]["web_research"] = research_status
        if not is_human_agent:
            tag_meta = speech_tag_compliance(response, state.get("current_round"))
            if tag_meta:
                message["metadata"].update(tag_meta)

        print_debate_message(message, state)

        # A queued mention is still an accepted AI speech. Keep its finding and
        # citations on the same persistence path as ordinary agent turns.
        if generated_response:
            _store_speech_memory(memory_client, agent, response, _resources)

        # Build messages list
        messages_to_add = []
        if interrupt_message:
            messages_to_add.append(interrupt_message)
        # If there's an existing generated message, add it before the mention response
        if existing_message:
            messages_to_add.append(existing_message)
        messages_to_add.append(message)

        # Update agent state
        updated_agents = state["agents"].copy()
        if agent.name in updated_agents:
            agent_state = updated_agents[agent.name]
            agent_state["speaks_count"] = agent_state["speaks_count"] + 1
            agent_state["last_speak_time"] = message["timestamp"]

        # Return to moderator with the response
        return Command(
            update={"messages": append_messages(state, *messages_to_add), "agents": updated_agents},
            goto="moderator",
        )

    def _aborted_speech_command(state: DebateState, *earlier: Any) -> Command[Any]:
        """Discard a speech killed by a human interrupt or stop (ghost mode).

        *earlier* are human messages this node already took off the gateway.
        """
        print_info("Speech aborted by interrupt; discarding")
        if message_gateway and message_gateway.check_stop():
            return stop_termination_command()
        if message_gateway:
            # The interrupt may arrive after the pre-speech check but before
            # the provider is killed. Persist and consume it here too;
            # otherwise the human input is lost and a targeted mention remains
            # queued without a transcript event to drive moderator routing.
            aborted_interrupt = message_gateway.check_and_clear_interrupt()
            if aborted_interrupt and aborted_interrupt.get("requested"):
                interrupt_message = human_interrupt_message(
                    aborted_interrupt.get("message", ""), state
                )
                update = {"messages": append_messages(state, *earlier, interrupt_message)}
                target_agent = aborted_interrupt.get("target_agent")
                if target_agent and target_agent != agent.name:
                    update["current_speaker"] = target_agent
                return Command(update=update, goto="moderator")
        if earlier:
            return Command(update={"messages": append_messages(state, *earlier)}, goto="moderator")
        return Command(goto="moderator")

    def agent_node(state: DebateState) -> Union[Command[Any], Dict[str, Any]]:
        """Agent speaks"""
        agent_name = agent.name

        # Set current speaker for @trigger detection
        if message_gateway:
            message_gateway.set_current_speaker(agent_name)
            print_info("Updated current speaker state")

        # Block here while paused (released by resume, or aborted by stop);
        # an already-pending stop also aborts before the speech starts
        abort = precheck_speech(agent_name, message_gateway)
        if abort is not None:
            return abort

        # Check for interrupt (save it - don't clear yet)
        interrupt = None
        if message_gateway:
            interrupt = message_gateway.check_interrupt()
            print_info(f"Interrupt pending: {interrupt is not None}")

        def take_mention() -> list:
            # One queued @mention per speech; the rest stay queued and the
            # moderator routes this agent back for each of them.
            return (
                message_gateway.get_pending_messages(agent_name, limit=1) if message_gateway else []
            )

        # Interrupt messages already taken off the gateway; a failed or
        # aborted speech must still put them in the transcript.
        consumed_human_messages: list = []

        # Different prompt messages
        if is_human_agent:
            print("[dim]→ Waiting for human input...[/dim]")
        else:
            print("[dim]→ Agent preparing to speak...[/dim]")

        try:
            # If there's an interrupt, handle it
            if interrupt and interrupt.get("requested"):
                target_agent = interrupt.get("target_agent")
                print_info("Interrupt received")
                if target_agent:
                    print_info("Interrupt target selected")

                # Clear the interrupt now that we've processed it
                if message_gateway:
                    message_gateway.clear_interrupt()

                # Create system message about the interrupt
                interrupt_message = human_interrupt_message(interrupt.get("message", ""), state)
                consumed_human_messages.append(interrupt_message)

                # If interrupt targets a specific agent, route to moderator to switch speakers
                if target_agent and target_agent != agent_name:
                    print_info("Interrupt target selected; stale speech skipped")
                    return Command(
                        update={
                            "messages": append_messages(state, interrupt_message),
                            "current_speaker": target_agent,  # Set new speaker
                        },
                        goto="moderator",
                    )

                # Check if this agent was @mentioned (has pending messages)
                pending_messages = take_mention()
                if pending_messages:
                    print_info("Mentioned agent is responding")
                    # Process the @mention message instead of just adding interrupt message
                    return _handle_pending_mention(
                        agent,
                        pending_messages[0],
                        state,
                        message_gateway,
                        interrupt_message,
                        is_human_agent,
                        memory_client,
                    )
                else:
                    # Regular interrupt - just add message and continue
                    return Command(
                        update={"messages": append_messages(state, interrupt_message)},
                        goto="moderator",
                    )

            # If there are pending @mention messages (even without interrupt flag)
            pending_messages = take_mention()
            if pending_messages:
                print_info("Agent has a pending mention and is responding")
                return _handle_pending_mention(
                    agent,
                    pending_messages[0],
                    state,
                    message_gateway,
                    None,
                    is_human_agent,
                    memory_client,
                )

            # Get memory context if available (topic-scoped so the
            # cross-investigation index can contribute earlier findings)
            memory_context = None
            if memory_client and memory_client.enabled and not is_human_agent:
                memory_context = memory_client.get_debate_memory_summary(state.get("topic"))

            # Interventions from the room ride inside this speech's instruction and land in
            # the transcript just before it; they never cut a speech off (design 10 section 6).
            notes = room(agent_name) if room else []
            from_room = room_messages(notes, state)
            consumed_human_messages.extend(from_room)

            # Generate response (always complete - LLM finishes internally)
            # But the response may be discarded if interrupt arrived during generation
            # Or if agent detects @mention for someone else during generation
            try:
                extra = {"extra_context": room_context(notes)} if notes else {}
                result = agent.generate_response(state, memory_context=memory_context, **extra)
            except InterruptException:
                # Agent detected @mention for another agent during generation
                print_info("Speech interrupted due to mention")
                # Check who was mentioned and switch to them
                interrupt = message_gateway.check_interrupt() if message_gateway else None
                if interrupt and interrupt.get("target_agent"):
                    target_agent = interrupt.get("target_agent")
                    print_info("Switching to interrupt target")
                    return Command(update={"current_speaker": target_agent}, goto="moderator")
                # If no target, just go to moderator
                return Command(goto="moderator")
            if isinstance(result, tuple):
                response, resources = result
            else:
                response, resources = result, []

            # Check for stop AFTER generating: if stop was requested while the
            # speech was in flight, discard the response and terminate now
            # (without this, "stop" only took effect between speeches, so the
            # button appeared to do nothing until the current CLI call ended)
            if message_gateway and message_gateway.check_stop():
                print_info("Stop requested during generation, discarding speech and terminating")
                return stop_termination_command()

            # Check for interrupt AFTER generating (ghost mode check)
            post_interrupt = None
            late_human_messages = []  # an untargeted late interrupt follows the speech
            if message_gateway:
                post_interrupt = message_gateway.check_interrupt()
                if post_interrupt and post_interrupt.get("requested"):
                    # Clear the interrupt
                    message_gateway.clear_interrupt()

                    target_agent = post_interrupt.get("target_agent")
                    print_info("Post-generation interrupt received; processing")

                    # Create interrupt message
                    interrupt_message = human_interrupt_message(
                        post_interrupt.get("message", ""), state
                    )
                    late_human_messages.append(interrupt_message)
                    consumed_human_messages.append(interrupt_message)

                    # If interrupt targets a different agent, enter GHOST MODE
                    if target_agent and target_agent != agent_name:
                        print_info("GHOST MODE: stale speech discarded for targeted interrupt")

                        # Ghost mode: Do NOT:
                        # - Print to console
                        # - Add to messages/state
                        # - Send to Feishu
                        # - Store to memory
                        # - Update speaks_count
                        # - Update last_speak_time

                        # Just route to target agent immediately
                        return Command(
                            update={
                                "messages": append_messages(state, interrupt_message),
                                "current_speaker": target_agent,
                            },
                            goto="moderator",
                        )

                    # If this agent was @mentioned, handle the mention
                    if message_gateway and message_gateway.has_pending_messages(agent_name):
                        pending = take_mention()
                        if pending:
                            print_info("Mentioned agent is responding")
                            # Process mention but don't count current response (ghost mode for current response)
                            return _handle_pending_mention(
                                agent,
                                pending[0],
                                state,
                                message_gateway,
                                interrupt_message,
                                is_human_agent,
                                memory_client,
                            )

            # No interrupt - process this agent's response normally
            # Existence-check citations before the message lands, so the
            # transcript, memory citations and exports all see one truth
            resources = _verify_resources(resources)

            # Create message with resources. The round+evidence tag check
            # (plan M5.4) rides along as metadata — non-compliance shows as
            # a GUI badge, never blocks the speech.
            message = create_message(
                agent_name=agent_name, content=response, state=state, resources=resources
            )
            research_status = getattr(agent, "last_research_status", None)
            if research_status:
                message["metadata"]["web_research"] = research_status
            if not is_human_agent:
                tag_meta = speech_tag_compliance(response, state.get("current_round"))
                if tag_meta:
                    message["metadata"].update(tag_meta)
            print_debate_message(message, state)

            # Store to memory (only if not interrupted)
            _store_speech_memory(memory_client, agent, response, resources)

            # Update agent state
            updated_agents = state["agents"].copy()
            if agent_name in updated_agents:
                agent_state = updated_agents[agent_name]
                agent_state["speaks_count"] = agent_state["speaks_count"] + 1
                agent_state["last_speak_time"] = message["timestamp"]
                agent_state["consecutive_failures"] = 0
                agent_state["circuit_state"] = "closed"
                agent_state["circuit_reopen_round"] = None

            return Command(
                update={
                    "messages": append_messages(state, *from_room, message, *late_human_messages),
                    "agents": updated_agents,
                },
                goto="moderator",
            )

        except Exception as e:
            # ProviderAgent raises this when the CLI was killed by a human
            # interrupt or stop (ordinary or @mention speech). Ghost mode:
            # discard silently instead of posting "(Speech failed ...)".
            if isinstance(e, RuntimeError) and "speech aborted by interrupt" in str(e):
                return _aborted_speech_command(state, *consumed_human_messages)
            print_warning("Agent failed to speak; exception details omitted")
            log_failure(logger, "Agent failed to speak")

            return failed_speech_command(agent, state, consumed_human_messages)

    return agent_node

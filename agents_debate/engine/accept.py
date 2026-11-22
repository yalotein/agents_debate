"""What happens to a seat's answer: its footer, memory, citations, and the failure circuit."""

import hashlib
import logging
from typing import Any, Optional, Tuple

from langgraph.types import Command

from agents_debate.core.state import DebateState, Resource, append_messages, create_message
from agents_debate.engine.termination import stop_termination_command
from agents_debate.i18n import state_lang, tr
from agents_debate.protocol import evidence
from agents_debate.protocol.footer import parse_speech
from agents_debate.protocol.ledger import apply_footer, room_entries
from agents_debate.protocol.stages import misses
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import print_info, print_warning

logger = logging.getLogger(__name__)


#: Consecutive speech failures before an agent is deactivated. A dead
#: provider otherwise loops forever: the moderator keeps selecting it and
#: the transcript fills with "(Speech failed: ...)" (review 2026-10-04 H-04).
MAX_CONSECUTIVE_FAILURES = 3


def citation_for_resource(resource: Resource) -> Optional[Tuple[str, str]]:
    """Map an extracted Resource onto MemoryClient.record_citation args.

    Returns (citation_source, citation_type) — the memory client only accepts
    url / document / data / expert — or None for a resource with nothing to
    cite (no url, doi or title).
    """
    citation_source = resource.get("url") or resource.get("doi") or resource.get("title") or ""
    if not citation_source:
        return None
    # ResourceType is a str enum, so the raw value compares directly.
    citation_type = {"url": "url", "data": "data"}.get(resource.get("type", ""), "document")
    return citation_source, citation_type


def _store_speech_memory(
    memory_client: Optional[Any], agent: Any, response: str, resources: list[Resource]
) -> None:
    """Persist one accepted AI speech and its citations when memory is enabled."""
    if not memory_client or not memory_client.enabled:
        return

    try:
        memory_client.record_finding(
            claim=response[:500],
            agent_name=agent.name,
            stance=agent.stance,
            status="claimed",
        )
    except Exception:
        print("[dim]Warning: Failed to store to memory; exception details omitted[/dim]")
        log_failure(logger, "Failed to store speech to memory")

    for resource in resources:
        mapped = citation_for_resource(resource)
        if mapped is None:
            continue
        citation_source, citation_type = mapped
        try:
            memory_client.record_citation(
                claim=response[:500],
                agent_name=agent.name,
                citation_source=citation_source,
                citation_type=citation_type,
                citation_details={
                    "title": resource.get("title", ""),
                    "doi": resource.get("doi"),
                    "format_valid": resource.get("format_valid"),
                    "verified": resource.get("verified"),
                },
                confidence=resource.get("confidence", 1.0),
            )
        except Exception:
            print("[dim]Warning: Failed to record citation; exception details omitted[/dim]")
            log_failure(logger, "Failed to record citation")


def speech_message(
    agent: Any, response: str, state: DebateState, resources: list, checker: Any = None
) -> Any:
    """An accepted speech as a transcript message: the prose as its content, the footer read
    into metadata (design 11 section 3), its sources' evidence states beside it (section 6)
    and the prose's ``resources`` link-checked in the same per-speech budget. ``content_sha256``
    covers the text as sent."""
    speech = parse_speech(response)
    sees = getattr(getattr(agent, "provider", None), "sees_tools", False)
    research = getattr(agent, "last_research_status", None) if sees else None
    states, resources = evidence.check(speech.footer, resources, checker, research)
    message = create_message(
        agent_name=agent.name, content=speech.prose, state=state, resources=resources
    )
    meta = message["metadata"]
    meta.update(
        ledger_parse=speech.parse, content_sha256=hashlib.sha256(response.encode()).hexdigest()
    )
    if speech.footer is not None:
        meta["footer"] = speech.footer
        meta["evidence"] = states
    if speech.code:  # the seat's next instruction repeats the format with this code
        meta["footer_code"] = speech.code
    research_status = getattr(agent, "last_research_status", None)
    if research_status:
        meta["web_research"] = research_status
    return message


def letter_of(state: DebateState, name: str) -> Optional[str]:
    seat = state["agents"].get(name)
    return seat.get("letter") if seat else None


def with_room(state: DebateState, name: str, notes: list) -> list:
    """The ledger with the room's questions and flags this turn carries (design 11 4.3, 4.4)."""
    log, letter = list(state.get("ledger") or []), letter_of(state, name)
    return [*log, *room_entries(log, notes, letter, state["current_round"])] if letter else log


def ledgered(agent: Any, message: Any, state: DebateState, log: list) -> list:
    """The ledger after an accepted speech: its footer applied item by item, and the duties its
    instruction listed recorded, so a broken footer is no way out of one (design 11 4.2). What
    the footer left out of its stage's ask is stored as ``ledger_misses`` (section 5)."""
    told = list(getattr(agent, "last_obligations", None) or [])
    meta = message["metadata"]
    meta["obligations"] = told
    stage = getattr(message["stage"], "value", message["stage"])
    meta["ledger_misses"] = misses(stage, meta.get("footer"), told)
    letter = letter_of(state, agent.name)
    if not letter:
        return log
    active = [str(a.get("letter")) for a in state["agents"].values() if a["is_active"]]
    footer = meta.get("footer")
    if footer is not None:  # claims and replies carry their sources with the measured states
        footer = {**footer, "sources": meta["evidence"]}
    new, meta["ledger_dropped"] = apply_footer(
        log, letter, message["round_number"], stage, footer, told, active
    )
    return [*log, *new]


def human_interrupt_message(raw: str, state: DebateState):
    """A human interrupt as a transcript message.

    The transcript keeps the human's own words, in the debate's language;
    get_debate_history fences them as data when it builds a prompt.
    """
    message = create_message(agent_name="Human", content=raw, state=state)
    message["metadata"]["interrupt"] = True
    return message


def room_messages(notes: list, state: DebateState) -> list:
    """Interventions from the room as transcript messages, in their order, each with its sender."""
    messages = []
    for note in notes:
        message = human_interrupt_message(note["text"], state)
        message["metadata"].update(
            sender=note["sender"], kind=note["kind"], intervention_id=note["id"]
        )
        messages.append(message)
    return messages


def room_context(notes: list) -> Optional[str]:
    """What the next speaker is handed; ProviderAgent fences it as untrusted input."""
    if not notes:
        return None
    lines = [f"{n['sender']} ({n['kind']}): {n['text']}" for n in notes]
    return "People in the room said, in this order:\n" + "\n".join(lines)


def precheck_speech(agent_name: str, message_gateway: Optional[Any]) -> Optional[Command]:
    """Pause/stop pre-checks shared by the speech paths.

    Returns the terminate Command when the debate must abort before the
    agent speaks (stop requested while paused, or a stop already pending),
    None when the agent may speak.
    """
    if not message_gateway:
        return None
    if message_gateway.wait_if_paused():
        print_info("Stop requested while paused, terminating debate")
        return stop_termination_command()
    if message_gateway.check_stop():
        print_info("Stop requested, terminating debate")
        return stop_termination_command()
    return None


def failed_speech_command(
    agent: Any, state: DebateState, consumed_human_messages: list, ledger: Optional[list] = None
) -> Command[Any]:
    """Record a failed speech in the debate language and count it for the circuit.

    *consumed_human_messages* are human messages already taken off the
    gateway; they still reach the transcript, ahead of the failure line.
    *ledger* holds the room's questions and flags that turn carried.
    """
    agent_name = agent.name
    error_message = create_message(
        agent_name=agent_name,
        content=tr("transcript.speech_failed", state_lang(state)),
        state=state,
    )
    error_message["metadata"]["speech_failed"] = True  # the text is in the debate language
    if getattr(agent, "last_error_code", None):  # e.g. SPEECH_TOO_LONG, for the stored event
        error_message["metadata"]["error_code"] = agent.last_error_code
    research_status = getattr(agent, "last_research_status", None)
    if research_status:
        error_message["metadata"]["web_research"] = research_status

    # Circuit breaker: after MAX_CONSECUTIVE_FAILURES in a row,
    # deactivate the agent so the moderator stops selecting it.
    updated_agents = state["agents"].copy()
    circuit_opened = False
    recovery_probe_failed = False
    if agent_name in updated_agents:
        agent_state = updated_agents[agent_name]
        failures = agent_state.get("consecutive_failures", 0) + 1
        agent_state["consecutive_failures"] = failures
        recovery_probe_failed = agent_state.get("circuit_state", "closed") == "half_open"
        circuit_opened = failures >= MAX_CONSECUTIVE_FAILURES or recovery_probe_failed
        if circuit_opened:
            agent_state["circuit_state"] = "open"
            agent_state["circuit_reopen_round"] = state.get("current_round", 0) + 1
            agent_state["is_active"] = False

    new_messages = append_messages(state, *consumed_human_messages, error_message)
    if circuit_opened:
        lang = state_lang(state)
        if recovery_probe_failed:
            reason = tr("transcript.circuit.probe_failed", lang)
        else:
            reason = tr("transcript.circuit.failures", lang, n=MAX_CONSECUTIVE_FAILURES)
        print_warning(f"Agent circuit opened ({reason})")
        new_messages.append(
            create_message(
                agent_name="System",
                content=tr("transcript.circuit.open", lang, name=agent_name, reason=reason),
                state=state,
            )
        )

    update = {"messages": new_messages, "agents": updated_agents}
    if ledger is not None:
        update["ledger"] = ledger
    return Command(update=update, goto="moderator")

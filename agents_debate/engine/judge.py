"""Judge node: the judge seat on a debater CLI (B19)."""

import json
import logging
import re
import threading
from typing import Any, Dict, Literal, Mapping, Optional, Tuple

from langgraph.types import Command

from agents_debate.agents.provider_agent import INSTRUCTION_CHARS
from agents_debate.core.state import (
    DebateState,
    MessageRole,
    create_message,
    history_entries,
)
from agents_debate.engine.termination import measured_consensus
from agents_debate.i18n import state_lang, tr, tr_n
from agents_debate.protocol.ledger import (
    blind_spots_text,
    close,
    evidence_text,
    judge_entries,
    ledger_items,
)
from agents_debate.protocol.result import positions_text
from agents_debate.providers.base import AgentProvider, enforce_agent_result_contract
from agents_debate.prompts import CONCLUSION_PROMPT_TEMPLATE, JUDGE_SYSTEM_PROMPT
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import print_conclusion, print_info
from agents_debate.utils.prompt_boundary import decision_brief_block, external_input_block

logger = logging.getLogger(__name__)


#: The honest "no synthesis" line (B19), English; a debate gets it in its own language.
NO_SYNTHESIS_LINE = tr("transcript.judge.no_synthesis", "en")
#: A judge call that fails is tried once more before the debate has no synthesis.
JUDGE_ATTEMPTS = 2
_FOOTER_KEYS = {"recommendation", "confidence", "decisive_claims", "blind_spots"}
_CLAIM_LABEL = re.compile(r"[A-H][1-9][0-9]?")
_MAX_VERDICT_CHARS = 8000


def no_synthesis(reason: str) -> Dict[str, Any]:
    """The ``synthesis`` shape when no verdict exists; nothing in it is decided."""
    return {
        "method": "none",
        "text": None,
        "recommendation": None,
        "confidence": None,
        "decisive_claims": [],
        "decided": False,
        "reason": reason,
    }


def synthesis_of(state: Mapping[str, Any]) -> Dict[str, Any]:
    """The synthesis the judge stored on its message, or JUDGE_ABSENT when it never spoke."""
    for msg in reversed(state.get("messages", [])):
        if msg.get("agent_name") == "Judge":
            synthesis = (msg.get("metadata") or {}).get("synthesis")
            if isinstance(synthesis, dict):
                return synthesis
    return no_synthesis("JUDGE_ABSENT")


def judge_model_of(state: Mapping[str, Any]) -> Optional[str]:
    """The model the judge was started with, as its message kept it (None: the CLI's own
    default); None too when the judge node never ran, for then no judge was started (ADENG-1)."""
    for msg in reversed(state.get("messages", [])):
        if msg.get("agent_name") == "Judge":
            model = (msg.get("metadata") or {}).get("judge_model")
            return model if isinstance(model, str) else None
    return None


def has_accepted_speech(state: Mapping[str, Any]) -> bool:
    """Whether a seat of this debate had a speech accepted: a transcript line with the agent
    role, written by a seat, that is not a failed speech. A failed speech is such a line too
    (ADENG-4), and the room's notes and the engine's notices carry names of their own."""
    agents = state.get("agents") or {}
    return any(
        m.get("role") == MessageRole.AGENT
        and m.get("agent_name") in agents
        and not (m.get("metadata") or {}).get("speech_failed")
        for m in state.get("messages") or []
    )


def _short_text(value: Any, limit: int) -> bool:
    return isinstance(value, str) and 1 <= len(value) <= limit


def _valid_blind_spot(spot: Any) -> bool:
    if not isinstance(spot, dict) or not set(spot) <= {"text", "basis"}:
        return False
    basis = spot.get("basis", [])
    return (
        _short_text(spot.get("text"), 600)
        and isinstance(basis, list)
        and len(basis) <= 4
        and all(isinstance(item, str) and len(item) <= 8 for item in basis)
    )


def valid_judge_footer(footer: Any) -> bool:
    """True when ``footer`` matches judge-footer/1 (design 11, section 7)."""
    if not isinstance(footer, dict) or not set(footer) <= _FOOTER_KEYS:
        return False
    confidence = footer.get("confidence")
    claims = footer.get("decisive_claims", [])
    spots = footer.get("blind_spots", [])
    return (
        _short_text(footer.get("recommendation"), 600)
        and isinstance(confidence, (int, float))
        and not isinstance(confidence, bool)
        and 0 <= confidence <= 1
        and isinstance(claims, list)
        and len(claims) <= 8
        and all(isinstance(c, str) and _CLAIM_LABEL.fullmatch(c) for c in claims)
        and isinstance(spots, list)
        and len(spots) <= 5
        and all(_valid_blind_spot(spot) for spot in spots)
    )


def parse_judge_output(output: str) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Split the judge's answer into prose and its JSON footer (None when broken).

    The footer is the last fenced ```json block and nothing may follow it.
    """
    output = output.strip()
    start = output.rfind("```json")
    body = output[start + len("```json") :].strip() if start >= 0 else ""
    if not body.endswith("```"):
        return output, None
    try:
        footer = json.loads(body[:-3])
    except ValueError:
        return output, None
    if not valid_judge_footer(footer):
        return output, None
    return output[:start].strip(), footer


def _last_position_line(state: DebateState, agent_name: str, lang: str) -> str:
    """One-line version of an agent's last statement."""
    for msg in reversed(state["messages"]):
        if msg.get("agent_name") == agent_name and msg.get("role") == MessageRole.AGENT:
            first_line = next(
                (line.strip() for line in msg["content"].splitlines() if line.strip()), ""
            )
            if len(first_line) > 140:
                first_line = first_line[:137] + "..."
            return first_line or tr("transcript.facts.empty_statement", lang)
    return tr("transcript.facts.no_statement", lang)


def build_computed_facts(state: DebateState, consensus: Optional[float]) -> str:
    """Facts computed from the transcript, shown under the "no synthesis" line.

    Every line is computed: per-agent stance, speech count, one-line last
    position, rounds, termination reason, measured overlap. None of it is a
    recommendation (plan M5.3, B19).
    """
    lang = state_lang(state)
    termination = state.get("termination_status", {})
    code = termination.get("code")
    max_rounds = state.get("config", {}).get("termination", {}).get("max_rounds")
    reason = (
        tr(f"transcript.termination.{code}", lang, max_rounds=max_rounds)
        if code
        else termination.get("reason") or tr("transcript.termination.unknown", lang)
    )
    lines = [
        tr(
            "transcript.facts.summary",
            lang,
            topic=state["topic"],
            rounds=state["current_round"],
            messages=len(state["messages"]),
        ),
        tr("transcript.facts.termination", lang, reason=reason),
        tr("transcript.facts.positions", lang),
    ]
    for name, agent_state in state["agents"].items():
        stance = agent_state.get("stance")
        stance = getattr(stance, "value", stance)
        count = tr_n("transcript.facts.speeches", agent_state.get("speaks_count", 0), lang)
        lines.append(
            tr(
                "transcript.facts.position",
                lang,
                name=name,
                stance=tr(f"transcript.stance.{stance}", lang),
                count=count,
                position=_last_position_line(state, name, lang),
            )
        )
    if consensus is None:
        lines.append(tr("transcript.facts.overlap_unmeasured", lang))
    else:
        lines.append(tr("transcript.facts.overlap", lang, percent=f"{consensus:.0%}"))
    return "\n".join(lines)


def _decided_text(prose: str, footer: Dict[str, Any], lang: str) -> str:
    """The judge's verdict as the transcript and terminal show it."""
    lines = [prose, "", tr("transcript.judge.recommendation", lang, text=footer["recommendation"])]
    lines.append(tr("transcript.judge.confidence", lang, percent=f"{footer['confidence']:.0%}"))
    spots = footer.get("blind_spots", [])
    if spots:
        lines += [tr("transcript.judge.blind_spots", lang)] + [f"- {s['text']}" for s in spots]
    return "\n".join(lines).strip()


#: Over the cap, the parts of the judge's instruction give way in this order (I-079): the
#: transcript's oldest entries first, then the end of the blind spots, of the evidence table and
#: of the ledger, which the verdict's decisive claims name, and the final positions last (I-096):
#: at most eight lines of under a thousand characters, which the cap reaches only after every
#: other part is gone. The end of the blind spots is the hub's own, which close the list and
#: repeat the ledger's text, so a room's flag stays longer. Each part of ``_PART``: which end is
#: left out, the noun of its count (one, many), what it is part of, and what its block says when
#: the debate has none of it.
_GIVES_WAY = ("history", "blind_spots", "evidence", "ledger", "positions")
_PART = {
    "history": ("the oldest {n}", "entry", "entries", "of the transcript", "(No discussion record yet)"),
    "blind_spots": ("the last {n}", "line", "lines", "of the blind spots", "(none)"),
    "evidence": ("the last {n}", "line", "lines", "of the evidence table", "(none)"),
    "ledger": ("the last {n}", "item", "items", "of the claim ledger", "(empty)"),
    "positions": ("the last {n}", "line", "lines", "of the final positions", "(none)"),
}  # fmt: skip
#: What a block holds when the cap took all of it.
_LEFT_OUT = "(left out: see the line above)"


def _drop(sizes: list[int], over: int, oldest: bool) -> int:
    """How many items to leave out from the front (``oldest``) or from the end, so that at least
    ``over`` characters go with them: every one of them when all of them are not enough."""
    order = sizes if oldest else sizes[::-1]
    gone = count = 0
    for size in order:
        if gone >= over:
            break
        gone += size
        count += 1
    return count


def build_judge_instruction(state: DebateState) -> str:
    """The judge's instruction (design 11 section 7): the topic, the brief, the transcript, the
    stances, each seat's final position, the closed ledger, the evidence table and the blind
    spots, every agent- or person-written part fenced; then its duties. The whole stays within
    ``INSTRUCTION_CHARS``, the debaters' cap: over it, parts give way in the order of
    ``_GIVES_WAY`` and the instruction names each part it leaves out, never silently (I-079). The
    topic (2,000 characters), the brief (20,000) and the stances (8 seats × 3,080) are bounded by
    the config, so what gives way always brings the instruction under the cap."""
    ledger = list(state.get("ledger") or [])
    closed = ledger + close(ledger)
    lang = state_lang(state)
    # The transcript's entries in one call (I-113), the list ``get_debate_history`` joins: one entry
    # per message, whatever line breaks its text holds. Not that function's own string, which for no
    # message is its fixed line: an empty list leaves the line to ``block`` and nothing for the cap to cut.
    items: Dict[str, list] = {
        "history": history_entries(state["messages"]),
        "positions": positions_text(state["messages"], state["agents"]),
        "ledger": ledger_items(closed),
        "evidence": evidence_text(closed).splitlines(),
        "blind_spots": blind_spots_text(closed).splitlines(),
    }
    left_out: Dict[str, int] = {}
    stances_summary = []
    for name, agent_state in state["agents"].items():
        stance_desc = {"support": "Support", "oppose": "Oppose", "neutral": "Neutral"}.get(
            agent_state["stance"], agent_state["stance"]
        )
        seat = f"seat {agent_state['letter']}, " if agent_state.get("letter") else ""
        stances_summary.append(f"- {name}: {seat}{stance_desc} ({agent_state['role']})")

    def block(part: str) -> str:
        """A part as a fenced input, with the hub's line above it when the cap left part out."""
        text = "\n".join(items[part]) or (_LEFT_OUT if part in left_out else _PART[part][4])
        note = ""
        if part in left_out:
            n = left_out[part]
            count = (
                f"{_PART[part][0].format(n=n)} {_PART[part][1 if n == 1 else 2]} {_PART[part][3]}"
            )
            note = (
                f"[... cut, to keep this instruction within its cap of {INSTRUCTION_CHARS:,}"
                f" characters: {count}]\n"
            )
        return note + external_input_block(text)

    def render() -> str:
        return CONCLUSION_PROMPT_TEMPLATE.format(
            topic=external_input_block(state["topic"]),
            decision_brief=(
                decision_brief_block(state.get("description") or "")
                if state.get("description")
                else "(No decision brief supplied; summarize the debate topic directly.)"
            ),
            history=block("history"),
            stances=external_input_block("\n".join(stances_summary)),
            positions=block("positions"),
            ledger=block("ledger"),
            evidence=block("evidence"),
            blind_spots=block("blind_spots"),
            language_rule=tr("prompt.rule.judge_language", lang),
        )

    instruction = render()
    for part in _GIVES_WAY:
        while len(instruction) > INSTRUCTION_CHARS and items[part]:
            sizes = [len(item) + 1 for item in items[part]]
            n = _drop(sizes, len(instruction) - INSTRUCTION_CHARS, part == "history")
            items[part] = items[part][n:] if part == "history" else items[part][:-n]
            left_out[part] = left_out.get(part, 0) + n
            instruction = render()
    return instruction


class JudgeNode:
    """Judge Node

    The judge is a seat on the debate's own agent CLI with web search off
    (B19). It is given one instruction (:func:`build_judge_instruction`): fenced
    parts, bounded like a debater's. It writes a verdict with a JSON footer; the
    node stores the fixed ``synthesis`` shape on the Judge message. With no
    verdict the message is the honest "no synthesis" line plus computed facts,
    never a template.
    """

    def __init__(
        self,
        provider: Optional[AgentProvider],
        stop: Optional[threading.Event] = None,
    ):
        self.provider = provider
        self.stop = stop  # the run's stop; the runner's cancel kills the call in flight

    def _stopped(self) -> bool:
        return self.stop is not None and self.stop.is_set()

    def _ask_judge(self, prompt: str) -> Optional[str]:
        """The judge CLI's answer, or None after JUDGE_ATTEMPTS failures or a stop."""
        provider = self.provider
        if provider is None:
            return None
        for _ in range(JUDGE_ATTEMPTS):
            if self._stopped():
                return None
            try:
                result = enforce_agent_result_contract(
                    provider.call_agent(prompt, system_prompt=JUDGE_SYSTEM_PROMPT)
                )
            except Exception:
                log_failure(logger, "Judge CLI call raised")
                continue
            if result.success:
                return result.result
            print_info("[Judge] Judge CLI call failed; exception details omitted")
        return None

    def __call__(self, state: DebateState) -> Command[Literal["__end__"]]:
        """Run the judge seat and store its synthesis on the Judge message."""
        print_info("Judge is analyzing debate content...")
        consensus = measured_consensus(state)

        output = None
        started = False  # whether the judge CLI was asked (its model is the one it started with)
        if self._stopped():
            reason = "STOPPED"  # a stop ends the debate with no synthesis (design 10)
        elif not has_accepted_speech(state):
            reason = "NO_SPEECHES"
        elif self.provider is None:
            reason = "JUDGE_ABSENT"
        else:
            started = True
            output = self._ask_judge(build_judge_instruction(state))
            reason = "STOPPED" if self._stopped() else "JUDGE_FAILED"

        blind_spots: list = []
        if output is None:
            synthesis = no_synthesis(reason)
            no_synthesis_line = tr("transcript.judge.no_synthesis", state_lang(state))
            if reason == "STOPPED":  # ruling F19: a stop is said in the catalogue's words
                stopped = tr("speech_outcome.STOPPED", state_lang(state))
                no_synthesis_line = f"{stopped} {no_synthesis_line}"
            conclusion = f"{no_synthesis_line}\n\n{build_computed_facts(state, consensus)}"
        else:
            prose, footer = parse_judge_output(output)
            text = prose[:_MAX_VERDICT_CHARS] or None
            synthesis = no_synthesis("JUDGE_FOOTER") | {"method": "judge_seat", "text": text}
            conclusion = prose
            if footer is not None:
                conclusion = _decided_text(prose, footer, state_lang(state))
                # What the verdict rests on is a claim of the ledger the judge was shown, as a
                # debater's labels are checked against it; a label that names none is dropped (ADENG-8).
                shown = {
                    entry.get("label")
                    for entry in state.get("ledger") or []
                    if entry.get("type") == "claim.added"
                }
                synthesis.update(
                    recommendation=footer["recommendation"],
                    confidence=footer["confidence"],
                    decisive_claims=[
                        label for label in footer.get("decisive_claims", []) if label in shown
                    ],
                    decided=True,
                    reason=None,
                )
                blind_spots = [
                    {"source": "judge_note", "text": spot["text"], "basis": spot.get("basis", [])}
                    for spot in footer.get("blind_spots", [])
                ]

        print_conclusion(conclusion, consensus)
        conclusion_message = create_message(
            agent_name="Judge", content=conclusion, state=state, role=MessageRole.MODERATOR
        )
        # The model the judge was started with (None: the CLI's own default), so the result
        # names the model the verdict was written on, not a seat's (ADENG-1); None when the node
        # started no judge (a stop, no accepted speech, no judge seat), as the API's own stop
        # names none (ADENG-23).
        conclusion_message["metadata"] = {
            "synthesis": synthesis,
            "blind_spots": blind_spots,
            "judge_model": getattr(self.provider, "model", None) if started else None,
        }
        # The ledger closes after the last round; the judge's notes join it as blind spots.
        ledger = list(state.get("ledger") or [])
        ledger += close(ledger) + judge_entries(blind_spots)
        return Command(
            update={"messages": state["messages"] + [conclusion_message], "ledger": ledger},
            goto="__end__",
        )

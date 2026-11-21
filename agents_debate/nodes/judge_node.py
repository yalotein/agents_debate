"""Judge Node - the judge seat on a debater CLI (B19)"""

import json
import logging
import re
from typing import Any, Dict, Literal, Mapping, Optional, Tuple

from langgraph.types import Command

from agents_debate.core.state import (
    DebateState,
    MessageRole,
    create_message,
    get_debate_history,
)
from agents_debate.i18n import state_lang, tr, tr_n
from agents_debate.nodes.moderator_node import ModeratorNode
from agents_debate.providers.base import AgentProvider, enforce_agent_result_contract
from agents_debate.prompts import CONCLUSION_PROMPT_TEMPLATE, JUDGE_SYSTEM_PROMPT
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import print_conclusion, print_info
from agents_debate.utils.prompt_boundary import decision_brief_block, external_input_block

logger = logging.getLogger(__name__)


def measured_consensus(state: DebateState) -> Optional[float]:
    """Round-vocabulary overlap of the last round, or None when unmeasurable.

    The overlap needs two consecutive rounds that both carry debater
    vocabulary. Round 1, an empty final round, or an aborted debate has no
    round-overlap value to report — callers must say "not measured" instead
    of printing a fabricated 0% (plan M5.3; review H-04).
    """
    round_number = state["current_round"]
    if round_number < 2:
        return None
    if not ModeratorNode.round_vocabulary(state, round_number):
        return None
    if not ModeratorNode.round_vocabulary(state, round_number - 1):
        return None
    return ModeratorNode.round_overlap(state, round_number)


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
    """The judge's verdict as the transcript, terminal and Feishu show it."""
    lines = [prose, "", tr("transcript.judge.recommendation", lang, text=footer["recommendation"])]
    lines.append(tr("transcript.judge.confidence", lang, percent=f"{footer['confidence']:.0%}"))
    spots = footer.get("blind_spots", [])
    if spots:
        lines += [tr("transcript.judge.blind_spots", lang)] + [f"- {s['text']}" for s in spots]
    return "\n".join(lines).strip()


class JudgeNode:
    """Judge Node

    The judge is a seat on the debate's own agent CLI with web search off
    (B19). It writes a verdict with a JSON footer; the node stores the fixed
    ``synthesis`` shape on the Judge message. With no verdict the message is
    the honest "no synthesis" line plus computed facts, never a template.
    Every outcome is posted to Feishu when configured.
    """

    def __init__(
        self,
        provider: Optional[AgentProvider],
        feishu_chat_id: Optional[str] = None,
        feishu_bot_manager=None,
        memory_client=None,
        message_gateway=None,
    ):
        self.provider = provider
        self.feishu_chat_id = feishu_chat_id
        self.feishu_bot_manager = feishu_bot_manager
        self.memory_client = memory_client
        self.message_gateway = message_gateway
        self._current_bot_index = 0  # Round-robin through available bots

    def _close_memory_investigation(self, conclusion: Optional[str]) -> None:
        """Persist a decided verdict and close the agents_memory investigation.

        Guarded: memory is optional, and a memory outage in the judge must
        never lose the conclusion itself (plan M5.1). Not gated on ``enabled``:
        the client tries the final write once even after earlier failures.
        """
        if not self.memory_client:
            return
        try:
            self.memory_client.close_investigation(conclusion, decided=True)
        except Exception:
            print_info("[Judge] Memory investigation close failed; exception details omitted")
            log_failure(logger, "Judge memory investigation close failed")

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
        except Exception:
            print_info("[Judge] Feishu send failed; exception details omitted")
            log_failure(logger, "Judge Feishu send failed")

    def _stopped(self) -> bool:
        return self.message_gateway is not None and self.message_gateway.check_stop()

    def _ask_judge(self, prompt: str) -> Optional[str]:
        """The judge CLI's answer, or None after JUDGE_ATTEMPTS failures or a stop."""
        for _ in range(JUDGE_ATTEMPTS):
            if self._stopped() or self.provider is None:
                return None
            try:
                result = enforce_agent_result_contract(
                    self.provider.call_agent(prompt, system_prompt=JUDGE_SYSTEM_PROMPT)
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
        if self._stopped():
            reason = "STOPPED"  # a stop ends the debate with no synthesis (design 10)
        elif not any(m.get("role") == MessageRole.AGENT for m in state["messages"]):
            reason = "NO_SPEECHES"
        elif self.provider is None:
            reason = "JUDGE_ABSENT"
        else:
            output = self._ask_judge(self._prompt(state))
            reason = "STOPPED" if self._stopped() else "JUDGE_FAILED"

        blind_spots: list = []
        if output is None:
            synthesis = no_synthesis(reason)
            no_synthesis_line = tr("transcript.judge.no_synthesis", state_lang(state))
            conclusion = f"{no_synthesis_line}\n\n{build_computed_facts(state, consensus)}"
        else:
            prose, footer = parse_judge_output(output)
            text = prose[:_MAX_VERDICT_CHARS] or None
            synthesis = no_synthesis("JUDGE_FOOTER") | {"method": "judge_seat", "text": text}
            conclusion = prose
            if footer is not None:
                conclusion = _decided_text(prose, footer, state_lang(state))
                synthesis.update(
                    recommendation=footer["recommendation"],
                    confidence=footer["confidence"],
                    decisive_claims=footer.get("decisive_claims", []),
                    decided=True,
                    reason=None,
                )
                blind_spots = [
                    {"source": "judge_note", "text": spot["text"], "basis": spot.get("basis", [])}
                    for spot in footer.get("blind_spots", [])
                ]

        # Only a decided verdict reaches memory, and never when it may quote a human.
        has_human = any(a.get("is_human") for a in state["agents"].values())
        memory_text = conclusion if synthesis["decided"] and not has_human else None

        print_conclusion(conclusion, consensus)
        self._send_to_feishu(conclusion)
        self._close_memory_investigation(memory_text)
        conclusion_message = create_message(
            agent_name="Judge", content=conclusion, state=state, role=MessageRole.MODERATOR
        )
        conclusion_message["metadata"] = {"synthesis": synthesis, "blind_spots": blind_spots}
        return Command(
            update={"messages": state["messages"] + [conclusion_message]}, goto="__end__"
        )

    @staticmethod
    def _prompt(state: DebateState) -> str:
        """The conclusion prompt; every agent- or person-written part is fenced."""
        stances_summary = []
        for name, agent_state in state["agents"].items():
            stance_desc = {"support": "Support", "oppose": "Oppose", "neutral": "Neutral"}.get(
                agent_state["stance"], agent_state["stance"]
            )
            stances_summary.append(f"- {name}: {stance_desc} ({agent_state['role']})")
        return CONCLUSION_PROMPT_TEMPLATE.format(
            topic=external_input_block(state["topic"]),
            decision_brief=(
                decision_brief_block(state.get("description") or "")
                if state.get("description")
                else "(No decision brief supplied; summarize the debate topic directly.)"
            ),
            history=external_input_block(get_debate_history(state)),
            stances=external_input_block("\n".join(stances_summary)),
            language_rule=tr("prompt.rule.judge_language", state_lang(state)),
        )

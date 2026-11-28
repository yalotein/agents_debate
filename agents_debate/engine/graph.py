"""Debate set-up: agents, providers, the judge seat and the LangGraph graph."""

import logging
import threading
import uuid
from typing import Any, Callable, Dict, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph
from langchain_core.runnables import RunnableLambda

from agents_debate.agents.base import BaseAgent
from agents_debate.agents.provider_agent import ProviderAgent, create_provider_agent
from agents_debate.core.config import DebateConfig
from agents_debate.core.state import DebateState
from agents_debate.engine import shutdown
from agents_debate.engine.judge import JudgeNode
from agents_debate.engine.moderator import ModeratorNode
from agents_debate.engine.speaker import create_agent_node
from agents_debate.providers import (
    AgentProvider,
    create_provider,
    provider_config_for,
    provider_kind,
)
from agents_debate.providers.offered import OFFERED_KINDS, OfferedProvider
from agents_debate.utils import citation_check
from agents_debate.utils.diagnostics import log_failure
from agents_debate.utils.display import print_info, print_success, print_warning

logger = logging.getLogger(__name__)


def graph_step_limit(agent_count: int, max_rounds: int) -> int:
    """LangGraph step budget from seats and rounds alone (design 10 section 6; RC-02).

    One round costs a moderator hop plus one hop per agent; the judge adds a few more.
    Doubling plus a constant keeps headroom. The runner's room interventions ride inside the
    next speech, so they cost no step, and each resume starts a fresh count.
    """
    return 2 * max(1, agent_count) * max(1, max_rounds) + 10


class DebateGraph:
    """Sets up one debate: seats, judge and the compiled graph.

    ``engine.run.DebateOrchestrator`` adds the one run lifecycle on top.
    """

    def __init__(
        self,
        config: Optional[DebateConfig] = None,
        provider_type: str = "claude_code",
    ):
        """Initialize orchestrator

        Args:
            config: Debate configuration, if None use default configuration
            provider_type: Provider type ("claude_code" or "codex")
        """
        self.config = config
        self.agents: Dict[str, BaseAgent] = {}
        self.graph: Any = None
        self.checkpointer = MemorySaver()
        self.judge_provider: Optional[AgentProvider] = None
        self.provider_type = provider_type
        # Set by a stop: the nodes end the rounds at the next check and the judge writes no
        # synthesis. setup() makes it every CLI's cancel, so it also kills the child in flight
        # (the runner replaces that cancel with its own).
        self.stop = threading.Event()
        # Replaced with a fresh id by setup(); see thread_config().
        self.thread_id = f"debate-{uuid.uuid4()}"
        # The runner's interventions for a seat at a turn boundary (runner/drive.py).
        self.room: Optional[Callable[[str], list]] = None
        # The runner seats a judge CLI also when no debater runs one (a judge seat; F20).
        self.judge_seat = False
        # Weak registry so signal/atexit reapers can find live debates.
        shutdown.register(self)

    def thread_config(self) -> Dict[str, Any]:
        """LangGraph config for this debate: its checkpoint thread and step budget."""
        agent_count = len(self.agents) or len(getattr(self.config, "agents", []) or [])
        max_rounds = self.config.termination.max_rounds if self.config else 5
        return {
            "configurable": {"thread_id": self.thread_id},
            "recursion_limit": graph_step_limit(agent_count, max_rounds),
        }

    def setup(
        self,
        config: DebateConfig,
        prebuilt_agents: Optional[Dict[str, Any]] = None,
        judge_model: Optional[str] = None,
    ) -> None:
        """Setup debate

        Args:
            config: Debate configuration
            prebuilt_agents: Optional pre-built agents to use instead of creating from config
            judge_model: The judge seat's own model (the runner hands it over: its config holds
                no judge), which overrides the shared one; None leaves what the config says
        """
        self.config = config
        self.agents = {}
        self.graph = None
        # One checkpoint thread per debate. A constant id meant two debates in
        # the same process shared a thread and read each other's state.
        self.thread_id = f"debate-{uuid.uuid4()}"

        # The judge is a seat on the debate's own CLI, web search off, default
        # sandbox (B19). Each seat runs its own CLI kind (AgentConfig.provider).
        # Readiness is probed once per distinct kind, before anything starts: a
        # logged-out CLI would fail every speech of that kind. Prebuilt seats
        # count by the CLI their provider runs; scripted test
        # seats run none, and the judge is then absent.
        self.judge_provider = None
        shared_config = config.provider_config or {}
        if prebuilt_agents is None:
            seat_kinds = {agent.provider or self.provider_type for agent in config.agents} - {
                *OFFERED_KINDS,
                "a2a",
            }  # answered from outside: no CLI here
        else:
            kinds = (provider_kind(getattr(a, "provider", None)) for a in prebuilt_agents.values())
            seat_kinds = {kind for kind in kinds if kind}
        if seat_kinds or self.judge_seat:
            judge_config = {
                **provider_config_for(
                    self.provider_type, shared_config, self.provider_type, judge_model
                ),
                "web_search": False,
            }
            self.judge_provider = create_provider(self.provider_type, **judge_config)
            for kind in [self.provider_type, *sorted(seat_kinds - {self.provider_type})]:
                probe = self.judge_provider
                if kind != self.provider_type:
                    probe = create_provider(
                        kind, **provider_config_for(kind, shared_config, self.provider_type)
                    )
                try:
                    ready, reason = probe.readiness()
                finally:
                    if probe is not self.judge_provider:
                        probe.cleanup()
                if not ready:
                    # Not `claude auth status`: it reads settings a debater never loads (F18).
                    how = (
                        "Codex CLI runs only where `AD_ENABLE_CODEX=1` is set and its read canary"
                        " printed REFUSED: `python tests/acceptance/scripts/"
                        "codex_debater_read_canary.py --confirm-live` prints that verdict"
                        " (ruling F35)"
                        if kind == "codex"
                        else "Install Claude Code CLI and give this process its login: "
                        "`claude login`, or CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_AUTH_TOKEN "
                        "in its environment"
                    )
                    raise RuntimeError(
                        f"provider_type={kind!r} is not ready. {how}. Details: {reason}."
                    )
                if kind == "claude_code":
                    # A login probe proves that a sandboxed debater can answer, not that its
                    # sandbox holds: the read canary (E13) is asked as the runner and `seat` ask
                    # it, once per process and CLI path, before any seat is started (ADSEC-3).
                    from ..runner.canary import REFUSED, WORD, read_canary

                    verdict, report = read_canary(getattr(probe, "claude_path", "claude"))
                    if verdict != REFUSED:
                        # The canary's report holds the CLI's own words, which can carry account
                        # metadata: they stay out of the error, as readiness keeps them out.
                        how = (
                            "Give this process its login: `claude login`, or CLAUDE_CODE_OAUTH_TOKEN "
                            "or ANTHROPIC_AUTH_TOKEN in its environment"
                            if "not logged in" in report[-1].lower()
                            else "`agents-debate runner` prints the canary's report"
                        )
                        raise RuntimeError(
                            f"provider_type={kind!r} is not ready. Its read canary printed "
                            f"{WORD[verdict]} and not REFUSED, so no debater is started (E13). "
                            f"{how}."
                        )

        # Create agents
        # Use prebuilt agents if provided, otherwise create from config
        if prebuilt_agents:
            self.agents = prebuilt_agents.copy()
            print_info(f"Using {len(self.agents)} prebuilt agents")
        else:
            for agent_config in config.agents:
                agent: BaseAgent
                kind = agent_config.provider or self.provider_type
                if kind in OFFERED_KINDS:  # the runner binds the offer to its turn rows
                    web_search = bool(shared_config.get("web_search", True))
                    agent = ProviderAgent(
                        name=agent_config.name,
                        persona=agent_config.role,
                        provider=OfferedProvider(kind, web_search=web_search),
                        stance=agent_config.stance,
                        system_rules=agent_config.system_rules,
                    )
                else:
                    # Create ProviderAgent on this seat's CLI kind and model
                    agent = create_provider_agent(
                        name=agent_config.name,
                        persona=agent_config.role,  # role as persona
                        stance=agent_config.stance,
                        provider_type=kind,
                        provider_config=provider_config_for(
                            kind, shared_config, self.provider_type, agent_config.model
                        ),
                        system_rules=agent_config.system_rules,
                    )

                self.agents[agent_config.name] = agent

        print_info(f"Created {len(self.agents)} agents")
        # An in-process stop kills the CLI child in flight; the runner swaps in its own cancel.
        for provider in [
            *(getattr(a, "provider", None) for a in self.agents.values()),
            self.judge_provider,
        ]:
            process = getattr(provider, "_process", None)
            if process is not None:
                process.cancel = self.stop

        # Build workflow graph
        self._build_workflow()

        print_success("Debate setup complete")

    def _build_workflow(self) -> None:
        """Build LangGraph workflow"""
        workflow = StateGraph(DebateState)

        # Add moderator node
        moderator = ModeratorNode()
        workflow.add_node("moderator", moderator)

        # Add judge node
        judge = JudgeNode(
            self.judge_provider,
            stop=self.stop,
        )
        workflow.add_node("judge_node", judge)

        # One shared citation checker per debate: its request budget and URL
        # cache bound the whole debate, not each agent (plan M5.2).
        if not citation_check.REQUESTS_AVAILABLE:
            print_warning(
                "requests not installed — citation existence checks off; resources stay format_valid-only"
            )
            citation_checker = None
        elif citation_check.citation_checking_enabled():
            citation_checker = citation_check.CitationChecker()
            print_info(
                "Citation existence checks on "
                f"(max {citation_check.DEFAULT_MAX_CHECKS} HEAD probes per speech)"
            )
        else:
            citation_checker = None
            print_info(
                f"Citation existence checks off ({citation_check.DISABLE_ENV_VAR} disabled); "
                "resources stay format_valid-only"
            )

        # Add agent nodes
        for agent_name, agent in self.agents.items():
            node_func = create_agent_node(
                agent, self.stop, citation_checker,
                room=lambda name: self.room(name) if self.room else [],
            )  # fmt: skip
            node_name = f"agent_{agent_name}"
            destinations = tuple(
                ["moderator", "judge_node"] + [f"agent_{name}" for name in self.agents]
            )
            workflow.add_node(
                node_name,
                RunnableLambda(node_func),
                destinations=destinations,
            )
        # No line per node here: a node is named after its seat, and a seat's name is not
        # for a runner's log (ADENG-2, providers/base.py).

        # Set entry point
        workflow.set_entry_point("moderator")

        # Compile graph
        try:
            self.graph = workflow.compile(checkpointer=self.checkpointer)
            print_info("Workflow graph built")
        except ValueError:
            log_failure(logger, "Graph validation failed")
            print_warning("Graph validation failed; exception details omitted")
            print_info(f"Nodes in graph: {len(workflow.nodes)}")  # counted: not named after seats
            raise

    def stop_all_providers(self) -> None:
        """Stop in-flight provider calls and release provider resources.

        Safe to call at any time (idempotent, skips agents without a
        provider). Signal handlers and run_debate's finally block call
        this so debater CLI subprocesses and scratch dirs do not outlive
        the host process (review 2026-10-04 H-31/M-05).
        """
        providers = [getattr(agent, "provider", None) for agent in self.agents.values()]
        for provider in providers + [self.judge_provider]:
            if provider is not None and hasattr(provider, "cleanup"):
                try:
                    provider.cleanup()
                except Exception:
                    print_warning("Failed to clean up provider; exception details omitted")
                    log_failure(logger, "Provider cleanup failed")

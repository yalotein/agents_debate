"""Debate set-up: agents, providers, the judge seat and the LangGraph graph."""

import logging
import uuid
from typing import Any, Callable, Dict, Optional, Union, cast

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph
from langchain_core.runnables import RunnableLambda

from agents_debate.agents.base import BaseAgent
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.agents.provider_agent import ProviderAgent, create_provider_agent
from agents_debate.core.config import MAX_INTERVENTIONS_PER_DEBATE, DebateConfig
from agents_debate.core.message_gateway import MessageGateway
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
from agents_debate.utils.memory import MemoryClient, create_memory_client

logger = logging.getLogger(__name__)


def graph_step_limit(agent_count: int, max_rounds: int) -> int:
    """LangGraph step budget from seats and rounds alone (design 10 section 6; RC-02).

    One round costs a moderator hop plus one hop per agent; the judge adds a few more.
    Doubling plus a constant keeps headroom. The runner's room interventions ride inside the
    next speech, so they cost no step, and each resume starts a fresh count.
    """
    return 2 * max(1, agent_count) * max(1, max_rounds) + 10


def graph_recursion_limit(agent_count: int, max_rounds: int) -> int:
    """The step budget of the in-process run (GUI, Feishu), whose gateway interrupts each
    cost about two steps (four kept); the gateway refuses any past
    MAX_INTERVENTIONS_PER_DEBATE. Goes with the gateway (plan row 6.5)."""
    return graph_step_limit(agent_count, max_rounds) + 4 * MAX_INTERVENTIONS_PER_DEBATE


class DebateGraph:
    """Sets up one debate: seats, judge, memory client and the compiled graph.

    ``engine.run.DebateOrchestrator`` adds the one run lifecycle on top.
    """

    def __init__(
        self,
        config: Optional[DebateConfig] = None,
        provider_type: str = "claude_code",
        message_gateway: Optional[MessageGateway] = None,
        feishu_chat_id: Optional[str] = None,
        feishu_bot_manager=None,
        bot_name_mapping: Optional[Dict[str, str]] = None,
        post_speech_delay: float = 3.0,
    ):
        """Initialize orchestrator

        Args:
            config: Debate configuration, if None use default configuration
            provider_type: Provider type ("claude_code" or "codex")
            message_gateway: Optional message gateway for human-in-the-loop
            feishu_chat_id: Optional Feishu group chat ID for sending messages
            feishu_bot_manager: Optional MultiFeishuBotManager for Feishu integration
            bot_name_mapping: Optional dict mapping bot names to display names (e.g., {"Bot_1": "支持者"})
            post_speech_delay: Delay in seconds after each bot speech (default 3.0)
        """
        self.config = config
        self.agents: Dict[str, Union[BaseAgent, HumanAgent]] = {}
        self.graph: Any = None
        self.checkpointer = MemorySaver()
        self.memory_client: Optional[MemoryClient] = None
        self.judge_provider: Optional[AgentProvider] = None
        self.provider_type = provider_type
        # One gateway per debate; run_debate makes it the process's current one.
        self.message_gateway = message_gateway or MessageGateway()
        self.feishu_chat_id = feishu_chat_id
        self.feishu_bot_manager = feishu_bot_manager
        self.bot_name_mapping = bot_name_mapping or {}
        self.post_speech_delay = post_speech_delay
        # Replaced with a fresh id by setup(); see thread_config().
        self.thread_id = f"debate-{uuid.uuid4()}"
        self._debate_active = False
        self._output_dir: Optional[str] = None  # run_debate's archive folder
        # The runner's interventions for a seat at a turn boundary (runner/drive.py).
        self.room: Optional[Callable[[str], list]] = None
        # The runner seats a judge CLI also when no debater runs one (a judge seat; F20).
        self.judge_seat = False
        # Weak registry so signal/atexit reapers can find live debates.
        shutdown.register(self)

    def thread_config(self) -> Dict[str, Any]:
        """LangGraph config for this debate.

        The GUI reads live messages from the checkpoint, so it must use the
        same thread id and recursion limit the run uses.
        """
        agent_count = len(self.agents) or len(getattr(self.config, "agents", []) or [])
        max_rounds = self.config.termination.max_rounds if self.config else 5
        return {
            "configurable": {"thread_id": self.thread_id},
            "recursion_limit": graph_recursion_limit(agent_count, max_rounds),
        }

    def export_partial_checkpoint(self) -> Optional[str]:
        """Export the latest committed graph state during process shutdown.

        This is intentionally best-effort: signal and interpreter-exit paths
        must preserve the original exit behavior even if checkpoint reading or
        archive writing fails.
        """
        if not self._debate_active or self.graph is None:
            return None
        try:
            snapshot = self.graph.get_state(self.thread_config())
            state = getattr(snapshot, "values", None)
            if not isinstance(state, dict) or not state.get("messages"):
                return None
            from agents_debate.utils.export import DebateExporter

            export_path = DebateExporter.export_to_json(
                cast(DebateState, state), aborted=True, output_dir=self._output_dir
            )
            return export_path if isinstance(export_path, str) else None
        except Exception:
            return None

    def get_display_name(self, bot_name: str) -> str:
        """Get display name for bot (with Chinese alias mapping)

        Args:
            bot_name: Internal bot name (e.g., "Bot_1")

        Returns:
            Display name (e.g., "支持者")
        """
        return self.bot_name_mapping.get(bot_name, bot_name)

    def get_internal_name(self, display_name: str) -> str:
        """Get internal name from display name (reverse mapping)

        Args:
            display_name: Display name (e.g., "支持者")

        Returns:
            Internal bot name (e.g., "Bot_1")
        """
        reverse_mapping = {v: k for k, v in self.bot_name_mapping.items()}
        return reverse_mapping.get(display_name, display_name)

    def setup(self, config: DebateConfig, prebuilt_agents: Optional[Dict[str, Any]] = None) -> None:
        """Setup debate

        Args:
            config: Debate configuration
            prebuilt_agents: Optional pre-built agents to use instead of creating from config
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
        # (the Feishu bots) count by the CLI their provider runs; scripted test
        # seats run none, and the judge is then absent.
        self.judge_provider = None
        shared_config = config.provider_config or {}
        if prebuilt_agents is None:
            seat_kinds = {
                agent.provider or self.provider_type
                for agent in config.agents
                if not agent.is_human
            } - set(
                OFFERED_KINDS
            )  # answered from outside: no CLI here
        else:
            kinds = (provider_kind(getattr(a, "provider", None)) for a in prebuilt_agents.values())
            seat_kinds = {kind for kind in kinds if kind}
        if seat_kinds or self.judge_seat:
            judge_config = {
                **provider_config_for(self.provider_type, shared_config, self.provider_type),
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
                    cli_name = "Codex CLI" if kind == "codex" else "Claude Code CLI"
                    login_check = "codex login status" if kind == "codex" else "claude auth status"
                    raise RuntimeError(
                        f"provider_type={kind!r} is not ready. "
                        f"Install and log in to {cli_name}, then check with "
                        f"`{login_check}`. Details: {reason}."
                    )

        # Create memory client (before agents, so agents can use it)
        self.memory_client = create_memory_client(config.model_dump())

        if self.memory_client and self.memory_client.enabled:
            print_info("Shared memory enabled (agents_memory)")
        else:
            print_info("Shared memory not enabled")

        # Create agents
        # Use prebuilt agents if provided, otherwise create from config
        if prebuilt_agents:
            self.agents = prebuilt_agents.copy()
            print_info(f"Using {len(self.agents)} prebuilt agents")
        else:
            for agent_config in config.agents:
                # Create different agent types based on configuration
                is_human = getattr(agent_config, "is_human", False)

                agent: Union[BaseAgent, HumanAgent]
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
                    agent.message_gateway = self.message_gateway
                elif is_human:
                    # Create human agent (no CLI needed)
                    agent = HumanAgent(
                        name=agent_config.name,
                        stance=agent_config.stance,
                        role=agent_config.role,
                        system_prompt=agent_config.system_prompt,
                        language=config.language,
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
                    # ProviderAgent checks whether a failed CLI call was
                    # interrupted or stopped; bind that check to this run.
                    agent.message_gateway = self.message_gateway

                self.agents[agent_config.name] = agent

            # Count agent types
        human_count = sum(1 for a in config.agents if getattr(a, "is_human", False))
        ai_count = len(config.agents) - human_count

        print_info(f"Created {len(self.agents)} agents (AI: {ai_count}, Human: {human_count})")

        # Build workflow graph
        self._build_workflow()

        print_success("Debate setup complete")

    def _build_workflow(self) -> None:
        """Build LangGraph workflow"""
        workflow = StateGraph(DebateState)

        # Add moderator node
        moderator = ModeratorNode(
            feishu_chat_id=self.feishu_chat_id,
            feishu_bot_manager=self.feishu_bot_manager,
            message_gateway=self.message_gateway,
        )
        workflow.add_node("moderator", moderator)

        # Add judge node
        judge = JudgeNode(
            self.judge_provider,
            feishu_chat_id=self.feishu_chat_id,
            feishu_bot_manager=self.feishu_bot_manager,
            memory_client=self.memory_client,
            message_gateway=self.message_gateway,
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
                f"(max {citation_check.DEFAULT_MAX_CHECKS} HEAD probes per debate)"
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
                agent, self.memory_client, self.message_gateway, citation_checker,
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
            print_info(f"Added node: {node_name}")

        # Set entry point
        workflow.set_entry_point("moderator")

        # Compile graph
        try:
            self.graph = workflow.compile(checkpointer=self.checkpointer)
            print_info("Workflow graph built")
        except ValueError:
            log_failure(logger, "Graph validation failed")
            # Print all nodes in graph to help debug
            print_warning("Graph validation failed; exception details omitted")
            print_info("Nodes in graph:")
            # Try to get node list
            try:
                nodes = list(workflow.nodes.keys())
                for node in nodes:
                    print_info(f"  - {node}")
            except AttributeError:
                print_warning("Unable to get node list")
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

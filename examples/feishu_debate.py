"""Feishu Debate Example

Demonstrates how to run a multi-agent debate with Feishu integration.
"""

import os
import argparse
import threading
import time
from dotenv import load_dotenv

from agents_debate.agents.feishu_provider_agent import create_feishu_provider_agent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.engine import DebateOrchestrator
from agents_debate.providers import create_provider
from agents_debate.providers.feishu_longpoll_client import DEFAULT_BOT_NAME_MAPPING
from agents_debate.providers.feishu_provider import MultiFeishuBotManager

MIN_FEISHU_DEBATE_BOTS = 2
DEFAULT_STANCE_BY_BOT = {
    "Bot_1": "support",
    "Bot_2": "oppose",
    "Bot_3": "neutral",
    "Bot_4": "neutral",
}
STANCE_BY_DISPLAY_NAME = {
    "支持者": "support",
    "反对者": "oppose",
    "中立者": "neutral",
    "研究员": "neutral",
}


def _resolve_bot_name_mapping(bot_manager):
    """Resolve participant labels from each configured Feishu app identity."""
    mapping = dict(DEFAULT_BOT_NAME_MAPPING)
    for index, provider in enumerate(bot_manager.get_all_bots().values(), start=1):
        internal_name = f"Bot_{index}"
        fallback = DEFAULT_BOT_NAME_MAPPING.get(internal_name, internal_name)
        lookup = getattr(provider, "get_bot_display_name", None)
        display_name = None
        if callable(lookup):
            try:
                display_name = lookup()
            except Exception as exc:
                print(
                    f"Warning: could not resolve Feishu display name for {internal_name} "
                    f"({type(exc).__name__}); using the default slot label"
                )
        mapping[internal_name] = display_name or fallback
    return mapping


def _stance_for_bot(internal_name, display_name):
    """Use the configured Feishu role name when choosing a debate stance."""
    return STANCE_BY_DISPLAY_NAME.get(
        " ".join(str(display_name).split()), DEFAULT_STANCE_BY_BOT.get(internal_name, "neutral")
    )


def _configured_max_rounds() -> int:
    """Read the bounded round count for live Feishu runs (default: 20)."""
    raw = os.getenv("DEBATE_MAX_ROUNDS", "20").strip()
    try:
        rounds = int(raw)
    except ValueError as exc:
        raise ValueError("DEBATE_MAX_ROUNDS must be an integer from 1 to 20") from exc
    if not 1 <= rounds <= 20:
        raise ValueError("DEBATE_MAX_ROUNDS must be an integer from 1 to 20")
    return rounds


def run_feishu_debate(bot_manager=None, bot_name_mapping=None):
    """Run a Feishu group debate on the architecture of record.

    Debaters are FeishuProviderAgents: local Claude Code or Codex CLI sessions
    that speak into the group. The judge runs on the same CLI; no model API
    key is used.
    """

    topic = os.getenv("DEBATE_TOPIC", "AI will surpass human intelligence within 10 years")
    description = os.getenv("DEBATE_DESCRIPTION", "").strip() or None
    provider_type = os.getenv("DEBATE_PROVIDER", "claude_code").strip().lower()
    if provider_type not in {"claude_code", "codex"}:
        print("Error: DEBATE_PROVIDER must be claude_code or codex")
        return 2
    provider_config = {}
    web_research = os.getenv("DEBATE_WEB_RESEARCH", "1").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }
    model = os.getenv("DEBATE_CLI_MODEL", "").strip()
    if model:
        provider_config["model"] = model
    provider_config["web_search"] = web_research
    provider_probe = create_provider(provider_type, **provider_config)
    ready, reason = provider_probe.readiness()
    provider_probe.cleanup()
    if not ready:
        print(f"Error: {provider_type} CLI is not ready: {reason}")
        return 2
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        return 2

    bot_manager = bot_manager or MultiFeishuBotManager.from_env()

    if not bot_manager.get_all_bots():
        print("Error: No Feishu bots configured")
        return 2

    bots = bot_manager.get_all_bots()
    bot_ids = list(bots.keys())

    if len(bot_ids) < MIN_FEISHU_DEBATE_BOTS:
        print("Error: At least 2 Feishu bots are required; no debate was started")
        return 2

    try:
        max_rounds = _configured_max_rounds()
    except ValueError as exc:
        print(f"Error: {exc}")
        return 2

    bot_name_mapping = bot_name_mapping or _resolve_bot_name_mapping(bot_manager)

    agents = []
    for i, bot_id in enumerate(bot_ids):
        bot_name = f"Bot_{i + 1}"
        agents.append(
            create_feishu_provider_agent(
                name=bot_name,
                feishu_provider=bots[bot_id],
                chat_id=chat_id,
                stance=_stance_for_bot(bot_name, bot_name_mapping.get(bot_name, bot_name)),
                role=f"{bot_name_mapping.get(bot_name, bot_name)} expert",
                provider_type=provider_type,
                provider_config=provider_config,
                post_speech_delay=3.0,
            )
        )

    agent_configs = [
        AgentConfig(name=agent.name, stance=agent.stance, role=agent.role) for agent in agents
    ]

    config = DebateConfig(
        topic=topic,
        description=description,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=max_rounds),
        shuffle_speakers=True,
        provider_config=provider_config,  # the judge takes the model; it never searches
    )

    orchestrator = DebateOrchestrator(
        provider_type=provider_type,  # the judge runs on the seats' CLI
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager,
        bot_name_mapping=bot_name_mapping,
        post_speech_delay=3.0,
    )

    orchestrator.setup(config, prebuilt_agents={agent.name: agent for agent in agents})

    print(f"Starting debate on: {topic}")
    print(f"Agents: {', '.join(a.name for a in agents)}")
    print(f"Feishu group: {chat_id}")
    print(
        f"Debaters are {provider_type} CLI sessions; live web research is "
        f"{'on' if web_research else 'off'}."
    )

    result = orchestrator.run_debate()

    print("\n=== Debate Results ===")
    print(result)


def run_with_longpoll():
    """Run debate with Feishu long connection mode

    This mode uses long polling to receive events from Feishu without needing
    a public webhook URL.
    """
    from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient

    # Get configuration from environment
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        return

    # Resolve app identities once and use the same order for senders and pollers.
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()
    if len(bots) < MIN_FEISHU_DEBATE_BOTS:
        print("Error: At least 2 Feishu bots are required for long-poll debates")
        return

    bot_name_mapping = _resolve_bot_name_mapping(bot_manager)
    bot_configs = [
        {
            "app_id": provider.app_id,
            "app_secret": provider.app_secret,
            "encrypt_key": provider.encrypt_key,
            "verification_token": provider.verification_token,
        }
        for provider in bots.values()
    ]
    longpoll_client = MultiFeishuLongPollClient(bot_configs, bot_name_mapping=bot_name_mapping)

    print("Starting one long-poll reader in background...")
    print(f"Monitoring chat: {chat_id}")

    # Start polling in background thread
    poll_thread = threading.Thread(
        target=longpoll_client.start_polling_all,
        args=(chat_id, 1),  # one-second, incremental history polling
        daemon=True,
    )
    poll_thread.start()

    # Wait a moment for polling to start
    time.sleep(2)

    # Now run the debate
    print("Starting debate...")
    print("Note: @mentions will be detected via long polling (3s delay)")
    run_feishu_debate(bot_manager=bot_manager, bot_name_mapping=bot_name_mapping)


def run_webhook_only():
    """Run the webhook receiver and debate in one process.

    The gateway and active provider process are process-local. Running this
    receiver separately from the debate cannot deliver live interrupts.
    """

    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        return

    bot_manager = MultiFeishuBotManager.from_env()
    if len(bot_manager.get_all_bots()) < MIN_FEISHU_DEBATE_BOTS:
        print("Error: At least 2 Feishu bots are required for webhook debates")
        return

    try:
        import uvicorn
    except ImportError:
        print("Error: webhook mode requires uvicorn; install agents-debate[server]")
        return

    from agents_debate.server.webhook_server import create_app

    # Load verification tokens
    verification_tokens = {}
    for i in range(1, 5):
        token = os.getenv(f"FEISHU_VERIFICATION_TOKEN_{i}")
        if token:
            verification_tokens[f"bot_{i-1}"] = token

    # Keep webhook mentions aligned with each credential's actual Feishu bot.
    bot_name_mapping = _resolve_bot_name_mapping(bot_manager)

    app = create_app(
        bot_manager=bot_manager,
        verification_tokens=verification_tokens,
        bot_name_mapping=bot_name_mapping,
        strict_bot_tokens=True,
    )
    host = os.getenv("WEBHOOK_HOST", "127.0.0.1")
    port = int(os.getenv("WEBHOOK_PORT", "8080"))
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="info"))
    server_thread = threading.Thread(target=server.run, name="feishu-webhook", daemon=True)
    server_thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and server_thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        if not server.started:
            raise RuntimeError("Feishu webhook server did not start within 10 seconds")
        print(f"Webhook receiver and debate share this process ({host}:{port}).")
        run_feishu_debate(bot_manager=bot_manager)
    finally:
        server.should_exit = True
        server_thread.join(timeout=10)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", nargs="?", choices=("debate", "webhook", "longpoll"), default="debate"
    )
    parser.add_argument("--confirm-live", action="store_true")
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print("No Feishu activity started. Re-run with --confirm-live to authorize live activity.")
        return 2

    load_dotenv()
    # This entry point can host Uvicorn and an active debate in the same
    # process. Keep SIGINT/SIGTERM cleanup bounded so a stuck archive/provider
    # shutdown cannot prevent the service process from exiting.
    from agents_debate.engine import install_signal_reapers

    install_signal_reapers()
    if args.mode == "webhook":
        run_webhook_only()
    elif args.mode == "longpoll":
        run_with_longpoll()
    else:
        print("Starting Feishu debate...")
        result = run_feishu_debate()
        if isinstance(result, int):
            return result
        if result is None:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

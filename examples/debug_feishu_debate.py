"""Run a live two-round Feishu debate (explicit confirmation required)."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

SUPPORTED_PROVIDERS = ("openrouter", "anthropic", "openai", "minimax")


def main(argv=None) -> int:
    """Run a real, externally visible Feishu debate only when confirmed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=SUPPORTED_PROVIDERS)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="authorize model API calls and messages in the configured Feishu group",
    )
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print(
            "No debate started. Re-run with --confirm-live to authorize live API calls and posts."
        )
        return 2

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    provider_name = (args.provider or os.getenv("AI_PROVIDER", "minimax")).strip().lower()
    if provider_name not in SUPPORTED_PROVIDERS:
        print(f"Unsupported AI_PROVIDER: {provider_name}")
        return 2

    required = ["FEISHU_GROUP_CHAT_ID", f"{provider_name.upper()}_API_KEY"]
    bot_configs = [
        (os.getenv(f"FEISHU_APP_ID_{i}"), os.getenv(f"FEISHU_APP_SECRET_{i}")) for i in range(1, 5)
    ]
    configured_bots = [(app_id, secret) for app_id, secret in bot_configs if app_id and secret]
    missing = [name for name in required if not os.getenv(name)]
    if not configured_bots:
        missing.append("at least one FEISHU_APP_ID_n / FEISHU_APP_SECRET_n pair")
    if missing:
        print(f"Missing required configuration: {', '.join(missing)}")
        return 2
    if len(configured_bots) < 2:
        print("At least two configured Feishu bots are required for a debate.")
        return 2

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from agents_debate.agents.feishu_agent import FeishuDebateAgent
    from agents_debate.core.config import AgentConfig, AIProvider, DebateConfig, TerminationConfig
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.providers.feishu_provider import MultiFeishuBotManager
    from agents_debate.utils.llm import AIProvider as LLMProvider
    from agents_debate.utils.llm import create_llm_client

    config_provider = AIProvider(provider_name)
    llm_provider = LLMProvider(provider_name)
    topic = os.getenv("DEBATE_TOPIC", "AI will surpass human intelligence within 10 years")
    chat_id = os.environ["FEISHU_GROUP_CHAT_ID"]
    orchestrator = None
    try:
        bot_manager = MultiFeishuBotManager.from_env()
        bots = bot_manager.get_all_bots()
        if len(bots) < 2:
            print("Fewer than two usable Feishu bots were loaded from the environment.")
            return 2

        llm_client = create_llm_client(provider=llm_provider)
        stances = ("support", "oppose", "neutral", "support")
        agents = [
            FeishuDebateAgent(
                name=f"Bot_{index + 1}",
                feishu_provider=bot,
                chat_id=chat_id,
                llm_client=llm_client,
                stance=stances[index % len(stances)],
                role=f"{stances[index % len(stances)]} expert",
            )
            for index, bot in enumerate(bots.values())
        ]
        config = DebateConfig(
            topic=topic,
            agents=[AgentConfig(name=a.name, stance=a.stance, role=a.role) for a in agents],
            termination=TerminationConfig(max_rounds=2),
            shuffle_speakers=True,
            ai_provider=config_provider,
        )
        orchestrator = DebateOrchestrator()
        orchestrator.setup(config, prebuilt_agents={agent.name: agent for agent in agents})
        result = orchestrator.run_debate()
        state = result.get("state") or {}
        messages = state.get("messages", [])
        print(f"Debate success: {bool(result.get('success'))}")
        print(f"Messages: {len(messages)}; rounds: {state.get('current_round', 0)}")
        if result.get("success"):
            return 0
        print("Debate did not complete; inspect local logs with secrets redacted.")
        return 1
    except Exception as exc:
        print(f"Live debate failed ({type(exc).__name__}).")
        return 1
    finally:
        if orchestrator is not None:
            orchestrator.stop_all_providers()


if __name__ == "__main__":
    raise SystemExit(main())

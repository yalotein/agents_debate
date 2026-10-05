"""Feishu Debate Example

Demonstrates how to run a multi-agent debate with Feishu integration.
"""

import os
import sys
import threading
import time
from dotenv import load_dotenv

load_dotenv()

from agents_debate.agents.feishu_provider_agent import create_feishu_provider_agent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server.webhook_server import run_server


def run_feishu_debate():
    """Run a Feishu group debate on the architecture of record.

    Debaters are FeishuProviderAgents: full Claude Code CLI sessions that
    speak into the group (no LLM API keys). The optional flow-control LLM
    (moderator/judge) honors MODERATOR_LLM_PROVIDER and degrades to
    heuristics without a key.
    """

    topic = os.getenv("DEBATE_TOPIC", "AI will surpass human intelligence within 10 years")
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        return

    bot_manager = MultiFeishuBotManager.from_env()

    if not bot_manager.get_all_bots():
        print("Error: No Feishu bots configured")
        return

    bots = bot_manager.get_all_bots()
    bot_ids = list(bots.keys())

    if len(bot_ids) < 2:
        print("Warning: Need at least 2 bots for debate")

    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}
    stance_mapping = {"Bot_1": "support", "Bot_2": "oppose", "Bot_3": "neutral"}

    agents = []
    for i, bot_id in enumerate(bot_ids):
        bot_name = f"Bot_{i + 1}"
        agents.append(
            create_feishu_provider_agent(
                name=bot_name,
                feishu_provider=bots[bot_id],
                chat_id=chat_id,
                stance=stance_mapping.get(bot_name, "neutral"),
                role=f"{bot_name_mapping.get(bot_name, bot_name)} expert",
                post_speech_delay=3.0,
            )
        )

    agent_configs = [
        AgentConfig(name=agent.name, stance=agent.stance, role=agent.role) for agent in agents
    ]

    config = DebateConfig(
        topic=topic,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=20),
        shuffle_speakers=True,
    )

    orchestrator = DebateOrchestrator(
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager,
        bot_name_mapping=bot_name_mapping,
        post_speech_delay=3.0,
    )

    orchestrator.setup(config, prebuilt_agents={agent.name: agent for agent in agents})

    print(f"Starting debate on: {topic}")
    print(f"Agents: {', '.join(a.name for a in agents)}")
    print(f"Feishu group: {chat_id}")
    print("Debaters are Claude Code CLI sessions (no LLM API keys needed).")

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

    # Bot 名称映射
    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}

    # Start long poll client in background thread
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("Error: No Feishu bots configured for long poll")
        return

    print("Starting long poll clients in background...")
    print(f"Monitoring chat: {chat_id}")

    # Start polling in background thread
    poll_thread = threading.Thread(
        target=longpoll_client.start_polling_all,
        args=(chat_id, 3),  # 3 second polling interval
        daemon=True,
    )
    poll_thread.start()

    # Wait a moment for polling to start
    time.sleep(2)

    # Now run the debate
    print("Starting debate...")
    print("Note: @mentions will be detected via long polling (3s delay)")
    run_feishu_debate()


def run_webhook_only():
    """Run only the webhook server for external debate control"""

    # Load verification tokens
    verification_tokens = {}
    for i in range(1, 5):
        token = os.getenv(f"FEISHU_VERIFICATION_TOKEN_{i}")
        if token:
            verification_tokens[f"bot_{i-1}"] = token

    # Bot 名称到中文别名的映射
    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}

    run_server(
        host=os.getenv("WEBHOOK_HOST", "127.0.0.1"),
        port=int(os.getenv("WEBHOOK_PORT", "8080")),
        verification_tokens=verification_tokens,
        bot_name_mapping=bot_name_mapping,
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        mode = sys.argv[1]

        if mode == "webhook":
            print("Starting webhook server only...")
            run_webhook_only()
        elif mode == "longpoll":
            print("Starting debate with long connection mode...")
            run_with_longpoll()
        else:
            print(f"Unknown mode: {mode}")
            print("Available modes:")
            print("  (no arg) - Run debate normally")
            print("  webhook  - Run webhook server only")
            print("  longpoll - Run debate with long connection")
    else:
        print("Starting Feishu debate...")
        run_feishu_debate()

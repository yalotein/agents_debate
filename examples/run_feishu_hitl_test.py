#!/usr/bin/env python3
"""
Feishu HITL Test with Long Poll Mode

This script runs a debate with long polling enabled for @mention detection.
"""

import argparse
import os
import sys
import threading
import time
from dotenv import load_dotenv


def main(argv=None):
    """Main entry point"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="authorize live model calls and Feishu group activity",
    )
    if not parser.parse_args(argv).confirm_live:
        print("No debate started. Re-run with --confirm-live to authorize live activity.")
        return 2

    load_dotenv()
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    from agents_debate.core.config import (
        AgentConfig,
        AIProvider,
        DebateConfig,
        TerminationConfig,
    )
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.providers.feishu_provider import MultiFeishuBotManager
    from agents_debate.agents.feishu_agent import FeishuDebateAgent
    from agents_debate.utils.llm import create_llm_client
    from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient

    print("=" * 70)
    print("Feishu HITL Test with Long Poll Mode")
    print("=" * 70)

    # Configuration
    topic = os.getenv("DEBATE_TOPIC", "AI will surpass human intelligence within 10 years")
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("❌ Error: FEISHU_GROUP_CHAT_ID not set")
        return 1

    print(f"\n📋 Topic: {topic}")
    print(f"💬 Chat ID: {chat_id}")

    # Bot name mapping
    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}
    stance_mapping = {"Bot_1": "support", "Bot_2": "oppose", "Bot_3": "neutral"}

    print(f"\n🤖 Bots: {list(bot_name_mapping.values())}")

    # Initialize Feishu bot manager
    print("\n🔧 Initializing Feishu bots...")
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()

    if not bots:
        print("❌ No Feishu bots configured")
        return 1

    print(f"✅ Initialized {len(bots)} Feishu bot(s)")

    # Create LLM client
    print("\n🧠 Initializing LLM client...")
    provider_name = os.getenv("AI_PROVIDER", "minimax")
    if provider_name == "minimax":
        provider = AIProvider.MINIMAX
        llm_client = create_llm_client(provider=provider)
        print(f"✅ LLM client ready: {provider_name}")
    else:
        print(f"❌ Unsupported provider: {provider_name}")
        return 1

    # Create agents
    print("\n🎭 Creating debate agents...")
    agents = []
    bot_ids = list(bots.keys())

    for i, bot_id in enumerate(bot_ids):
        bot = bots[bot_id]
        bot_name = f"Bot_{i+1}"
        stance = stance_mapping.get(bot_name, "neutral")
        role_name = bot_name_mapping.get(bot_name, bot_name)

        agent = FeishuDebateAgent(
            name=bot_name,
            feishu_provider=bot,
            chat_id=chat_id,
            llm_client=llm_client,
            stance=stance,
            role=f"{role_name} expert",
            post_speech_delay=2.0,
        )
        agents.append(agent)
        print(f"  - {bot_name} ({role_name}, {stance})")

    # Create long poll client
    print("\n📡 Starting long poll client...")
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("❌ Failed to initialize long poll clients")
        return 1

    print(f"✅ Initialized {len(longpoll_client.clients)} long poll client(s)")

    # Start polling in background thread
    poll_thread = threading.Thread(
        target=longpoll_client.start_polling_all,
        args=(chat_id, 3),  # 3 second polling interval
        daemon=True,
    )
    poll_thread.start()
    print("✅ Long poll thread started")

    # Wait a moment for polling to stabilize
    time.sleep(2)

    # Create debate configuration
    print("\n⚙️ Configuring debate...")
    agent_configs = [
        AgentConfig(name=agent.name, stance=agent.stance, role=agent.role) for agent in agents
    ]

    config = DebateConfig(
        topic=topic,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=10),
        shuffle_speakers=True,
        ai_provider=AIProvider.MINIMAX,
    )

    # Create orchestrator
    orchestrator = DebateOrchestrator(
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager,
        bot_name_mapping=bot_name_mapping,
        post_speech_delay=2.0,
    )

    # Setup with prebuilt agents
    prebuilt_agents = {agent.name: agent for agent in agents}
    orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

    print("=" * 70)
    print("🎯 DEBATE STARTING")
    print("=" * 70)
    print("\n📝 Instructions for @mention interrupt test:")
    print("  1. Wait for a bot to start speaking")
    print("  2. In the Feishu group, @ another bot (e.g., @反对者)")
    print("  3. Watch for interrupt message and bot response")
    print("\n⏸️  Press Ctrl+C to stop\n")

    try:
        # Run debate
        result = orchestrator.run_debate()

        print("\n" + "=" * 70)
        print("DEBATE FINISHED")
        print("=" * 70)
        print(f"Success: {result.get('success')}")
        if result.get("export_path"):
            print(f"Export: {result.get('export_path')}")

        return 0 if result.get("success") else 1

    except KeyboardInterrupt:
        print("\n\n⏹️ Debate stopped by user")
        return 0
    except Exception as e:
        print(f"\n❌ Debate failed: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

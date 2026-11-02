#!/usr/bin/env python3
"""
Feishu HITL Test - @Mention Interrupt Verification

This script starts a debate AND the longpoll client simultaneously.
"""

import argparse
import os
import sys
import threading
import time
from dotenv import load_dotenv


def main(argv=None):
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
    from agents_debate.agents.feishu_provider_agent import create_feishu_provider_agent
    from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient
    from agents_debate.core.message_gateway import reset_message_gateway
    from agents_debate.providers import ClaudeCodeProvider

    print("=" * 70)
    print("🎯 Feishu HITL - @Mention Interrupt Test")
    print("=" * 70)

    # Reset gateway
    reset_message_gateway()

    # Configuration
    topic = os.getenv("DEBATE_TOPIC", "AI will surpass human intelligence within 10 years")
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("❌ FEISHU_GROUP_CHAT_ID not set")
        return 1

    print(f"\n📋 Topic: {topic}")
    print(f"💬 Chat ID: {chat_id}")

    # Bot configuration
    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}
    stance_mapping = {"Bot_1": "support", "Bot_2": "oppose", "Bot_3": "neutral"}

    # Initialize Feishu bots
    print("\n🤖 Initializing Feishu bots...")
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()

    if not bots:
        print("❌ No bots configured")
        return 1

    print(f"✅ {len(bots)} bots ready")

    # Create the real Claude Code provider. WebSearch is available under the
    # provider's default tool policy; raw WebFetch and local tools are denied.
    print("\n🧠 Initializing Claude Code Provider...")
    provider = ClaudeCodeProvider(model=os.getenv("CLAUDE_MODEL") or None)
    print("✅ Claude Code Provider ready (mediated WebSearch enabled)")

    # Create agents with Claude Code Provider
    print("\n🎭 Creating agents with Claude Code Provider...")
    agents = []
    bot_ids = list(bots.keys())

    for i, bot_id in enumerate(bot_ids):
        bot = bots[bot_id]
        bot_name = f"Bot_{i+1}"
        stance = stance_mapping.get(bot_name, "neutral")
        role_name = bot_name_mapping.get(bot_name, bot_name)

        # Use FeishuProviderAgent with Claude Code Provider
        agent = create_feishu_provider_agent(
            name=bot_name,
            feishu_provider=bot,
            chat_id=chat_id,
            provider=provider,
            stance=stance,
            role=f"{role_name} expert",
            post_speech_delay=3.0,
            enable_tools=True,  # Enable tool calling for web search
        )
        agents.append(agent)
        print(f"  ✓ {bot_name} = {role_name} ({stance}) + Claude Code + Firecrawl")

    # START LONGPOLL CLIENT
    print("\n📡 Starting LongPoll client...")
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("❌ No longpoll clients")
        return 1

    print(f"✅ {len(longpoll_client.clients)} longpoll clients ready")

    # Start polling in background
    # IMPORTANT: disable history filtering to ensure we receive ALL new messages
    poll_thread = threading.Thread(
        target=lambda: longpoll_client.start_polling_all(
            chat_id, poll_interval=1, ignore_history=False
        ),
        daemon=True,
    )
    poll_thread.start()
    print("✅ LongPoll running in background")
    time.sleep(2)  # Let polling stabilize

    # Configure debate
    print("\n⚙️ Configuring debate...")
    agent_configs = [AgentConfig(name=a.name, stance=a.stance, role=a.role) for a in agents]

    config = DebateConfig(
        topic=topic,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=10),
        shuffle_speakers=True,
        ai_provider=AIProvider.ANTHROPIC,  # Using Claude Code Provider
    )

    # Create orchestrator
    orchestrator = DebateOrchestrator(
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager,
        bot_name_mapping=bot_name_mapping,
        post_speech_delay=3.0,
    )

    prebuilt_agents = {a.name: a for a in agents}
    orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

    # RUN DEBATE
    print("\n" + "=" * 70)
    print("🎯 DEBATE STARTING")
    print("=" * 70)
    print("\n📝 TO TEST @MENTION INTERRUPT:")
    print("   1. Wait for any bot to speak")
    print("   2. In Feishu, type: @反对者 继续说说你的观点")
    print("   3. Watch for interrupt and Bot_2 response")
    print("\n⏸️  Press Ctrl+C to stop\n")

    try:
        orchestrator.run_debate()

        print("\n" + "=" * 70)
        print("✅ DEBATE COMPLETE")
        print("=" * 70)
        return 0

    except KeyboardInterrupt:
        print("\n⏹️ Stopped")
        return 0
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

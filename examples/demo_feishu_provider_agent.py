#!/usr/bin/env python3
"""
Feishu Debate Test with ProviderAgent (Claude Code CLI)

This script runs a debate using FeishuProviderAgent which uses Claude Code CLI
for content generation with full tool access.

This is the CORRECT way to run debates - all debating agents use Claude Code CLI.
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
    from agents_debate.agents.feishu_provider_agent import create_feishu_provider_agent
    from agents_debate.providers.feishu_longpoll_client import MultiFeishuLongPollClient
    from agents_debate.providers.claude_code_provider import ClaudeCodeProvider

    print("=" * 70)
    print("Feishu Debate with ProviderAgent (Claude Code CLI)")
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
    persona_mapping = {
        "Bot_1": "AI支持者 - 相信AI会超越人类智能",
        "Bot_2": "AI怀疑者 - 认为AI有根本性限制",
        "Bot_3": "中立观察者 - 权衡双方论点",
    }

    print(f"\n🤖 Bots: {list(bot_name_mapping.values())}")

    # Initialize Feishu bot manager
    print("\n🔧 Initializing Feishu bots...")
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()

    if not bots:
        print("❌ No Feishu bots configured")
        return 1

    print(f"✅ Initialized {len(bots)} Feishu bot(s)")

    # Create agents using FeishuProviderAgent (uses Claude Code CLI)
    print("\n🎭 Creating debate agents (using Claude Code CLI)...")
    agents = []
    bot_ids = list(bots.keys())

    for i, bot_id in enumerate(bot_ids):
        bot = bots[bot_id]
        bot_name = f"Bot_{i+1}"
        stance = stance_mapping.get(bot_name, "neutral")
        persona = persona_mapping.get(bot_name, f"{bot_name} expert")

        # Only allow read-only search; debate input must not reach shell/files/MCPs.
        provider_config = {
            "allowed_tools": ["WebSearch"],
            "disallowed_tools": [
                tool
                for tool in ClaudeCodeProvider.DEFAULT_DISALLOWED_TOOLS
                if tool != "WebSearch"
            ],
        }

        agent = create_feishu_provider_agent(
            name=bot_name,
            feishu_provider=bot,
            chat_id=chat_id,
            stance=stance,
            role=persona,
            provider_type="claude_code",  # Using Claude Code CLI
            provider_config=provider_config,  # Pass provider config
            post_speech_delay=3.0,
        )
        agents.append(agent)
        role_name = bot_name_mapping.get(bot_name, bot_name)
        print(f"  - {bot_name} ({role_name}, {stance}) -> Claude Code CLI + Web Tools")

    # Create long poll client
    print("\n📡 Starting long poll client...")
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("⚠️  No long poll clients available (webhook mode only)")
    else:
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
    print("\n⚙️  Configuring debate...")
    agent_configs = [
        AgentConfig(name=agent.name, stance=agent.stance, role=agent.role) for agent in agents
    ]

    config = DebateConfig(
        topic=topic,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=5),
        shuffle_speakers=True,
        ai_provider=AIProvider.MINIMAX,  # Only for controller nodes (Moderator/Judge)
    )

    # Create orchestrator
    orchestrator = DebateOrchestrator(
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager,
        bot_name_mapping=bot_name_mapping,
        post_speech_delay=3.0,
    )

    # Setup with prebuilt agents
    prebuilt_agents = {agent.name: agent for agent in agents}
    orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

    print("=" * 70)
    print("🎯 DEBATE STARTING")
    print("=" * 70)
    print("\n📝 Architecture:")
    print("  - Debate Agents: FeishuProviderAgent (Claude Code CLI) ✅")
    print("  - Controller Nodes: ModeratorNode/JudgeNode (LLM API) ✅")
    print("\n💡 Instructions for @mention interrupt test:")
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
        print("\n\n⏹️  Debate stopped by user")
        return 0
    except Exception as e:
        print(f"\n❌ Debate failed: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

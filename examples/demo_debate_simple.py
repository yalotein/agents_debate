"""Simple Debate Test - No Description, Feishu Integration

Tests two debates with minimal configuration - no description/background.
Only topic and stance, let agents discuss freely.
"""

import argparse
import os
import sys
from pathlib import Path


def run_simple_debate(topic: str, debate_name: str):
    """Run a simple debate with no description - just topic"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from agents_debate.core.config import (
        AgentConfig,
        AIProvider,
        DebateConfig,
        TerminationConfig,
    )
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.agents.feishu_agent import FeishuDebateAgent
    from agents_debate.providers.feishu_provider import MultiFeishuBotManager
    from agents_debate.utils.llm import AIProvider as LLMProvider
    from agents_debate.utils.llm import create_llm_client

    # Get configuration
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
    if not chat_id:
        print("❌ Error: FEISHU_GROUP_CHAT_ID not set")
        return None

    # Initialize Feishu bot manager
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()
    bot_ids = list(bots.keys())

    if len(bots) < 3:
        print(f"❌ Error: Need at least 3 Feishu bots, found {len(bots)}")
        return None

    print(f"\n{'='*70}")
    print(f"🎯 {debate_name}")
    print(f"{'='*70}")
    print(f"📱 Feishu Group: {chat_id}")
    print(f"🤖 Available Bots: {len(bots)}")
    print(f"📋 Topic: {topic}")

    # Create LLM client
    llm_client = create_llm_client(provider=LLMProvider.MINIMAX)

    # Three agents with different stances
    AGENT_CONFIGS = [
        {
            "name": "支持者",
            "stance": "support",
            "role": "你持支持立场。",
        },
        {
            "name": "中立者",
            "stance": "neutral",
            "role": "你持中立立场，客观分析各方观点。",
        },
        {
            "name": "反对者",
            "stance": "oppose",
            "role": "你持反对立场。",
        },
    ]

    # Create FeishuDebateAgent for each bot
    agents = []

    for i, bot_id in enumerate(bot_ids[:3]):  # Use 3 bots
        bot = bots[bot_id]
        config = AGENT_CONFIGS[i]

        agent = FeishuDebateAgent(
            name=config["name"],
            feishu_provider=bot,
            chat_id=chat_id,
            llm_client=llm_client,
            stance=config["stance"],
            role=config["role"],
        )

        agents.append(agent)
        stance_label = {"support": "✅支持", "neutral": "⚪中立", "oppose": "❌反对"}[
            config["stance"]
        ]
        print(f"  {stance_label} {agent.name} → {bot_id}")

    print()

    # Create config - NO DESCRIPTION, only topic
    agent_configs = [
        AgentConfig(name=agent.name, stance=agent.stance, role=agent.role) for agent in agents
    ]

    config = DebateConfig(
        topic=topic,
        description=None,  # NO DESCRIPTION
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=3),
        shuffle_speakers=True,
        ai_provider=AIProvider.MINIMAX,
    )

    # Create orchestrator with Feishu support
    orchestrator = DebateOrchestrator(feishu_chat_id=chat_id, feishu_bot_manager=bot_manager)

    prebuilt_agents = {agent.name: agent for agent in agents}
    orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

    # Run debate
    print("\n" + "=" * 70)
    print("🚀 Starting Debate - Check Feishu Group!")
    print("=" * 70 + "\n")

    result = orchestrator.run_debate()

    print("\n" + "=" * 70)
    print("📊 Debate Complete")
    print("=" * 70)

    if result.get("success"):
        print(f"✅ Success | Rounds: {result.get('summary', {}).get('rounds')}")
        if result.get("export_path"):
            print(f"📄 Export: {result['export_path']}")
    else:
        print(f"❌ Failed: {result.get('error')}")

    return result


def main(argv=None):
    """Run both debates"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true")
    if not parser.parse_args(argv).confirm_live:
        print("No debate started. Re-run with --confirm-live to authorize live activity.")
        return 2

    from dotenv import load_dotenv

    load_dotenv()

    print("\n" + "=" * 70)
    print("🧪 SIMPLE DEBATE TEST - No Description")
    print("=" * 70)

    # Debate 1: Kimi K3
    print("\n📍 [1/2] Kimi K3 Debate")
    result1 = run_simple_debate(
        topic="Kimi K3 是否为世界顶级 AI 模型架构", debate_name="Kimi K3 Architecture Evaluation"
    )
    if result1 is None:
        return 2
    if not result1.get("success"):
        return 1

    # Debate 2: IL11/IL6
    print("\n📍 [2/2] IL11/IL6 Debate")
    result2 = run_simple_debate(
        topic="IL11跟IL6相关通路的药物设计有没有可能在未来解决人类免疫衰老的问题",
        debate_name="IL11/IL6 Drug Design for Immune Aging",
    )
    if result2 is None:
        return 2
    if not result2.get("success"):
        return 1

    # Summary
    print("\n" + "=" * 70)
    print("📋 FINAL SUMMARY")
    print("=" * 70)
    print(
        f"Debate 1 (Kimi K3): {'✅ Success' if result1 and result1.get('success') else '❌ Failed'}"
    )
    print(
        f"Debate 2 (IL11/IL6): {'✅ Success' if result2 and result2.get('success') else '❌ Failed'}"
    )
    return 0


if __name__ == "__main__":
    main()

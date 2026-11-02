"""Kimi K3 Architecture Evaluation Debate - Feishu Integration

Tests the multi-agent debate system with Feishu integration.
Topic: Evaluating whether Kimi K3 represents a world-class AI architecture.
"""

import argparse
import os
import sys
from pathlib import Path


def run_kimi_k3_debate_feishu():
    """Run Kimi K3 debate with Feishu integration"""
    from dotenv import load_dotenv

    load_dotenv()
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
    from agents_debate.utils.research import create_research_storage

    # Get configuration
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")
    if not chat_id:
        print("❌ Error: FEISHU_GROUP_CHAT_ID not set")
        return 2

    # Initialize Feishu bot manager
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()
    bot_ids = list(bots.keys())

    if len(bots) < 2:
        print("❌ Error: Need at least 2 Feishu bots")
        return 2

    print(f"\n{'='*70}")
    print("🎯 Kimi K3 Architecture Evaluation - Feishu Debate")
    print(f"{'='*70}")
    print(f"📱 Feishu Group: {chat_id}")
    print(f"🤖 Available Bots: {len(bots)}")

    # Create LLM client
    llm_client = create_llm_client(provider=LLMProvider.MINIMAX)

    # Create research storage
    create_research_storage()

    # Kimi K3 topic
    TOPIC = "Is Kimi K3 a world-class AI model architecture"

    BACKGROUND = """=== Kimi K3 Technical Background ===

Kimi K3 is a large language model launched by Moonshot AI with the following features:

**Core Architecture:**
- 1.6M MoE (Mixture of Experts) architecture
- Supports 200K context length
- Improved Transformer architecture

**Performance Features:**
- Outstanding long-text understanding capability
- Leading-level reasoning ability
- Optimized training and inference efficiency

**Controversy Points:**
- Is MoE architecture truly better than Dense models?
- Practical application scenarios for long-text capability
- Real gap compared to GPT-4, Claude
"""

    # Three role configurations
    AGENT_CONFIGS = [
        {
            "name": "Supporter",
            "stance": "support",
            "role": "You hold a supportive stance, believing that Kimi K3 is a world-class AI model architecture.",
        },
        {
            "name": "Neutral",
            "stance": "neutral",
            "role": "You hold a neutral stance, objectively analyzing the strengths and weaknesses of Kimi K3.",
        },
        {
            "name": "Opponent",
            "stance": "oppose",
            "role": "You hold an opposing stance, believing that Kimi K3 is not a world-class AI model architecture.",
        },
    ]

    # Create FeishuDebateAgent with structured output
    agents = []
    for i, bot_id in enumerate(bot_ids[:3]):  # Use up to 3 bots
        bot = bots[bot_id]
        config = AGENT_CONFIGS[i] if i < len(AGENT_CONFIGS) else AGENT_CONFIGS[-1]

        agent = FeishuDebateAgent(
            name=config["name"],
            feishu_provider=bot,
            chat_id=chat_id,
            llm_client=llm_client,
            stance=config["stance"],
            role=config["role"],
        )

        agents.append(agent)
        print(f"  ✅ {agent.name} ({agent.stance}) → {bot_id}")

    print()

    # Create config
    agent_configs = [
        AgentConfig(name=agent.name, stance=agent.stance, role=agent.role) for agent in agents
    ]

    config = DebateConfig(
        topic=TOPIC,
        description=BACKGROUND.strip(),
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
    print("🚀 Starting Debate")
    print("=" * 70 + "\n")

    result = orchestrator.run_debate()

    print("\n" + "=" * 70)
    print("📊 Debate Complete")
    print("=" * 70)

    if result.get("success"):
        print(f"✅ Success | Rounds: {result.get('state', {}).get('current_round')}")
        if result.get("export_path"):
            print(f"📄 Export: {result['export_path']}")
    else:
        print(f"❌ Failed: {result.get('error')}")

    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true")
    if not parser.parse_args(argv).confirm_live:
        print("No debate started. Re-run with --confirm-live to authorize live activity.")
        return 2
    result = run_kimi_k3_debate_feishu()
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Biotech Debate - Feishu Integration

Tests the multi-agent debate system with Feishu integration.
Topic: Can IL11 and IL6 pathway drug design solve human immune aging
"""

import argparse
import os
import sys
from pathlib import Path


def run_biotech_debate_feishu():
    """Run biotech debate with Feishu integration"""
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
    print("🧬 Biomedical Debate - Feishu Group")
    print(f"{'='*70}")
    print(f"📱 Feishu Group: {chat_id}")
    print(f"🤖 Available Bots: {len(bots)}")

    # Create LLM client
    llm_client = create_llm_client(provider=LLMProvider.MINIMAX)

    # Biomedical topic
    TOPIC = "Can IL11 and IL6 pathway drug design solve human immune aging"

    BACKGROUND = """=== Background Information ===

**IL11 and IL6 Pathway Overview:**

IL6 (Interleukin-6) and IL11 (Interleukin-11) are key cytokines in inflammatory responses:

**IL6 Pathway:**
- Participates in acute inflammatory response
- Closely related to immune aging
- Overactivation leads to chronic inflammation
- Multiple drug targets in development

**IL11 Pathway:**
- Recently discovered to be related to aging
- Duke University research: IL11 inhibition can reverse aging
- Published in Nature, garnered widespread attention

**Controversy Points:**
1. Is IL11 truly a key driver of aging?
2. Is single pathway inhibition sufficient?
3. Drug safety and side effect risks
4. Distance from basic research to clinical application

**Pro Arguments:**
- Animal experiments show significant effects
- IL11 inhibition improves multiple aging indicators
- May be a key breakthrough for "aging mechanisms"

**Con Arguments:**
- Human trials not yet completed
- Long-term safety unknown
- Aging is a multi-factor complex process
- Risk of oversimplification
"""

    # Three role configurations
    AGENT_CONFIGS = [
        {
            "name": "Supporter",
            "stance": "support",
            "role": "You hold a supportive stance, believing that IL11 and IL6 pathway drug design can solve human immune aging.",
        },
        {
            "name": "Neutral",
            "stance": "neutral",
            "role": "You hold a neutral stance, objectively analyzing both pro and con arguments.",
        },
        {
            "name": "Opponent",
            "stance": "oppose",
            "role": "You hold an opposing stance, believing that IL11 and IL6 pathway drug design cannot solve human immune aging.",
        },
    ]

    # Create FeishuDebateAgent for each agent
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
        stance_label = {"support": "Pro", "neutral": "Neutral", "oppose": "Con"}[config["stance"]]
        print(f"  ✅ {agent.name} ({stance_label}) → {bot_id}")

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
        shuffle_speakers=False,  # Don't shuffle for camp-based debate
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
    result = run_biotech_debate_feishu()
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    raise SystemExit(main())

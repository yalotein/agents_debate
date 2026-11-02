"""Kimi K3 Architecture Evaluation Debate

Tests the multi-agent debate system with a real-world technical topic:
evaluating whether Kimi K3 represents a world-class AI architecture.

This is one of the test cases requested in the meeting review.
"""

import argparse
import os
import sys
from pathlib import Path

# === Debate Configuration ===

# Kimi K3 architecture evaluation topic
TOPIC = "Is Kimi K3 a world-class AI model architecture"

# Background documents (can be updated based on actual situation)
BACKGROUND_DOCS = """
=== Kimi K3 Technical Background ===

Kimi K3 is a large language model launched by Moonshot AI with the following features:

**Core Architecture:**
- 1.6M MoE (Mixture of Experts) architecture
- Supports 200K context length
- Uses improved Transformer architecture

**Performance Features:**
- Outstanding performance in long-text understanding
- Leading-level reasoning ability in multiple benchmarks
- Optimized training and inference efficiency

**Controversy Points:**
- Is MoE architecture truly better than Dense models?
- Limited practical application scenarios for long-text capability?
- Real gap compared to models like GPT-4, Claude?
"""

# Four role agent configurations
AGENT_CONFIGS = [
    {
        "name": "Algorithm Architecture Expert",
        "stance": "support",
        "role": """You are a senior model algorithm expert focused on Transformer architecture and MoE (Mixture of Experts) research.

Your focus:
- Algorithm breakthroughs and innovation
- Rationality of architecture design
- Foresight of technical paths

You hold a positive evaluation of Kimi K3, believing its MoE architecture represents an important breakthrough.""",
        "focus": ["Algorithm breakthrough", "Architecture innovation", "MoE advantages"],
    },
    {
        "name": "Inference Performance Expert",
        "stance": "neutral",
        "role": """You are an inference performance and system optimization expert concerned with model performance in practical applications.

Your focus:
- Inference speed and latency
- Degree of operator optimization
- Cost-effectiveness and practicality
- Deployment cost

You hold a neutral stance, evaluating Kimi K3 from an engineering practicality perspective.""",
        "focus": ["Inference performance", "Operator optimization", "Cost-effectiveness"],
    },
    {
        "name": "Product UX Expert",
        "stance": "neutral",
        "role": """You are a heavy AI user and product experience expert concerned with actual usage experience.

Your focus:
- Long-text processing capability
- User experience and interaction quality
- Scenario adaptability
- Feature completeness

You evaluate Kimi K3's actual value from a user perspective.""",
        "focus": ["Long-text capability", "User experience", "Scenario adaptability"],
    },
    {
        "name": "Skeptical Analyst",
        "stance": "oppose",
        "role": """You are a conservative analyst skeptical of AI model technology marketing.

Your focus:
- Authenticity of technical claims
- Objective comparison with other models
- Gap between marketing hype and actual capability
- Potential risks and limitations

You hold a cautious attitude toward Kimi K3, questioning its "world-class" claims.""",
        "focus": ["Risk assessment", "Objective comparison", "Limitation analysis"],
    },
]

# === Setup Debate ===


def main(argv=None):
    """Run Kimi K3 architecture evaluation debate"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true")
    if not parser.parse_args(argv).confirm_live:
        print("No debate started. Re-run with --confirm-live to authorize live model calls.")
        return 2

    from dotenv import load_dotenv

    load_dotenv()
    if not os.getenv("MINIMAX_API_KEY"):
        print("MINIMAX_API_KEY is required before this live model example can start.")
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from agents_debate.core.config import (
        AgentConfig,
        AIProvider,
        DebateConfig,
        TerminationConfig,
    )
    from agents_debate.orchestrator import DebateOrchestrator
    from agents_debate.agents.structured_agent import StructuredDebateAgent
    from agents_debate.utils.llm import AIProvider as LLMProvider
    from agents_debate.utils.llm import create_llm_client
    from agents_debate.utils.research import create_research_storage

    print("\n" + "=" * 70)
    print("🎯 Kimi K3 Architecture Evaluation - Multi-Agent Debate")
    print("=" * 70)

    # Create LLM client
    llm_client = create_llm_client(provider=LLMProvider.MINIMAX)

    # Create research storage
    research_storage = create_research_storage()

    # Create structured agents
    agents = []

    for config_dict in AGENT_CONFIGS:
        agent = StructuredDebateAgent(
            name=config_dict["name"],
            stance=config_dict["stance"],
            role=config_dict["role"],
            llm_client=llm_client,
            research_storage=research_storage,
            structured_format="yaml",
            parse_output=True,
            enable_research=True,
        )
        agents.append(agent)
        print(f"  ✅ {agent.name} ({agent.stance})")

    # Create DebateConfig
    agent_configs = [
        AgentConfig(name=agent.name, stance=agent.stance, role=agent.role) for agent in agents
    ]

    config = DebateConfig(
        topic=TOPIC,
        description=BACKGROUND_DOCS.strip(),
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=3),
        shuffle_speakers=True,
        ai_provider=AIProvider.MINIMAX,
        enable_research=True,
    )

    # Create orchestrator
    orchestrator = DebateOrchestrator()
    prebuilt_agents = {agent.name: agent for agent in agents}
    orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

    # Run debate
    print("\n" + "=" * 70)
    print("🚀 Starting Debate")
    print("=" * 70 + "\n")

    result = orchestrator.run_debate()

    # Print results
    print("\n" + "=" * 70)
    print("📊 Debate Results")
    print("=" * 70)

    if result.get("success"):
        state = result.get("state")
        print("✅ Debate completed successfully")
        print(f"📝 Total messages: {len(state.get('messages', []))}")
        print(f"🔄 Debate rounds: {state.get('current_round')}")
        print(f"🏁 Final stage: {state.get('current_stage').value}")

        export_path = result.get("export_path")
        if export_path:
            print(f"📄 Results exported: {export_path}")

        # Print agent statistics
        print("\n📈 Speaking Statistics:")
        for name, info in state.get("agents", {}).items():
            print(f"  {name}: {info.get('speaks_count', 0)} times")

        # Print conclusion summary
        conclusion = result.get("conclusion")
        if conclusion and len(conclusion) > 500:
            print("\n📝 Conclusion Summary:")
            print(conclusion[:500] + "...")
    else:
        print(f"❌ Debate failed: {result.get('error')}")

    return result


if __name__ == "__main__":
    main()

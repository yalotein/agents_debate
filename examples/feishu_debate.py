"""Feishu Debate Example

Demonstrates how to run a multi-agent debate with Feishu integration.
"""

import os
from dotenv import load_dotenv

load_dotenv()

from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig, AIProvider
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.server.webhook_server import run_server


def run_feishu_debate():
    """Run debate with Feishu integration"""

    # Get configuration from environment
    topic = os.getenv("DEBATE_TOPIC", "AI will surpass human intelligence within 10 years")
    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        return

    # Initialize Feishu bot manager
    bot_manager = MultiFeishuBotManager.from_env()

    if not bot_manager.get_all_bots():
        print("Error: No Feishu bots configured")
        return

    bots = bot_manager.get_all_bots()
    bot_ids = list(bots.keys())

    if len(bot_ids) < 2:
        print("Warning: Need at least 2 bots for debate")

    # Create agents from Feishu bots
    from agents_debate.agents.feishu_agent import FeishuDebateAgent
    from agents_debate.utils.llm import create_llm_client, AIProvider

    # Create LLM client - read from env config
    provider_name = os.getenv("AI_PROVIDER", "minimax")
    if provider_name == "minimax":
        provider = AIProvider.MINIMAX
        llm_client = create_llm_client(provider=provider)
    else:
        # Fallback to other providers
        provider = AIProvider.OPENROUTER
        llm_client = None

    # Create agents
    agents = []
    stances = ["support", "oppose", "neutral", "support"]

    for i, bot_id in enumerate(bot_ids):
        bot = bots[bot_id]
        stance = stances[i % len(stances)]

        agent = bot.create_agent_bot(
            agent_name=f"Bot_{i+1}",
            chat_id=chat_id
        )

        # Add LLM capability if available
        if llm_client:
            from agents_debate.agents.feishu_agent import FeishuDebateAgent
            agent = FeishuDebateAgent(
                name=f"Bot_{i+1}",
                feishu_provider=bot,
                chat_id=chat_id,
                llm_client=llm_client,
                stance=stance,
                role=f"{stance} expert"
            )

        agents.append(agent)

    # Create configuration
    agent_configs = [
        AgentConfig(
            name=agent.name,
            stance=agent.stance,
            role=agent.role
        )
        for agent in agents
    ]

    # Read AI provider from env
    provider_name = os.getenv("AI_PROVIDER", "minimax")
    provider_map = {
        "openrouter": AIProvider.OPENROUTER,
        "anthropic": AIProvider.ANTHROPIC,
        "openai": AIProvider.OPENAI,
        "minimax": AIProvider.MINIMAX
    }
    ai_provider = provider_map.get(provider_name, AIProvider.MINIMAX)

    config = DebateConfig(
        topic=topic,
        agents=agent_configs,
        termination=TerminationConfig(max_rounds=3),
        shuffle_speakers=True,  # Enable shuffle
        ai_provider=ai_provider  # Set AI provider from env
    )

    # Create and run orchestrator
    orchestrator = DebateOrchestrator(
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager
    )

    # Create prebuilt agents dict for FeishuDebateAgent
    prebuilt_agents = {agent.name: agent for agent in agents}

    # Setup with prebuilt FeishuDebateAgent instances
    orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

    print(f"Starting debate on: {topic}")
    print(f"Agents: {', '.join([a.name for a in agents])}")
    print(f"Feishu group: {chat_id}")

    # Run debate
    result = orchestrator.run_debate()

    print("\n=== Debate Results ===")
    print(result)


def run_webhook_only():
    """Run only the webhook server for external debate control"""

    # Load verification tokens
    verification_tokens = {}
    for i in range(1, 5):
        token = os.getenv(f"FEISHU_VERIFICATION_TOKEN_{i}")
        if token:
            verification_tokens[f"bot_{i-1}"] = token

    run_server(
        host="0.0.0.0",
        port=int(os.getenv("WEBHOOK_PORT", "8080")),
        verification_tokens=verification_tokens
    )


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "webhook":
        print("Starting webhook server only...")
        run_webhook_only()
    else:
        print("Starting Feishu debate...")
        run_feishu_debate()

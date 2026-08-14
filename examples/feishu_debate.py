"""Feishu Debate Example

Demonstrates how to run a multi-agent debate with Feishu integration.
"""

import os
import sys
import threading
import time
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

    # Bot 名称到中文别名的映射
    bot_name_mapping = {
        "Bot_1": "支持者",
        "Bot_2": "反对者",
        "Bot_3": "中立者"
    }
    
    # Create agents based on bot_name_mapping stances
    # Bot_1: 支持者, Bot_2: 反对者, Bot_3: 中立者
    stance_mapping = {
        "Bot_1": "support",
        "Bot_2": "oppose", 
        "Bot_3": "neutral"
    }
    
    agents = []
    for i, bot_id in enumerate(bot_ids):
        bot = bots[bot_id]
        bot_name = f"Bot_{i+1}"
        stance = stance_mapping.get(bot_name, "neutral")
        role_name = bot_name_mapping.get(bot_name, bot_name)

        agent = bot.create_agent_bot(
            agent_name=bot_name,
            chat_id=chat_id
        )

        # Add LLM capability if available
        if llm_client:
            from agents_debate.agents.feishu_agent import FeishuDebateAgent
            agent = FeishuDebateAgent(
                name=bot_name,
                feishu_provider=bot,
                chat_id=chat_id,
                llm_client=llm_client,
                stance=stance,
                role=f"{role_name} expert",
                post_speech_delay=3.0  # 每次发言后停顿 3 秒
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
        termination=TerminationConfig(max_rounds=20),  # 增加到 20 轮
        shuffle_speakers=True,  # Enable shuffle
        ai_provider=ai_provider  # Set AI provider from env
    )

    # Create and run orchestrator
    orchestrator = DebateOrchestrator(
        feishu_chat_id=chat_id,
        feishu_bot_manager=bot_manager,
        bot_name_mapping=bot_name_mapping,  # 传入名称映射
        post_speech_delay=3.0  # 每次发言后停顿 3 秒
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
    bot_name_mapping = {
        "Bot_1": "支持者",
        "Bot_2": "反对者",
        "Bot_3": "中立者"
    }

    # Start long poll client in background thread
    longpoll_client = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    if not longpoll_client.clients:
        print("Error: No Feishu bots configured for long poll")
        return

    print("Starting long poll clients in background...")
    print(f"Monitoring chat: {chat_id}")

    # Start polling in background thread
    import threading
    poll_thread = threading.Thread(
        target=longpoll_client.start_polling_all,
        args=(chat_id, 3),  # 3 second polling interval
        daemon=True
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
    bot_name_mapping = {
        "Bot_1": "支持者",
        "Bot_2": "反对者",
        "Bot_3": "中立者"
    }

    run_server(
        host="0.0.0.0",
        port=int(os.getenv("WEBHOOK_PORT", "8080")),
        verification_tokens=verification_tokens,
        bot_name_mapping=bot_name_mapping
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

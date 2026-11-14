"""Flexible Feishu Debate with Config Support

Supports:
1. YAML config file for debate settings
2. Random agent generation
3. Environment variable overrides
"""

import os
import argparse
import yaml
import random
from pathlib import Path
from dotenv import load_dotenv
from typing import List, Dict, Any, Optional

from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig, AIProvider
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.agents.feishu_agent import FeishuDebateAgent
from agents_debate.utils.llm import AIProvider as LLMProvider
from agents_debate.utils.llm import create_llm_client

# Preset agent personas for random generation
AGENT_PERSONAS = {
    "support": [
        {
            "name": "Tech Optimist",
            "role": "You are a technology optimist who believes technological progress will drive human civilization development",
        },
        {
            "name": "Futurist",
            "role": "You are a futurist focused on predicting and analyzing technology trends",
        },
        {
            "name": "Innovation Expert",
            "role": "You are an innovation expert concerned with the positive impact of technological breakthroughs",
        },
        {
            "name": "Digital Transformation Advisor",
            "role": "You are a digital transformation advisor helping enterprises and governments embrace new technologies",
        },
    ],
    "oppose": [
        {
            "name": "Ethics Scholar",
            "role": "You are an AI ethics researcher concerned with potential risks and moral issues of technological development",
        },
        {
            "name": "Sociologist",
            "role": "You are a sociologist concerned with the impact of technology on social structure and interpersonal relationships",
        },
        {
            "name": "Conservative Expert",
            "role": "You are a conservative expert advocating caution with new technologies",
        },
        {
            "name": "Risk Analyst",
            "role": "You are a risk analyst focused on assessing potential risks brought by new technologies",
        },
    ],
    "neutral": [
        {
            "name": "Economist",
            "role": "You are an economist analyzing issues from an economic perspective",
        },
        {
            "name": "Data Scientist",
            "role": "You are a data scientist focused on data-driven objective analysis",
        },
        {
            "name": "Policy Researcher",
            "role": "You are a policy researcher analyzing issues from policy and regulatory perspectives",
        },
        {
            "name": "Neutral Observer",
            "role": "You are a neutral observer dedicated to comprehensive analysis of all aspects of issues",
        },
    ],
}


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load debate configuration from YAML file

    Args:
        config_path: Path to config file (default: config/debate_config.yaml)

    Returns:
        Configuration dict
    """
    if config_path is None:
        # Check default locations
        default_paths = [
            "config/debate_config.yaml",
            "config/debate_config.yml",
            "debate_config.yaml",
            ".debate_config.yaml",
        ]
        for path in default_paths:
            if Path(path).exists():
                config_path = path
                break

    if config_path and Path(config_path).exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        print(f"✅ Loaded config from: {config_path}")
        return config

    print("⚠️ No config file found, using defaults and environment variables")
    return {}


def generate_random_agents(num_agents: int, topic: str = None) -> List[AgentConfig]:
    """Generate random agent configurations

    Args:
        num_agents: Number of agents to generate
        topic: Optional topic for context-aware persona selection

    Returns:
        List of AgentConfig
    """
    agents = []

    # Ensure balanced stances
    if num_agents == 2:
        stances = ["support", "oppose"]
    elif num_agents == 3:
        stances = ["support", "neutral", "oppose"]
    else:
        # For more agents, add more support/oppose
        stances = ["support", "oppose"]
        for _ in range(num_agents - 2):
            stances.append(random.choice(["support", "neutral", "oppose"]))

    for i, stance in enumerate(stances[:num_agents]):
        # Randomly select a persona for this stance
        persona_pool = AGENT_PERSONAS[stance]
        selected = random.choice(persona_pool)

        agents.append(AgentConfig(name=selected["name"], stance=stance, role=selected["role"]))

    return agents


def create_debate_config(
    config_dict: Dict[str, Any], env_overrides: bool = True
) -> tuple[DebateConfig, str]:
    """Create DebateConfig from dict and environment variables

    Args:
        config_dict: Configuration dictionary from YAML
        env_overrides: Allow environment variables to override config

    Returns:
        (DebateConfig, feishu_chat_id)
    """
    # Topic (priority: config file > env > default)
    topic = config_dict.get("topic")
    if env_overrides:
        topic = os.getenv("DEBATE_TOPIC", topic)
    topic = topic or "AI will surpass human intelligence within 10 years"

    # Description
    description = config_dict.get("description")
    if env_overrides:
        description = os.getenv("DEBATE_DESCRIPTION", "").strip() or description
    if isinstance(description, str):
        description = description.strip() or None

    # Chat ID
    chat_id = config_dict.get("feishu_chat_id")
    if env_overrides:
        chat_id = os.getenv("FEISHU_GROUP_CHAT_ID", chat_id)
    if not chat_id:
        raise ValueError("FEISHU_GROUP_CHAT_ID must be set in config or environment")

    # Agents configuration
    agents_config = config_dict.get("agents", {})
    agents: List[AgentConfig] = []

    if agents_config.get("use_random", False):
        # Random generation
        num_agents = agents_config.get("count", 3)
        agents = generate_random_agents(num_agents, topic)
        print(f"🎲 Generated {num_agents} random agents")
    elif agents_config.get("list"):
        # Use predefined list from config
        for agent_dict in agents_config["list"]:
            agents.append(AgentConfig(**agent_dict))
        print(f"📋 Loaded {len(agents)} agents from config")
    else:
        # Default: auto-generate based on available bots
        print("⚠️ No agent configuration found, will auto-generate based on available bots")

    # Termination config
    term_dict = config_dict.get("termination", {})
    termination = TerminationConfig(
        max_rounds=term_dict.get("max_rounds", 3),
        enable_early_termination=term_dict.get("enable_early_termination", True),
    )

    # AI Provider
    provider_name = os.getenv("AI_PROVIDER", config_dict.get("ai_provider", "minimax"))
    provider_name = str(provider_name).strip().lower()
    provider_map = {
        "openrouter": AIProvider.OPENROUTER,
        "anthropic": AIProvider.ANTHROPIC,
        "openai": AIProvider.OPENAI,
        "minimax": AIProvider.MINIMAX,
    }
    if provider_name not in provider_map:
        raise ValueError(
            f"Unsupported AI_PROVIDER {provider_name!r}; expected one of "
            f"{', '.join(provider_map)}"
        )
    ai_provider = provider_map[provider_name]

    # Other settings
    debate_config = DebateConfig(
        topic=topic,
        description=description,
        agents=agents,
        termination=termination,
        shuffle_speakers=config_dict.get("shuffle_speakers", True),
        ai_provider=ai_provider,
    )

    return debate_config, chat_id


def create_agent_llm_client(debate_config: DebateConfig):
    """Create the legacy participant client from the resolved debate provider."""
    return create_llm_client(provider=LLMProvider(debate_config.ai_provider.value))


def run_feishu_debate(config_path: Optional[str] = None):
    """Run debate with Feishu integration

    Args:
        config_path: Optional path to YAML config file
    """

    # Load configuration
    config_dict = load_config(config_path)
    debate_config, chat_id = create_debate_config(config_dict)

    print(f"\n{'='*60}")
    print(f"🎯 Debate Topic: {debate_config.topic}")
    print(f"{'='*60}\n")

    # Initialize Feishu bot manager
    bot_manager = MultiFeishuBotManager.from_env()
    bots = bot_manager.get_all_bots()
    bot_ids = list(bots.keys())

    if not bots:
        raise ValueError(
            "No Feishu bots configured. Please set FEISHU_APP_ID_* and FEISHU_APP_SECRET_*"
        )

    print(f"🤖 Available Feishu bots: {len(bots)}")

    # Use the provider resolved from AI_PROVIDER/YAML so participant and
    # moderator/judge clients cannot silently disagree.
    llm_client = create_agent_llm_client(debate_config)

    # Create agents
    # If config has predefined agents, use those
    # Otherwise, create based on available bots
    if debate_config.agents:
        # Use config-defined agents
        agents_config = debate_config.agents
    else:
        # Auto-generate based on available bots
        agents_config = generate_random_agents(len(bots), debate_config.topic)
        print(f"🎲 Auto-generated {len(agents_config)} agents based on {len(bots)} bots")

    agents = []
    for i, agent_config in enumerate(agents_config):
        bot_id = bot_ids[i % len(bot_ids)]
        bot = bots[bot_id]

        agent = FeishuDebateAgent(
            name=agent_config.name,
            feishu_provider=bot,
            chat_id=chat_id,
            llm_client=llm_client,
            stance=agent_config.stance,
            role=agent_config.role,
        )
        agents.append(agent)
        print(f"  ✅ {agent_config.name} ({agent_config.stance}) -> {bot_id}")

    print()

    # Update config with actual agents
    debate_config.agents = [AgentConfig(name=a.name, stance=a.stance, role=a.role) for a in agents]

    # Create orchestrator
    orchestrator = DebateOrchestrator(feishu_chat_id=chat_id, feishu_bot_manager=bot_manager)

    prebuilt_agents = {agent.name: agent for agent in agents}
    orchestrator.setup(debate_config, prebuilt_agents=prebuilt_agents)

    # Run debate
    print("🚀 Starting debate...\n")
    result = orchestrator.run_debate()

    print(f"\n{'='*60}")
    print("📊 Debate Complete")
    print(f"{'='*60}\n")

    return result


def main(argv=None):
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Run Feishu debate with flexible configuration")
    parser.add_argument("mode", nargs="?", choices=("debate", "webhook"), default="debate")
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default=None,
        help="Path to YAML config file (default: config/debate_config.yaml)",
    )
    parser.add_argument(
        "--random", "-r", action="store_true", help="Use random agent generation (overrides config)"
    )
    parser.add_argument("--topic", "-t", type=str, default=None, help="Override debate topic")
    parser.add_argument("--confirm-live", action="store_true")

    args = parser.parse_args(argv)
    if not args.confirm_live:
        print("No Feishu activity started. Re-run with --confirm-live to authorize live activity.")
        return 2

    load_dotenv()

    if args.mode == "webhook":
        from agents_debate.server.webhook_server import run_server

        run_server()
        return 0

    # Handle overrides
    if args.topic:
        os.environ["DEBATE_TOPIC"] = args.topic

    try:
        if args.random:
            # Force random generation
            # Create a temporary config path to trigger random mode
            result = run_feishu_debate(config_path=None)
            # We need to modify the function to accept direct config dict
            # For now, this is a placeholder
        else:
            result = run_feishu_debate(config_path=args.config)
    except (FileNotFoundError, ValueError, yaml.YAMLError) as exc:
        print(f"Invalid Feishu debate configuration: {exc}")
        return 2

    return result


if __name__ == "__main__":
    raise SystemExit(main())

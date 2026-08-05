"""Debug script to test Feishu debate flow with detailed logging"""

import os
import sys
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv()

from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig, AIProvider
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.agents.feishu_agent import FeishuDebateAgent
from agents_debate.utils.llm import create_llm_client

# Get configuration
topic = os.getenv("DEBATE_TOPIC", "AI will surpass human intelligence within 10 years")
chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

print(f"=== Configuration ===")
print(f"Topic: {topic}")
print(f"Chat ID: {chat_id}")
print()

# Initialize bot manager
bot_manager = MultiFeishuBotManager.from_env()
bots = bot_manager.get_all_bots()
bot_ids = list(bots.keys())

print(f"=== Available Bots ({len(bot_ids)}) ===")
for bot_id in bot_ids:
    print(f"  - {bot_id}")
print()

# Create LLM client
provider_name = os.getenv("AI_PROVIDER", "minimax")
llm_client = create_llm_client(provider=AIProvider.MINIMAX)

# Create FeishuDebateAgent instances
agents = []
stances = ["support", "oppose", "neutral", "support"]

for i, bot_id in enumerate(bot_ids):
    bot = bots[bot_id]
    stance = stances[i % len(stances)]

    print(f"Creating agent {i+1}: {stance} stance")

    agent = FeishuDebateAgent(
        name=f"Bot_{i+1}",
        feishu_provider=bot,
        chat_id=chat_id,
        llm_client=llm_client,
        stance=stance,
        role=f"{stance} expert"
    )
    agents.append(agent)

print()
print(f"=== Created {len(agents)} agents ===")

# Create configuration
agent_configs = [
    AgentConfig(
        name=agent.name,
        stance=agent.stance,
        role=agent.role
    )
    for agent in agents
]

config = DebateConfig(
    topic=topic,
    agents=agent_configs,
    termination=TerminationConfig(max_rounds=2),  # Only 2 rounds for testing
    shuffle_speakers=True,
    ai_provider=AIProvider.MINIMAX
)

# Create orchestrator
orchestrator = DebateOrchestrator()
prebuilt_agents = {agent.name: agent for agent in agents}
orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

print()
print(f"=== Starting debate ===")
print(f"Agents: {', '.join([a.name for a in agents])}")
print()

# Run debate
result = orchestrator.run_debate()

print()
print(f"=== Debate Results ===")
print(f"Success: {result.get('success')}")
if result.get('success'):
    state = result.get('state')
    print(f"Total messages: {len(state.get('messages', []))}")
    print(f"Rounds: {state.get('current_round')}")
    print(f"Stage: {state.get('current_stage').value}")

    # Count messages per agent
    from collections import Counter
    agent_messages = Counter()
    for msg in state.get('messages', []):
        if msg.get('role') == 'AGENT':
            agent_messages[msg.get('agent_name')] += 1

    print()
    print(f"=== Message count per agent ===")
    for agent_name, count in agent_messages.most_common():
        print(f"  {agent_name}: {count} messages")
else:
    print(f"Error: {result.get('error')}")

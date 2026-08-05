"""Test Structured Debate Agent"""

import os
import sys
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv()

from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig, AIProvider
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.agents.structured_agent import StructuredDebateAgent
from agents_debate.utils.llm import create_llm_client, AIProvider
from agents_debate.utils.research import create_research_storage

# Create LLM client
llm_client = create_llm_client(provider=AIProvider.MINIMAX)

# Create research storage
research_storage = create_research_storage()

# Create structured agents
agents = []

agents.append(StructuredDebateAgent(
    name="Tech Expert",
    stance="support",
    role="Technology optimist who believes in rapid AI development",
    llm_client=llm_client,
    research_storage=research_storage,
    structured_format="yaml",
    parse_output=True
))

agents.append(StructuredDebateAgent(
    name="Conservative Expert",
    stance="oppose",
    role="Cautiously views AI development, focuses on risks and limitations",
    llm_client=llm_client,
    research_storage=research_storage,
    structured_format="yaml",
    parse_output=True
))

agents.append(StructuredDebateAgent(
    name="Neutral Analyst",
    stance="neutral",
    role="Objective analysis, weighing pros and cons",
    llm_client=llm_client,
    research_storage=research_storage,
    structured_format="yaml",
    parse_output=True
))

# Create config
agent_configs = [
    AgentConfig(name=a.name, stance=a.stance, role=a.role)
    for a in agents
]

config = DebateConfig(
    topic="AI will surpass human intelligence within 10 years",
    agents=agent_configs,
    termination=TerminationConfig(max_rounds=2),
    shuffle_speakers=True,
    ai_provider=AIProvider.MINIMAX,
    enable_research=True
)

# Create orchestrator
orchestrator = DebateOrchestrator()
prebuilt_agents = {agent.name: agent for agent in agents}
orchestrator.setup(config, prebuilt_agents=prebuilt_agents)

# Run debate
print("\n" + "="*60)
print("🎯 Structured Debate Test")
print("="*60 + "\n")

result = orchestrator.run_debate()

print("\n" + "="*60)
print("📊 Test Complete")
print("="*60)
print(f"\nSuccess: {result.get('success')}")
if result.get('export_path'):
    print(f"Exported to: {result['export_path']}")

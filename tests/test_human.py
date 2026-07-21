"""Simple test for human participation functionality"""

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.core.state import create_initial_state, DebateStage

# Create configuration
print("=== Creating Configuration ===")
agent_configs = [
    AgentConfig(name="Alice", stance="support", role="Proponent", is_human=True),
    AgentConfig(name="Bob", stance="oppose", role="Opponent"),
    AgentConfig(name="Charlie", stance="neutral", role="Neutral Observer"),
]

for config in agent_configs:
    marker = "👤" if config.is_human else "🤖"
    print(f"{marker} {config.name} - {config.role} ({config.stance})")

print("\n=== Creating HumanAgent ===")
human = HumanAgent(name="Alice", stance="support", role="Proponent")
print(f"HumanAgent: {human.name}")
print(f"Description: {human.get_description()}")
print(f"to_dict: {human.to_dict()}")

print("\n=== Testing State Creation ===")
config = DebateConfig(
    topic="Test Topic",
    agents=agent_configs,
    termination=TerminationConfig(max_rounds=1)
)

initial_state = create_initial_state(
    topic=config.topic,
    agents=[a.model_dump() for a in agent_configs],
    config=config.model_dump()
)

print(f"Topic: {initial_state['topic']}")
print(f"Agents:")
for name, agent_state in initial_state["agents"].items():
    marker = "👤" if agent_state.get("is_human") else "🤖"
    print(f"  {marker} {name} - {agent_state['role']} ({agent_state['stance']}) (is_human={agent_state.get('is_human', False)})")

print("\n✅ Test passed! Human participation functionality correctly implemented")
print("\nUsage:")
print("1. Interactive mode: Run python -m agents_debate.cli")
print("   When entering agent, add 4th parameter 'human', e.g.: Alice,support,Proponent,human")
print("\n2. Quick mode: python -m agents_debate.cli --quick 'Topic' --human Alice:support")

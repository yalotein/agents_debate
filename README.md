# agents_debate - Multi-Agent Debate Platform

A LangGraph-based multi-agent debate system that enables multiple AI agents to discuss topics in a virtual conference room and reach consensus or conclusions.

## 🎯 Features

- 🗣️ **Multi-Agent Participation** - Support N agents participating simultaneously
- 🎯 **Clear Roles** - Each agent has a defined identity, stance, and responsibilities
- 🤖 **Smart Moderator** - Automatically manages speaking order and debate termination
- 💾 **Shared Memory** - Integration with agents_memory for storing arguments and evidence
- 🔄 **Multiple Termination Conditions** - Consensus detection, max rounds, viewpoint convergence
- 📊 **Visualized Process** - Complete debate history and JSON export
- 🔌 **Provider Agent** - Support Claude Code CLI / Codex CLI as agent backend
- 🔗 **Feishu Integration** - Debate directly in Feishu groups with multi-bot support
- 📝 **Structured Output** - Optional YAML/TOML/JSON format for "conclusion-first" debate
- 🔬 **Research Reports** - Agents generate research reports before speaking

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    CLI/Web Interface                         │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   DebateOrchestrator                         │
│              (Debate Orchestrator / Flow Control)              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   LangGraph StateGraph                       │
│                                                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │ Agent A  │  │ Agent B  │  │ Agent C  │  │ Agent D  │  │
│  │  (Pro)   │  │  (Con)   │  │ (Expert) │  │(Expert)  │  │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  │
│       │            │            │            │            │
│       └────────────┴────────────┴────────────┘            │
│                            │                                 │
│                    ┌───────▼───────┐                        │
│                    │   Moderator   │                        │
│                    │  (Router)     │                        │
│                    └───────┬───────┘                        │
│                            │                                 │
│                    ┌───────▼───────┐                        │
│                    │  Termination  │                        │
│                    │   Check Node  │                        │
│                    └───────┬───────┘                        │
│                            │                                 │
│                    ┌───────▼───────┐                        │
│                    │ agents_memory │                        │
│                    │   (MCP)       │                        │
│                    └───────────────┘                        │
└─────────────────────────────────────────────────────────────┘
```

## Installation

```bash
# Clone repository
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate

# Install dependencies (Python 3.11+)
pip install -r requirements.txt
```

Detailed options (Docker, GUI, optional integrations): [docs/installation.md](docs/installation.md).

## Quick Start

**Recommended for new users**: See [examples/HOW_TO_DEBATE.md](examples/HOW_TO_DEBATE.md) to learn how to quickly start a new debate.

Or run `quick_start.py` directly:

```bash
python examples/quick_start.py
```

### Basic Debate (Programmatic)

```python
from agents_debate import AgentConfig, DebateConfig, DebateOrchestrator, TerminationConfig

config = DebateConfig(
    topic="Should we implement a 4-day work week?",
    agents=[
        AgentConfig(name="HR Expert", stance="support", role="Proponent"),
        AgentConfig(name="CFO", stance="oppose", role="Opponent"),
        AgentConfig(name="Tech Lead", stance="neutral", role="Technical Advisor"),
    ],
    termination=TerminationConfig(max_rounds=5),
)

orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")
orchestrator.setup(config)
result = orchestrator.run_debate()
print(result["conclusion"])
```

### Command Line Interface

```bash
# Run interactive debate
python -m agents_debate.cli

# Quick mode with a topic
python -m agents_debate.cli "Should we implement a 4-day work week?" --rounds 3
```

## Configuration

### AI Provider

Debate agents are driven through the **Claude Code CLI** (ProviderAgent architecture) — no LLM API keys are needed for debate participants. The legacy direct-API providers (OpenRouter/Anthropic/OpenAI/MiniMax) still exist in `agents_debate/utils/llm.py` for auxiliary nodes, but are optional: Moderator and Judge degrade to heuristic mode without a key.

### Provider Agent (Claude Code CLI)

```python
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.core.config import DebateConfig, AgentConfig

# Create orchestrator with Provider Agent
orchestrator = DebateOrchestrator(
    use_provider_agent=True,      # Enable Provider Agent
    provider_type="claude_code"   # Use Claude Code CLI
)

# Configure debate (role field will be used as persona)
config = DebateConfig(
    topic="Should we implement a 4-day work week?",
    agents=[
        AgentConfig(
            name="Economist",
            stance="neutral",
            role="A senior economist analyzing from cost-benefit perspective"
        ),
        # ... more participants
    ]
)

orchestrator.setup(config)
result = orchestrator.run_debate()
```

### agents_memory Integration

Shared memory persists every debate into [agents_memory](https://github.com/yalotein/agents_memory) — arguments become findings, citations become claim provenance, and agents can recall earlier debates.

```bash
export AGENTS_MEMORY_DSN="postgresql://am_app:pw@localhost:5432/agents_memory"
# Auto-enables when the DSN is set; debates run unchanged without it.
```

See [docs/agents_memory_integration.md](docs/agents_memory_integration.md) for setup and verification.

### Feishu Integration

Debate directly in Feishu groups with multi-bot support:

```bash
# Configure environment
export FEISHU_APP_ID_1="cli_xxx"
export FEISHU_APP_SECRET_1="xxx"
export FEISHU_GROUP_CHAT_ID="oc_xxx"

# Run Feishu debate
python examples/feishu_debate.py
```

**Features**:
- Multi-bot support (2-4 bots in one debate)
- Moderator and Judge messages sent to Feishu
- All agent arguments visible in group
- JSON export of complete debate history

See [docs/feishu_setup_guide.md](docs/feishu_setup_guide.md) for detailed setup instructions.

### Structured Output

Optional YAML/TOML/JSON format for "conclusion-first" debate:

```python
from agents_debate.agents.structured_agent import StructuredDebateAgent

agent = StructuredDebateAgent(
    name="Expert",
    stance="support",
    role="Domain expert",
    llm_client=llm_client,
    structured_format="yaml"  # yaml | toml | json
    parse_output=True
)
```

Output format:
```yaml
conclusion:
  statement: "Core stance"
  confidence: 0.8

arguments:
  - point: "Argument 1"
    evidence: ["Evidence 1", "Evidence 2"]
    strength: strong

summary:
  key_takeaways: ["Key point 1", "Key point 2"]
```

## 🎯 Hot Topic Research Examples

### Example 1: Kimi K3 Architecture Evaluation

**Topic**: Is Kimi K3 a world-class AI model architecture

**Participants**:
- Algorithm Architecture Expert (Proponent)
- Inference Performance Expert (Neutral)
- User Experience Officer (Neutral)
- Skeptical Analyst (Opponent)

**Run with**:
```bash
python examples/test_kimi_k3_feishu.py
```

**Debate Focus**:
- Technical advantages of MoE architecture
- Inference performance and cost-effectiveness
- Practical value of long-text capabilities
- Objective comparison with GPT-4/Claude

### Example 2: Biomedical Debate

**Topic**: Can IL11 and IL6 pathway drug design solve human immune aging

**Camps**:
- **Pro**: Immunologists, drug development experts
- **Con**: Clinical doctors, pathologists

**Run with**:
```bash
python examples/test_biotech_feishu.py
```

**Debate Focus**:
- Animal experimental evidence for IL11 inhibition
- Distance from basic research to clinical practice
- Limitations of single-pathway solutions
- Drug safety and risk assessment

## Debate Process

1. **Opening Statements** - Each party states their initial position
2. **Rebuttal Stage** - Parties rebut opposing viewpoints
3. **Additional Arguments** - New evidence and perspectives
4. **Closing Statements** - Each party summarizes core points
5. **Termination Check** - Moderator determines if discussion should end
6. **Conclusion Generation** - Final conclusion based on discussion content

## Termination Conditions

The moderator considers the following conditions when determining whether to terminate:

- **Consensus Reached** - All parties agree
- **Max Rounds Reached** - Exceeds preset debate rounds
- **Viewpoint Convergence** - No new viewpoints emerge
- **Clear Divergence Points** - Core differences are clear, no need to continue

## Development

```bash
# Run tests
pytest tests/

# Code formatting
black agents_debate/

# Type checking
mypy agents_debate/
```

## Roadmap

- **v0.1** — ProviderAgent debates (CLI/GUI/Feishu), human-in-the-loop @mentions, structured output, agents_memory integration
- **v0.2** — cross-debate knowledge recall in agent prompts, richer memory retrieval in GUI, Codex CLI provider
- **v1.0** — stable plugin API for custom providers/nodes, Docker one-command deployment, packaged releases

## Documentation

Full docs index: [docs/README.md](docs/README.md) · Installation: [docs/installation.md](docs/installation.md) · Architecture: [docs/architecture.md](docs/architecture.md) · API: [docs/api.md](docs/api.md)

## License

MIT License

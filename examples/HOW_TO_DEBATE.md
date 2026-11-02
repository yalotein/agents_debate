# How to Start a New Debate

## The Simplest Way

Edit the `quick_start.py` file, modify three sections:

```python
# 1. Set the topic
TOPIC = "Your topic here?"

# 2. Set participants
PARTICIPANTS = [
    AgentConfig(
        name="Participant Name",
        stance="neutral",  # support | oppose | neutral — reaches the debater prompt
        role="Detailed persona description: identity, background, values, perspective",
        temperature=0.7
    ),
    # Add more participants...
]

# 3. Set number of rounds
MAX_ROUNDS = 3
```

Then run (Python 3.13 environment with `pip install -r requirements.txt`;
debaters need the `claude` CLI logged in — no LLM API keys):

```bash
python examples/quick_start.py --confirm-live
```

---

## Participant Persona Templates

### Economist
```python
AgentConfig(
    name="Dr. Economist",
    stance="neutral",
    role="A senior economist who values efficiency, market mechanisms, and cost-benefit analysis",
    temperature=0.7
)
```

### Environmentalist
```python
AgentConfig(
    name="Green Activist",
    stance="neutral",
    role="An environmental activist focused on climate change, sustainable development, and intergenerational equity",
    temperature=0.7
)
```

### Entrepreneur
```python
AgentConfig(
    name="Tech Founder",
    stance="neutral",
    role="A tech company founder who values innovation, competition, and business viability",
    temperature=0.7
)
```

### Legal Scholar
```python
AgentConfig(
    name="Prof. Legal",
    stance="neutral",
    role="A law professor focused on rule of law, rights protection, and legal consequences",
    temperature=0.7
)
```

### Sociologist
```python
AgentConfig(
    name="Dr. Sociology",
    stance="neutral",
    role="A social researcher concerned with social justice, group welfare, and social stability",
    temperature=0.7
)
```

---

## Complete Example

```python
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig, AIProvider
import os

# Create orchestrator
orchestrator = DebateOrchestrator(
    use_provider_agent=True,
    provider_type="claude_code"
)

# Configure debate
config = DebateConfig(
    topic="Should we ban self-driving cars?",
    agents=[
        AgentConfig(name="Tech Expert", stance="neutral", role="..."),
        AgentConfig(name="Safety Expert", stance="neutral", role="..."),
        AgentConfig(name="Policy Maker", stance="neutral", role="..."),
    ],
    ai_provider=AIProvider.MINIMAX,
    api_key=os.getenv("MINIMAX_API_KEY"),
    termination=TerminationConfig(max_rounds=3)
)

# Run
orchestrator.setup(config)
result = orchestrator.run_debate()
```

---

## Tips

- **Number of participants**: 3-5 is recommended. Too few = single viewpoint, too many = hard to converge
- **Number of rounds**: 3-5 rounds is usually sufficient. More = repetition
- **Specific personas**: More specific personas lead to more interesting viewpoints
- **Set stance to neutral**: Let viewpoints emerge naturally, don't preset camps

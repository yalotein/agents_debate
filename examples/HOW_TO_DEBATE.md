# How to Start a New Debate

## From the command line

With the API and a runner up (`agents-debate serve --with-runner` on your own machine) and
after `agents-debate auth login`, one command creates a debate, starts it, follows it and
prints the result:

```bash
agents-debate run "Should we adopt a four-day work week?" \
    --seat Ana:support:claude_code --seat Ben:oppose:claude_code --seat Me:neutral:human
```

A `human` seat is yours: `run` asks you for that speech in the terminal. Members of the
workspace follow the same debate with `agents-debate debates events ID`; participants speak to
it with `agents-debate debates say ID "..."`.

## In Python, in this process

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
    ),
    # Add more participants...
]

# 3. Set number of rounds
MAX_ROUNDS = 3
```

Then run (Python 3.13 environment with `pip install -r requirements.txt`;
debaters and the judge need the `claude` CLI logged in — no model API keys):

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
    role="A senior economist who values efficiency, market mechanisms, and cost-benefit analysis"
)
```

### Environmentalist
```python
AgentConfig(
    name="Green Activist",
    stance="neutral",
    role="An environmental activist focused on climate change, sustainable development, and intergenerational equity"
)
```

### Entrepreneur
```python
AgentConfig(
    name="Tech Founder",
    stance="neutral",
    role="A tech company founder who values innovation, competition, and business viability"
)
```

### Legal Scholar
```python
AgentConfig(
    name="Prof. Legal",
    stance="neutral",
    role="A law professor focused on rule of law, rights protection, and legal consequences"
)
```

### Sociologist
```python
AgentConfig(
    name="Dr. Sociology",
    stance="neutral",
    role="A social researcher concerned with social justice, group welfare, and social stability"
)
```

---

## Complete Example

```python
from agents_debate import DebateOrchestrator
from agents_debate.core.config import DebateConfig, AgentConfig, TerminationConfig

# Create orchestrator
orchestrator = DebateOrchestrator(provider_type="claude_code")

# Configure debate
config = DebateConfig(
    topic="Should we ban self-driving cars?",
    agents=[
        AgentConfig(name="Tech Expert", stance="neutral", role="..."),
        AgentConfig(name="Safety Expert", stance="neutral", role="..."),
        AgentConfig(name="Policy Maker", stance="neutral", role="..."),
    ],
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

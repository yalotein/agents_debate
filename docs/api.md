# API Reference

Programmatic interfaces to agents_debate. For architecture background see [architecture.md](architecture.md).

## Python API

### DebateOrchestrator

```python
from agents_debate import AgentConfig, DebateConfig, DebateOrchestrator, TerminationConfig

config = DebateConfig(
    topic="Should remote work become the default?",
    agents=[
        AgentConfig(name="Pro", stance="support", role="Productivity researcher"),
        AgentConfig(name="Con", stance="oppose", role="Culture strategist"),
    ],
    termination=TerminationConfig(max_rounds=3),
)

orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")
orchestrator.setup(config)
result = orchestrator.run_debate()

if result["success"]:
    print(result["conclusion"])          # judge's final conclusion
    print(result["termination_status"])  # consensus level, reason
    # full transcript also exported to outputs/debate_<timestamp>.json
```

`DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")` is the supported construction; `provider_config={...}` forwards options (model, timeout, allowed tools) to the Claude Code sessions.

### Configuration models (`agents_debate.core.config`)

| Model | Key fields |
|---|---|
| `DebateConfig` | `topic`, `agents`, `termination`, `memory`, `workspace`, `provider_config` |
| `AgentConfig` | `name`, `stance` (`support`/`oppose`/`neutral`), `role`, `is_human`, `temperature` |
| `TerminationConfig` | `max_rounds`, consensus/convergence thresholds |
| `MemoryConfig` | `enabled`, `dsn`, `tenant`, `user` — see [agents_memory_integration.md](agents_memory_integration.md) |
| `WorkspaceConfig` | `background_docs`, `reference_links`, `initial_facts` |

### MemoryClient (`agents_debate.utils.memory`)

```python
from agents_debate.utils.memory import MemoryClient

client = MemoryClient()                # reads AGENTS_MEMORY_DSN
client.enabled                         # False when agents_memory absent/unreachable
inv = client.start_investigation(topic)
client.record_finding(claim, agent_name="Pro", stance="support")
client.get_debate_memory_summary()     # formatted context for agent prompts
client.recall_investigation(inv)       # what_matters_now / decided / still_open / why
client.close()
```

Every method degrades to a no-op when memory is disabled — never raises mid-debate.

### CLI

```bash
python -m agents_debate.cli                    # interactive mode
python examples/quick_start.py                 # scripted demo debate (topic is set in the file)
```

### GUI

```bash
streamlit run gui/app.py --server.port 8501
```

Programmatically the GUI is a thin client over the same API: it builds a `DebateConfig`, calls `DebateOrchestrator` in a background thread, and streams `MessageGateway` traffic to the page. Pause/resume/stop and @mentions map to `MessageGateway` calls.

## Control webhook (co-hosted scope)

The webhook server exposes control routes, guarded by a shared secret:
set `DEBATE_CONTROL_TOKEN` and send it as the `X-Debate-Token` header
(the control API returns 503 while the token is unset — it never fails
open).

| Route | Effect |
|---|---|
| `POST /api/control/pause` | pause after the current speech |
| `POST /api/control/resume` | resume; optional JSON body `{"message": "..."}` replays into the debate as a capped interrupt |
| `POST /api/control/stop` | stop the debate |
| `GET /api/status` | current gateway status |

These routes act on the message gateway **co-hosted in the same process**
— the one the GUI or CLI run registered. They cannot drive a gateway in
another process or on another machine; there is no cross-process control
plane (review 2026-10-04 M-31).

## Feishu integration API

```python
from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.orchestrator import DebateOrchestrator

manager = MultiFeishuBotManager.from_env()   # reads FEISHU_APP_ID_1..4 etc.
orchestrator = DebateOrchestrator(
    use_provider_agent=True,
    provider_type="claude_code",
    feishu_chat_id="oc_xxx",
    feishu_bot_manager=manager,
)
```

Runnable examples: `examples/feishu_debate.py`, setup guide [feishu_setup_guide.md](feishu_setup_guide.md).

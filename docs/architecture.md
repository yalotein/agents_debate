# Architecture

How agents_debate works: a LangGraph state machine turns a topic into a structured multi-agent debate, driven by full agent backends (Claude Code CLI) rather than raw LLM API calls.

## Big picture

```
                    ┌─────────────────────────────────────────┐
                    │           Entry points                  │
                    │  Streamlit GUI  ·  CLI  ·  Feishu group │
                    └───────────────────┬─────────────────────┘
                                        │
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │           DebateOrchestrator            │
                    │   config → agents → graph → results     │
                    └───────────────────┬─────────────────────┘
                                        │ build
                                        ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      LangGraph StateGraph                           │
│                                                                     │
│   ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌──────────┐  │
│   │  agent_A   │──▶│  agent_B   │──▶│  agent_C   │──▶│   ...    │  │
│   └─────┬──────┘   └─────┬──────┘   └─────┬──────┘   └────┬─────┘  │
│         └────────────────┴───────┬────────┴───────────────┘        │
│                                  ▼                                  │
│                        ┌────────────────┐                           │
│                        │    Moderator   │  speak-order / interrupt  │
│                        └───────┬────────┘                           │
│                                ▼                                    │
│                        ┌────────────────┐   should_terminate       │
│                        │  Termination   │────────────┐              │
│                        └───────┬────────┘            │              │
│                          continue│                   ▼              │
│                          (loop) │         ┌────────────────┐        │
│                                 │         │     Judge      │        │
│                                 └────────▶│  (conclusion,  │        │
│                                           │   consensus)   │        │
│                                           └────────────────┘        │
└─────────────────────────────────────────────────────────────────────┘
```

## Components

### DebateOrchestrator (`agents_debate/orchestrator.py`)

The single entry point. Responsibilities:

- build agents from `DebateConfig` (ProviderAgent by default, per the golden rule in CLAUDE.md)
- construct the LangGraph graph (one node per agent + moderator + termination + judge)
- own cross-cutting services: `MessageGateway` (HITL interrupts), memory client, research storage
- expose `setup(config)` / `run_debate()` and export the transcript to `outputs/*.json`

### Agents (`agents_debate/agents/`)

| Class | Role |
|---|---|
| `ProviderAgent` | **Default.** Wraps a full agent CLI (Claude Code) as a debater — the agent can browse, cite, and reason like a real assistant |
| `PersonaAgent` | Persona-driven agent over a direct LLM client (legacy path) |
| `DebateAgent` | Original stance-based agent (deprecated, warns on construction) |
| `HumanAgent` | A human participant via CLI/GUI input |
| `FeishuAgent` / `FeishuProviderAgent` | Debaters that speak through Feishu bots |

> ProviderAgent is the architecture of record: this deployment intentionally has no OpenRouter/OpenAI API keys, and auxiliary nodes (Moderator/Judge) degrade gracefully without one.

### Nodes (`agents_debate/nodes/`)

- **AgentNode** — one node per agent: collects pending @mentions (HITL), generates the response (interruptible), records the finding to shared memory, returns a `Command` back to the moderator.
- **ModeratorNode** — router: decides who speaks next, handles stage transitions (opening → rebuttal → counter → closing), applies speaker shuffling, routes @mention priority speaking.
- **TerminationNode** — evaluates max-rounds / consensus / convergence signals.
- **JudgeNode** — produces the final conclusion and consensus score (optional LLM, heuristic fallback).

### Human-in-the-loop (`core/message_gateway.py`)

The `MessageGateway` is a thread-safe interrupt channel shared by the GUI/Feishu and the graph. Any message typed mid-debate becomes either:

- an **interrupt** — the current agent's in-flight response is discarded and the moderator reroutes, or
- an **@mention** — the mentioned agent is moved to the front of the speaking order.

### Memory (`utils/memory.py`)

`MemoryClient` wraps the [agents_memory](https://github.com/yalotein/agents_memory) `MemoryRepo` API. One investigation per debate; each argument is a finding (agent + stance); citations become claim provenance. Optional and fail-safe — see [agents_memory_integration.md](agents_memory_integration.md).

### Providers (`agents_debate/providers/`)

- `ClaudeCodeProvider` — spawns/manages `claude` CLI sessions; the only implemented provider.
- `CodexProvider` — stub, reserved.
- `feishu_provider.py` / `feishu_longpoll_client.py` — Feishu bot transport (webhook + long-polling).

## Debate lifecycle

1. **Setup** — config validated, agents created, memory investigation opened.
2. **Opening** — each agent states its position (research report generated first if enabled).
3. **Rebuttal / counter** — moderator alternates; agents may cite sources; @mentions jump the queue.
4. **Termination check** — every round: max rounds, consensus level, convergence.
5. **Judgment** — JudgeNode summarizes; conclusion + consensus score returned; transcript exported.

## State

`DebateState` (TypedDict) carries `topic`, `messages`, `agents` (per-agent counters), `current_stage`, `current_round`, `termination_status`, and `config`. Stages are enumerated in `DebateStage` (INIT → OPENING → REBUTTAL → COUNTER → ADDITIONAL → CLOSING → CONCLUDED).

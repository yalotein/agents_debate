# Architecture

How agents_debate works: a LangGraph state machine turns a topic into a structured multi-agent debate, driven by full agent backends (Claude Code CLI or Codex CLI) rather than raw LLM API calls.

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
┌──────────────────────────────────────────────────────────────────────┐
│                 LangGraph StateGraph — Command-routed                 │
│                                                                      │
│                          ┌────────────────┐                          │
│        entry ──────────▶ │   Moderator    │  routing hub:           │
│                          │ (termination   │   · who speaks next     │
│                          │  check inside) │   · stage ladder        │
│                          └───┬────────┬───┘   · max-rounds /        │
│              Command(goto=…)  │        │       overlap /            │
│                    ┌─────────┘        │  Command(goto="judge_node") │
│                    ▼                  └──────────┐                  │
│        ┌─────────────────────…                   ▼                  │
│        │ agent_A · agent_B · …         ┌────────────────┐           │
│        │ (one node per participant)    │     Judge      │──▶ END    │
│        └─────────┬─────────…           │ (conclusion,   │           │
│                  │                     │  conclusion)   │           │
│                  │ Command(goto="moderator") after each speech      │
└──────────────────────────────────────────────────────────────────────┘
```

The Streamlit GUI lives in `gui/` and is run from a source checkout; `gui/` is not included in wheel or sdist artifacts. See the [deployment guide](DEPLOYMENT.md) for the supported package boundary.

## Components

### DebateOrchestrator (`agents_debate/orchestrator.py`)

The single entry point. Responsibilities:

- build agents from `DebateConfig` (ProviderAgent by default, per the golden rule in CLAUDE.md)
- construct the LangGraph graph (one node per agent + moderator + judge; routing is `Command(goto=...)`, there are no declared edges)
- own cross-cutting services: `MessageGateway` (HITL interrupts), memory client, research storage
- expose `setup(config)` / `run_debate()` and export the transcript to `outputs/*.json`

### Agents (`agents_debate/agents/`)

| Class | Role |
|---|---|
| `ProviderAgent` | **Default.** Wraps the selected Claude Code or Codex CLI as a debater; available search tools depend on the provider configuration |
| `PersonaAgent` | Persona-driven agent over a direct LLM client (legacy path) |
| `DebateAgent` | Original stance-based agent (deprecated, warns on construction) |
| `HumanAgent` | A human participant via CLI/GUI input |
| `FeishuAgent` / `FeishuProviderAgent` | Debaters that speak through Feishu bots |

> ProviderAgent is the architecture of record: this deployment intentionally has no OpenRouter/OpenAI API keys, and auxiliary nodes (Moderator/Judge) degrade gracefully without one.

### Nodes (`agents_debate/nodes/`)

- **AgentNode** — one node per agent: collects pending @mentions (HITL), generates the response (interruptible), records the finding to shared memory, returns a `Command` back to the moderator.
- **Structured output boundary** — JSON/YAML/TOML responses must have an object root, stay within 1 MiB of input text and 64 nested map/list levels, and contain no cyclic YAML aliases. Rejected structured output is not interpreted as data; the structured agent retains the raw response as speech text.
- **ModeratorNode** — router: decides who speaks next, handles stage transitions (opening → rebuttal → counter → closing), applies speaker shuffling, routes @mention priority speaking, and checks termination (max rounds / configured round-overlap threshold / flow-control decision) at every hop — there is no separate termination node.
- **JudgeNode** — the judge seat: one call on the debate's own CLI with web search off (tried twice). It writes a verdict with a JSON footer and stores the fixed `synthesis` shape (`method`, `text`, `recommendation`, `confidence`, `decisive_claims`, `decided`, `reason`) on the Judge message, the run result and the archive. Without a readable verdict the message is the honest "no synthesis" line plus facts computed from the transcript; only a decided verdict is written to memory. The displayed round-vocabulary-overlap indicator is computed from adjacent rounds and is not a measure of agreement; flow-control termination scores are separate.

### Human-in-the-loop (`core/message_gateway.py`)

The `MessageGateway` is a thread-safe interrupt channel shared by the GUI/Feishu and the graph. Each debate gets its own; `run_debate()` makes it the process's current gateway (so CLI and Feishu commands reach it) while the debate runs and resets it at the end. Interrupts queue in arrival order (at most 50 per debate). Any message typed mid-debate becomes either:

- an **interrupt** — the current agent's in-flight response is discarded and the moderator reroutes, or
- an **@mention** — the mentioned agent is moved to the front of the speaking order.

### Memory (`utils/memory.py`)

`MemoryClient` wraps the [agents_memory](https://github.com/yalotein/agents_memory) `MemoryRepo` API. One investigation per debate; each argument is a finding (agent + stance); citations become claim provenance. Optional and fail-safe — see [agents_memory_integration.md](agents_memory_integration.md).

### Providers (`agents_debate/providers/`)

- `ClaudeCodeProvider` — spawns/manages non-interactive `claude` CLI sessions on an allow list (`--tools WebSearch` or none, `--strict-mcp-config`, `--setting-sources ""`).
- `CodexProvider` — spawns/manages non-interactive `codex exec` sessions in a read-only sandbox; refuses to run unless `AD_ENABLE_CODEX=1`, because that sandbox does not block reads.
- `feishu_provider.py` / `feishu_longpoll_client.py` — Feishu bot transport (webhook + long-polling).

## Debate lifecycle

1. **Setup** — config validated, agents created, memory investigation opened.
2. **Opening** — each agent states its position. CLI providers use their configured search tools while generating a speech; the legacy direct-LLM path can generate a separate research report first.
3. **Rebuttal / counter** — moderator alternates; agents may cite sources; @mentions jump the queue.
4. **Termination check** — inside the moderator, every round: max rounds, configured overlap/flow-control threshold, or convergence decision.
5. **Judgment** — JudgeNode summarizes; a separate adjacent-round vocabulary-overlap indicator may be reported when measurable; transcript exported.

## State

`DebateState` (TypedDict) carries `topic`, `messages`, `agents` (per-agent counters), `current_stage`, `current_round`, `termination_status`, and `config`. Stages are enumerated in `DebateStage` (INIT → OPENING → REBUTTAL → COUNTER → ADDITIONAL → CLOSING → CONCLUDED).

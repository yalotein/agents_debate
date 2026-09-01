# agents_memory Integration Guide

agents_debate can persist every debate into [agents_memory](https://github.com/yalotein/agents_memory) — a self-hosted agent memory platform. When enabled, each debate becomes an **investigation**: every agent argument is stored as a **finding** (with agent name and stance), citations become **claim provenance** records, and the whole debate can be **recalled** later as a structured summary.

The integration is **optional and fail-safe**: without agents_memory, debates run exactly as before.

## How it works

```
┌────────────────────┐      MemoryClient (wrapper)      ┌──────────────────────┐
│  DebateOrchestrator│ ───────────────────────────────► │  agents_memory       │
│  · debate start    │   start_investigation(topic)     │  MemoryRepo API      │
│  · each argument   │   record_finding(claim,          │                      │
│  · citations       │     agent, stance)               │  append-only event   │
│  · debate end      │   record_claim_provenance(...)   │  log + projections   │
│                    │   recall_investigation()         │  (Postgres schema)   │
└────────────────────┘                                  └──────────────────────┘
```

- **One investigation per debate.** The topic becomes the title; the UUID is the investigation ID (also printed at debate start).
- **One finding per agent speech.** `detail` keeps the speaking agent and its stance (`support`/`oppose`/`neutral` mapped to agents_memory's `support`/`contradict`/`uncertain`).
- **Provenance for citations.** Claims with sources (URL / document / data / expert) are stored as claim-provenance rows with confidence.
- **Recall.** `MemoryClient.get_debate_memory_summary()` is injected into each agent's prompt so debaters reference earlier arguments; `recall_investigation()` returns the structured summary (`what_matters_now` / `decided` / `still_open` / `why`).

## Setup

### 1. Install the agents_memory package

agents_memory is imported directly (soft dependency):

```bash
# Option A: pip install from a local checkout
pip install -e /path/to/agents_memory

# Option B: put the repo on PYTHONPATH
export PYTHONPATH="/path/to/agents_memory:$PYTHONPATH"
```

Both `sqlalchemy>=2` and `psycopg[binary]>=3` must be installed (they come with the package's dependencies).

### 2. Configure the database

Point `AGENTS_MEMORY_DSN` at your agents_memory Postgres (role `am_app`, schema `agents_memory` provisioned by agents_memory's migrations):

```bash
# .env (agents_debate root)
AGENTS_MEMORY_DSN=postgresql://am_app:<password>@<host>:5432/postgres
AGENTS_MEMORY_API_KEY=sk_am_...        # reserved; unused on the direct-DSN path
```

When `AGENTS_MEMORY_DSN` is set, shared memory **auto-enables** — no config change needed. To disable explicitly, set `memory.enabled=False` in the `DebateConfig`.

### 3. Verify

```bash
# Hermetic unit tests (no database needed)
pytest tests/test_memory_integration.py -v

# Live end-to-end check
python - <<'EOF'
from agents_debate.utils.memory import MemoryClient
client = MemoryClient()  # reads AGENTS_MEMORY_DSN
inv = client.start_investigation("Integration check")
print("investigation:", inv)
client.record_finding(claim="It works", agent_name="Tester", stance="support")
print("summary:", client.get_debate_memory_summary())
client.close()
EOF
```

## Tuning

| Config (DebateConfig.memory) | Default | Meaning |
|---|---|---|
| `enabled` | auto | `None` = auto-enable when `AGENTS_MEMORY_DSN` is set |
| `dsn` | env var | Direct Postgres DSN (am_app role) |
| `tenant` | `agents_debate` | Tenant scope for all writes |
| `user` | `debate_system` | User scope for all writes |
| `auto_store` | `True` | Reserved for future selective storage |

## Failure behavior

| Situation | Behavior |
|---|---|
| agents_memory not installed | Warning at startup, memory disabled, debate runs |
| Database unreachable | Warning at startup, memory disabled, debate runs |
| Write error mid-debate | Per-call warning, debate continues |
| No investigation started yet | Read methods return empty/`{}`, writes lazily start one |

Memory failures can never abort or corrupt a debate — every operation is wrapped and degrades to a no-op.

## Where the data goes

Data is written to the `agents_memory` Postgres schema (see agents_memory's `extensions/memory/migrations/`):

- `investigation_events` — append-only log (source of truth)
- `findings` — one row per agent argument
- `claim_provenance` / `claim_content` / `sources` — citation graph (quotes stored redactable)
- Retrieve anytime via the agents_memory web UI / MCP server / `am` CLI

# agents_memory Integration Guide

agents_debate can persist AI-agent findings into [agents_memory](https://github.com/yalotein/agents_memory) — a self-hosted agent memory platform. When enabled, each debate becomes an **investigation**: AI-controlled agent speeches are stored as **findings** (with agent name and stance), and citations from those speeches become **claim provenance** records. HumanAgent/HITL intervention text remains in the local debate transcript/archive but is deliberately not copied to shared memory. The investigation can be **recalled** later as a structured summary.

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
- **One identity.** agents_memory 0.3 turns on row-level security: a write is accepted only in a personal workspace, where **tenant equals user**, or in a team workspace (`team_<hex>` tenant) whose member the user is. The working identity is **tenant = user = your agents_memory account id** (the `user_id` of your account), which also makes the debates visible when you sign in to agents_memory. Both default to `agents_debate`: a legal personal scope that no account owns, so it works from the CLI but is not shown in the agents_memory web UI. Setting only `tenant` makes `user` follow it.
- **One finding per AI-controlled agent speech.** `detail` keeps the speaking agent and its stance (`support`/`oppose`/`neutral` mapped to agents_memory's `support`/`contradict`/`uncertain`). HumanAgent intervention text is intentionally excluded from shared memory.
- **Provenance for AI-agent citations.** Claims with sources (URL / document / data / expert) from AI-controlled agents are stored as claim-provenance rows with confidence; HumanAgent text is not persisted.
- **The conclusion.** A judge-LLM conclusion is stored as decided. The state-derived fallback (no judge LLM, the default setup) is no synthesis, so it is stored as an open claim, never as decided, and each human debater's line in it is replaced by "(human statement kept in the local archive only)". When a human took a seat, a judge-LLM conclusion is not stored at all, because it can quote them.
- **Recall.** `MemoryClient.get_debate_memory_summary()` is injected into each AI-controlled agent's prompt; HumanAgent turns do not fetch or receive this context. It can use the optional tenant-scoped semantic index for single-user/CLI configurations. That index is shared by all users in the same tenant: the supported `MemoryRepo.search_index()` API accepts a tenant, not a user, and indexed memory metadata does not currently carry `user_id`. If no index is configured or it is unavailable, the client requests investigations in the configured tenant/user scope and recalls summaries from at most the first 20 entries returned by `MemoryRepo.list_investigations()`, skipping the running debate's own investigation. This adapter does not sort that list itself, so ordering follows the upstream API response; it is not a project-guaranteed “most recent first” ordering or semantic ranking. `recall_investigation()` returns the structured summary (`what_matters_now` / `decided` / `still_open` / `why`).

  **Multi-user GUI boundary.** The GUI derives a stable opaque memory identity (`web_<hmac>`, used as both tenant and user) from the authenticated subject header supplied by a trusted reverse proxy. Configure `AGENTS_DEBATE_TRUSTED_USER_HEADER` and a random `AGENTS_DEBATE_USER_ID_SECRET` of at least 32 characters. Use an immutable subject ID, not a display name; keep the secret stable in the deployment secret store, since changing it changes every derived memory scope. The proxy must authenticate the user, remove client-supplied copies of the identity header, set its own subject ID, and be the only network path to the loopback-bound Streamlit process. When either variable is set and GUI memory is enabled, missing identity fails closed. With neither set, the GUI is single-user: it keeps the configured `tenant`/`user`, as the CLI does. In both modes the GUI disables semantic-index search and uses the database fallback. Do not expose the app publicly until the proxy identity path is configured and verified.

  The same trusted principal also owns GUI live runtimes and a per-user archive directory: another principal cannot reattach by guessing a run ID or load that user's GUI archive. When trusted proxy identity is configured, legacy archives in the shared root are not listed to authenticated GUI users. CLI and Feishu entrypoints continue to use their configured `tenant`/`user` and output directory unless they explicitly supply another scope.

## Setup

### 1. Install the agents_memory package

agents_memory is imported directly (soft dependency):

```bash
# Option A: pip install from a local checkout
pip install -e /path/to/agents_memory

# Option B: put the repo on PYTHONPATH
export PYTHONPATH="/path/to/agents_memory:$PYTHONPATH"
```

Both `sqlalchemy>=2` and `psycopg[binary]>=3` must be installed; `pip install -e ".[memory]"` in this repo installs both.

### 2. Configure the database

Point `AGENTS_MEMORY_DSN` at your agents_memory Postgres: role `am_app`, database `agents_memory` (the name agents_memory's provisioning creates), schema `agents_memory` from its migrations:

```bash
# .env (agents_debate root)
AGENTS_MEMORY_DSN=postgresql://am_app:<password>@<host>:5432/agents_memory
AGENTS_MEMORY_API_KEY=sk_am_...        # reserved; unused on the direct-DSN path
```

The adapter explicitly selects the psycopg 3 SQLAlchemy driver for ordinary
`postgresql://` and `postgres://` DSNs. This keeps behavior stable across
SQLAlchemy versions and does not require psycopg2 to be installed.

When `AGENTS_MEMORY_DSN` is set and `memory.enabled` is unset (`None`), shared memory **auto-enables** — no config change needed. An explicit `memory.enabled=False` opts out even when the environment DSN exists. If `memory.enabled=True` but no DSN is available from config or environment, startup emits an actionable warning and leaves memory disabled.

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
| `enabled` | `None` | `None` auto-enables only when `AGENTS_MEMORY_DSN` is set; `True` requires a DSN; `False` explicitly disables memory even when the environment DSN is set |
| `dsn` | env var | Direct Postgres DSN (am_app role) |
| `tenant` | `agents_debate` | Tenant scope for all writes; your agents_memory account id to see debates when you sign in there |
| `user` | same as `tenant` | agents_memory user scope; must equal `tenant` unless `tenant` is a `team_<hex>` team you belong to. Not an authenticated end-user identity |
| `semantic_index_enabled` | `True` | Enables tenant-only semantic search; GUI disables it when using per-user identity scopes |
| `auto_store` | `True` | Reserved for future selective storage |

## Failure behavior

| Situation | Behavior |
|---|---|
| agents_memory not installed | Warning at startup, memory disabled, debate runs |
| Explicitly enabled, but no DSN configured | Warning at startup, memory disabled, debate runs |
| Invalid DSN or adapter initialization error | Warning at startup (exception details omitted), memory disabled, debate runs |
| Database unreachable | Warning at startup naming the step (`connect failed`), memory disabled, debate runs |
| Database has no agents_memory schema | Warning at startup naming the step (`schema missing`), memory disabled, debate runs |
| Identity refused by row-level security | Warning at startup naming the step (`scope refused`) and the rule, memory disabled, debate runs |
| Write or recall error mid-debate | One warning per failure; memory turns off only after three failures in a row. The final conclusion write is still tried once. The run result says `"memory": "partial"` (otherwise `"ok"`, or `"off"` when memory never started); the debate continues |
| No investigation started yet | Read methods return empty/`{}`, writes lazily start one |

Memory failures can never abort or corrupt a debate — every operation is wrapped and degrades to a no-op. Startup warnings never include the exception text, which can carry the DSN.

Not fixed on this direct path: the process holds a database login (`am_app`) that can name any personal workspace. The plan replaces it with the agents_memory front door and an access key.

## Rows stored under the old identity

Before this change the defaults were tenant `agents_debate`, user `debate_system`. agents_memory 0.3 refuses that pair, so nothing new is written under it, and agents_debate never reads it again. Rows written there by an older agents_memory (and GUI rows under tenant `agents_debate`, user `web_<hmac>`) stay in the database untouched and unseen. The owner decides once, over the owner database connection, and records the decision in the issue register:

- **Move** them into the new personal scopes, once, as the database owner. This updates every `agents_memory` table that has both `tenant` and `user_id` (checked against a throwaway agents_memory 0.3 database):

  ```sql
  BEGIN;
  DO $$ DECLARE t text; BEGIN
    FOR t IN SELECT c.table_name FROM information_schema.columns c
             JOIN information_schema.tables tb ON tb.table_schema = c.table_schema
              AND tb.table_name = c.table_name AND tb.table_type = 'BASE TABLE'
             WHERE c.table_schema = 'agents_memory' AND c.column_name = 'user_id'
               AND EXISTS (SELECT 1 FROM information_schema.columns c2
                           WHERE c2.table_schema = 'agents_memory'
                             AND c2.table_name = c.table_name AND c2.column_name = 'tenant')
    LOOP
      -- CLI rows: (agents_debate, debate_system) -> (agents_debate, agents_debate)
      EXECUTE format('UPDATE agents_memory.%I SET user_id = tenant
                      WHERE tenant = ''agents_debate'' AND user_id = ''debate_system''', t);
      -- GUI rows: (agents_debate, web_<hmac>) -> (web_<hmac>, web_<hmac>)
      EXECUTE format('UPDATE agents_memory.%I SET tenant = user_id
                      WHERE tenant = ''agents_debate'' AND user_id LIKE ''web\_%%''', t);
    END LOOP;
  END $$;
  COMMIT;
  ```

- or **drop** them: leave them where they are (nothing reads them), or delete them with agents_memory's own retention tools.

Until the owner decides, they are left alone.

## Where the data goes

Data is written to the `agents_memory` Postgres schema (see agents_memory's `extensions/memory/migrations/`):

- `investigation_events` — append-only log (source of truth)
- `findings` — one row per AI-controlled agent speech (not HumanAgent/HITL input)
- `claim_provenance` / `claim_content` / `sources` — citation graph from AI-controlled speeches (quotes stored redactable)
- Retrieve anytime via the agents_memory web UI / MCP server / `am` CLI

# 25 · Memory code quality

**Lens:** structure, modularity and correctness in agents_memory
**Score:** **6.3 / 10**
**Bottom line:** The memory code is careful where it matters most (scoped SQL, idempotent writes, row-level security, a clean lint run), but three real bugs sit on documented paths: one shared rate limit of 20 fast requests (100 a minute) for the whole platform, a 'forget' that reports success when RAGFlow answers with an error, and a recall that only ever reads the oldest 70 findings. The package is also not something another project can depend on: it installs under the generic import name 'extensions' and has no thin client, which is why agents_debate reaches straight into the database.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Memory layer: code quality, structure and modularity

Role key: `memory-code-quality`. Reviewed commit `5677bdf` (tag v0.3.1) of agents_memory. Score: **6.3 / 10**.

### Scope read

Own code only: `extensions/` (memory, platform, auth, testing, claude-code-skills), `scripts/`, `deploy/`, `config/`, `pyproject.toml`, `setup.py`, `docs/architecture/repository-layout.md`, `dependencies.md`, `tests/test_repository_layout.py`, `tests/test_repo_hygiene.py`. The vendored `ragflow/` tree was read only to check which routes exist. Product code is about 23,100 lines in 113 modules; tests are about 49,000 lines.

Lint, as asked: `ruff check extensions scripts --statistics` printed nothing and exited 0 (ruff 0.16.9). Two limits of that result: `BLE001` (catch-all `except`) is switched off, and `E501` (line length) is not in the rule list.

### What is good

- **SQL is safe.** Every statement uses bound parameters. The only text placed into SQL is the schema constant and fixed fragments from one function (`extensions/memory/repo_models.py:80`).
- **Writes are atomic and repeatable.** The event row and its table row are written in one transaction, and a replay with the same key returns the first result (`extensions/memory/repo_base.py:141-194`, `repo_investigations.py:75-100`).
- **Row-level security has one door** (`extensions/memory/rls.py`), and the engine is built in one place (`extensions/memory/db.py`).
- **Routes and tools are split by job**: one resource per `app_routes_*.py`, one tool family per `server_tools_*.py`.
- **Scripts are documented and grouped** (`scripts/README.md`); `__pycache__` and `egg-info` are ignored, not tracked.

### Findings, worst first

| ID | Sev | Where | What |
|---|---|---|---|
| MCQ-01 | High | `extensions/platform/rate_limit.py:252` | One rate limit shared by all callers, before sign-in, also on health probes |
| MCQ-02 | High | `extensions/memory/ragflow_index.py:474` | Index delete treats an error reply as success |
| MCQ-03 | High | `extensions/memory/repo_reads.py:270` | Recall reads the oldest 70 findings, never the newest |
| MCQ-04 | Medium | `pyproject.toml:124` | Import name is `extensions`; no client package |
| MCQ-05 | Medium | `extensions/memory/repo_index.py:114` | Failed index copies are never retried or rebuilt |
| MCQ-06 | Medium | `extensions/memory/repo_reads.py:168` | `list_investigations` has no limit |
| MCQ-07 | Medium | `extensions/platform/mcp_http.py:40` | Three connection pools in one process |
| MCQ-08 | Medium | `setup.py:23` | Wheel ships six test fixture modules |
| MCQ-09 | Medium | `extensions/memory/__init__.py:7` | "Rebuilt from events" is not true |
| MCQ-10 | Medium | `deploy/requirements.platform.lock:379` | Two lock files have drifted; core deps unbounded |
| MCQ-11 | Low | `tests/test_repository_layout.py:11` | 500-line rule met partly by long lines |
| MCQ-12 | Low | `extensions/memory/repo_reads.py:23` | Claim id computed two different ways |

**MCQ-01 (executed).** `if self.config.rate_limit_enabled and not await self.global_limiter.is_allowed():` runs for every request, before the exempt-path check at line 264. Defaults are a burst of 20 and 100 a minute (`rate_limit_buckets.py:15-16`). A stub app with the real middleware gave `{200: 20, 429: 60}` for 80 calls to `/health`. Four debate agents making a few calls each lock out the Workbench and fail the `/ready` probe.

**MCQ-02 (executed).** `# Non-200 response — treat as already gone` then `return True`. With a mocked 503, `delete_memory`, the forget report and the retention helper all returned success. Retention then deletes the database row (`retention.py:434-446`), so the embedded text stays searchable and is never retried.

**MCQ-03 (read).** `ORDER BY created_at, id` with `LIMIT :findings_limit` (70). The repo's own test says "The 71st finding never reached the selection layer". A long debate's latest findings and decisions vanish from recall.

**MCQ-04 (executed).** `include = ["extensions*"]`. Next to another project's `extensions` package the import fails with `No module named 'extensions.memory'`. Importing `extensions.memory.repo`, as agents_debate does, loads 29 modules, httpx and cryptography, and starts a thread pool.

**MCQ-05 to MCQ-12** are detailed in the JSON record with quotes, cases and fixes.

### Were the splits made by job or by line count?

Mostly by job, with three signs of counting lines:

- `extensions/platform/_teams_api_support.py` and `_provision_key_support.py` are pytest fixtures ("pure move" from split test files) sitting in the product package.
- `RagflowIndex(DocumentOps)` and `MemoryRepo(_Base, _IndexProjection, ...)` are single classes spread over two and seven files through mixins.
- `retention.py` is exactly 500 lines, `repo_memories.py` 496, `ragflow_index.py` 493; 662 product lines are longer than the configured 100 characters.

### Lead verification

| Lead | Result |
|---|---|
| M2 gateway allowlist | Table and `DENY_RULE` default are present (`gateway/policy.py:43-82, 119-125`). I did not measure coverage. |
| M3 no module over 500 lines | Confirmed by count; see the note on how it is met (MCQ-11). |
| D2 debate seam uses the DSN | Confirmed. The second import root in `utils/memory.py:153` works only when a parent folder of the checkout is on the path. |
| D8 recall takes 20 "unsorted" | Partly refuted: the list is sorted newest first (`repo_reads.py:168`). It is unbounded (MCQ-06). |
| Root `__pycache__` | Refuted as a defect: git-ignored, zero tracked files. |
| `extensions/auth` vs `platform/auth` | Not duplicate code. Different jobs (key primitives; request dependency and throttle), but one topic in two places. |
| `setup.py` next to `pyproject.toml` | Confirmed, and its filter is incomplete (MCQ-08). |
| Unpinned core dependencies | Confirmed (MCQ-10). `requests` is used only by two scripts. |
| Tests colocated | 111 test files inside packages, 83 under `tests/`. `test_*` files are filtered from the wheel; six fixture modules are not. |
| 66 files in `scripts/` | Documented and grouped. One-offs: `test_dashscope.py`, `test_docmind.py`, `test_docmind_dataset.py`, `a2a_converse.py`, `interactive_client*.py`. |
| Dead modules | None found; every product module has a non-test importer. |
| `/_internal/rate_limit_stats` | Still unauthenticated at `rate_limit.py:401` after three earlier reviews; not reachable through the gateway. |

### Recommendations

1. Exempt probes and remove the shared bucket (MCQ-01).
2. Raise on non-200 in the index delete (MCQ-02).
3. Read the newest rows in recall (MCQ-03).
4. Add limits to list calls; build the MCP server once (MCQ-06, MCQ-07).
5. Add an index rebuild command (MCQ-05).
6. Rename the package to `agents_memory` and publish `agents-memory-client` (MCQ-04).
7. Move fixtures and tests out of the package; delete `setup.py`; one lock source (MCQ-08, MCQ-10).
8. Fix the "event-sourced" wording and stale version strings (MCQ-09).

### Two mechanical cleanups worth a commit each

1. Move the six fixture modules to `tests/_support/` and update their importers.
2. Port `scripts/chat_with_agent.py` and `scripts/test_docmind_dataset.py` to httpx, drop `requests` from core dependencies, and regenerate the image lock from `uv.lock`.

**Lean: -450 lines, -1 dependencies possible** (setup.py, the shared limiter, the two `/_internal` routes, duplicate server wiring, three one-off provider scripts; `requests`). A further 1,227 fixture lines leave the wheel without being deleted.

### What this role would do first

Fix the rate limiter. It is the one defect that takes the whole platform down for everyone with ordinary use: about a dozen lines in `extensions/platform/rate_limit.py` to skip `/health` and `/ready` and to switch the shared bucket off by default, plus one test. Until that lands, moving agents_debate onto the HTTP or MCP front door would make debates fail with 429 as soon as several agents write at once.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| Real package names: server 'agents_memory', client 'agents-memory-client' | Distribution 'agents-memory' installs a top-level package named 'extensions' (pyproject.toml:124). There is no client library. agents_debate imports extensions.memory.repo.MemoryRepo in-process and connects with the application DSN (utils/memory.py:151), skipping keys, the MCP guard and the rate limiter. | Two distributions. (1) 'agents-memory', import name 'agents_memory', the server: store, MCP, HTTP API, gateway, 'am' CLI. (2) 'agents-memory-client', import name 'agents_memory_client', depending on httpx only: 'MemoryClient(base_url, api_key, workspace_id=None)' with one method per verb in the existing registry (start_investigation, record_finding, record_ruled_out, record_claim_provenance, recall_investigation, list_investigations, remember, recall_memory, search_memory, forget), each a POST to /am/v1/tools/{name} with a bearer sk_am_ key, raising 'MemoryClientError(code, message, request_id)' from the existing error envelope. | Step 1: git mv extensions agents_memory and rewrite the 110 absolute imports, pyproject include and script, Dockerfile CMD, pytest testpaths (one mechanical commit; the repo already moved a package 'without facade' once). Step 2: add clients/python/ with its own pyproject and about 150 lines generated from agents_memory.memory.verbs, plus one test against a TestClient app. Step 3: in agents_debate replace _memory_api/_create_repo with MemoryClient, read AGENTS_MEMORY_URL and AGENTS_MEMORY_API_KEY, and delete the DSN path. |
| Package layout by job instead of by prefix and line count | extensions/memory holds 161 files in one flat folder: 71 product modules told apart by prefixes (repo_*, ragflow_*, server_tools_*, retention*), 90 test files, and FastAPI code (web_api.py). extensions/platform holds the app, the gateway and test fixtures. Identity code is split between extensions/auth and extensions/platform/auth. Two imports point the wrong way, from memory up to platform (memory/cli/__init__.py:92, memory/ragflow_migrate_chats.py:27). | agents_memory/ with folders that name a job: store/ (db, rls, repo and its parts, idempotency, migrations/), recall/ (recall, recall_select, recall_llm), ragflow/ (index, documents, datasets, tenants, admin, models, migrate), retention/, identity/ (apikey, principal, accounts, keymint, keyring, live_principal, throttle: the two auth folders merged), teams/, mcp/ (server, server_auth, tools/), http/ (app, routes/, tools_api, mcp_http, error_handlers, rate_limit, tracing), gateway/, cli/, web/. Rule: store, recall, ragflow, retention, identity and teams never import http, gateway or mcp. tests/ mirrors the tree and holds every test and fixture; setup.py is deleted. | Do it in the same commit series as the rename, one folder per commit with git mv only and no logic edits: tests and fixtures to tests/ first (lets setup.py go), then ragflow/, store/, identity/, mcp/, http/. Move 'classify' out of platform/error_handlers into memory/error_catalog and the owner-marker helpers into a shared module to remove the two upward imports. Add one test that fails if a lower folder imports an upper one. |
| One set of shared resources per process | create_app keeps an engine and a repo as attributes on functions (app.py:90, :110); web_api and mcp_http each build another full server with its own engine and RAGFlow client; two route factories build a RAGFlow client per request; shutdown disposes one of the three engines. | A small 'AppContext' dataclass (engine, repo, index, mcp_server) built once in the lifespan and stored on app.state. Routers, the tools RPC and the MCP transport all receive it. Lifespan exit closes the engine and the httpx clients. Exactly one pool per process, with pool size set from one env value. | First commit: in create_app pass server_factory=lambda: build_server(repo=_memory_repo(), keyring=Keyring(), env_credentials=False) to both create_tools_router and McpHttpTransport, and reuse _memory_repo()._index in the teams and datasets factories (about 10 lines). Second commit: replace the function-attribute singletons with app.state.ctx. |
| Rate limits per caller, never one shared bucket | Order in the middleware: per-IP window (50 a minute), then one global token bucket (10 a second, burst 20, 100 a minute) for all callers, both before authentication, both applied to /health and /ready. | Probes are never limited. Before sign-in: a per-IP window only, sized for a browser session. After sign-in on /am/v1/tools, /am/v1/mcp and /am/v1/agent: a per-credential bucket keyed by the key or session hash, sized for an agent (for example 600 a minute), so several agents behind one IP do not starve each other. No global bucket by default; if kept, it is a high safety ceiling. | Commit 1 is the MCQ-01 fix (exempt probes, global bucket off by default). Commit 2 adds a FastAPI dependency next to require_live_principal that takes a per-credential SlidingWindowLimiter from the existing LRU table and raises the existing RATE_LIMITED error; about 30 lines reusing rate_limit_buckets. |
| Index copies as an outbox with a rebuild command | After the Postgres commit a memory or finding is handed to a two-thread in-process pool; each copy may wait 30 seconds; failures and overflow are logged and forgotten; delete errors are read as success; there is no way to rebuild. | Table 'index_outbox' (event_id, tenant, op upsert or delete, attempts, last_error, done_at) written in the same transaction as the event. A worker loop drains it with retry and backoff. 'am admin index status' shows the backlog; 'am admin index rebuild --workspace' re-enqueues every row. Deletes go through the same outbox, so retention never removes a store row before its delete is confirmed. | Ship MCQ-02 (honest delete) and the rebuild command first: no schema change, about 60 lines, reuses upsert_memory. Add the outbox table and worker in the next release and remove the in-memory counters then. |

## Keys this role needs (names only)

- `AGENTS_MEMORY_TEST_QA_DSN`: Runs the 1,155 database-backed tests that are skipped today, including the recall-order and claim-id checks for MCQ-03 and MCQ-12.
- `AGENTS_MEMORY_DSN`: Runtime database role (am_app) the platform, the MCP server and today's agents_debate seam connect with.
- `AGENTS_MEMORY_MIGRATE_DSN`: Owner role used by migrations and by test seeding that must bypass row-level security.
- `AGENTS_MEMORY_MAINT_DSN`: Maintenance role for the retention job; needed to reproduce the purge path of MCQ-02 end to end.
- `AGENTS_MEMORY_API_KEY`: An sk_am_ access key to exercise /am/v1/tools and /am/v1/mcp, and later the proposed agents-memory-client.
- `RAGFLOW_API_KEY`: Turns on the real search index so the copy, search and delete paths (MCQ-02, MCQ-05) can be tested live.
- `RAGFLOW_BASE_URL`: Address of the RAGFlow instance those index tests talk to.
- `AM_RAGFLOW_TOKEN_KEYS`: Key ring for per-workspace RAGFlow tokens; without it /ready reports tenancy_not_configured.
- `AM_RAGFLOW_TENANT_SALT`: Second half of the per-workspace tenancy setup that /ready checks.
- `OPENAI_API_KEY`: Optional: the model-written recall summary instead of the built-in rule-based one.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| MCQ-01 | CONFIRMED | Re-ran the real middleware on a stub FastAPI app with RATE_LIMIT_* unset and got the reviewer's numbers: 80 GETs to /health gave 20x200 and 60x429, first 429 at request 21 with limit_type 'global'; with the per-IP limit off, 130 GETs to /am/v1/tools gave 21x200 and 109x429. The global check at line 252 sits above the exempt check at line 264, and line 68 exempts only '/health' (from the breaker, not the limiter); '/ready' is not exempt. extensions/platform/app.py:199 installs it with defaults and no env switch turns the global limiter off. Two parts of the failure scenario are overstated and should be corrected in the plan: (1) 24 fast calls do NOT lock anyone out for the rest of the minute - I measured 200 on /ready and /am/v1/tools one second later, because the bucket refills at 10 per second; the minute-long lockout needs 100 admitted requests in 60 s (measured: 100 admitted in 8 s, then /ready and /health both 429). (2) The compose probe (interval 10s, retries 5) needs about 50 s of straight failures to mark the container unhealthy, and 'restart: unless-stopped' does not restart on unhealthy. Default binds are loopback, so the unauthenticated lockout needs network reach. docs/architecture/agent-services.md documents the order and the 100 per minute default and tells multi-user deployments to raise it, so this is documented behaviour with a knob; I keep High because the probes cannot be exempted by any setting and the shipped default caps the whole platform at 100 requests per minute for all agents and users together. |
| MCQ-02 | CONFIRMED | Ran RagflowIndex with an httpx MockTransport and a fake binding store. For HTTP 503, 502, 500, 401 and 404 alike: _delete_memory_httpx returned True, delete_memory returned True, server_auth._index_purge_result returned {'index_purged': True}, and retention._purge_index_copy returned True. Only a transport exception (ConnectError) gave False. No guard elsewhere: _resolve_dataset reads the binding from Postgres, not RAGFlow, so a RAGFlow outage does not stop the call; the client has no raise-on-status hook; retention.py:446-460 deletes the store row and writes the audit event when the helper returns True; search_memory (server_tools_memory.py:177 -> repo_documents.py:38-39 -> ragflow_index.search) returns RAGFlow hits with no store check. No existing test covers a non-200 delete. The 2026-11-19 review did not file this (CODE-07 was about the SDK branch). Severity High stands: a purge is reported done when it was not. One caution for the fix: raise_for_status will also make a real HTTP 404 (for example a deleted dataset) count as failure, so retention would keep and retry that row forever; the fix should decide what a 404 means. |
| MCQ-03 | CONFIRMED | The three SELECTs at repo_reads.py:270-271, 284-285 and 305-306 are 'ORDER BY created_at, id' ascending with LIMIT, and recall.py:72 sets the findings cap to 10 x 7 = 70. I could not run the DB test (no test DSN), but I ran the selection layer directly with 90 findings where number 85 is 'decided': given the oldest 70 it returned decided = ['Nothing settled yet.'] and what_matters_now led with 'finding 70'; given all 90 or the newest 70 it returned decided = ['finding 85'] and led with 'finding 90'. So the selection layer ranks newest first while the SQL hands it the oldest rows. No warning is emitted. Two corrections to the finding: (1) 'can never appear' is too strong - the tool exposes since/until, and a caller who passes since reaches newer rows; the default call (the one the tool description says to make first thing in a session) stays stale. (2) The only shipped caller of repo.recall is the MCP tool (server_tools_investigations.py:179), which always passes budget_chars by default, so the budget.fetch block (limit 70, returned 70) is always present there; it is a hint, not a warning. The quoted test comment is at extensions/memory/test_integrity_polish.py:178, not tests/...:177. The oldest-first order is recorded as the resolution of gap 4 in docs/issues/2026-09-27-memory-wedge-gaps.md, so no prior record closed this as a defect. Severity High stands for investigations past 70 findings; below that count nothing is wrong. |

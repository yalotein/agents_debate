# 10. Target architecture: processes, data, runner, live rooms

- Status: proposed, 2026-11-21.
- Scope: the processes, the data model, the runner, live multi-user rooms, and the fate of every module in AD today. Capabilities, screens, the discussion protocol, memory and A2A have their own documents.
- Sources: the review folder [`../../../review/2026-11-21-three-layer-review/README.md`](../../../review/2026-11-21-three-layer-review/README.md) and the plan [`../2026-11-21-three-layer-rescue.md`](../2026-11-21-three-layer-rescue.md).

Summary:

1. AD stops owning identity. AM answers "who is this" over HTTP, and Postgres answers "may this person see this workspace" on every transaction.
2. Debate data lives in schema `agents_debate` inside AM's database. A table arrives in the wave whose code uses it.
3. A debate is a list of numbered events plus one saved engine state per accepted speech. Any runner can pick a debate up after a crash.
4. The API never starts a debater. The runner has no network port. Only the runner holds the agent CLI logins.
5. People in different places share one room through one ordered event stream. Every module in AD today has a named fate and a wave.

AD = `agents_debate` at f6d2a8d. AM = `agents_memory` at 5677bdf. Waves are the ones in the plan (0 to 10).
The SQL below is a sketch. It was not run. The named test in each section is the proof.

---

## 1. Components and processes

Wave 4 (API) and Wave 5 (runner). Closes RC-23, RC-24, DIFC-01, DIFC-02, ARCH-10 and the measured facts R6 and R8.
Check: `agents-debate serve --with-runner --host 0.0.0.0; echo $?` prints a non-zero code and the name of the rule.

```
              one public origin (TLS proxy)
   /am/*  ---------------------------+          everything else
                                     |                 |
 Browser (Vue app)    cookie ad_session -------------->|
 agents-debate CLI    bearer ams_ or sk_am_ ---------->|
 MCP client           bearer ------------------------->|
 Connected seat       seat token sk_ad_seat_ (turns) ->|
                                     v                 v
                    +----------------------+   +----------------------------------+
                    | AM platform          |<--| AD API  `agents-debate serve`    |
                    | accounts, sessions,  |   |  REST /ad/v1, event stream, MCP, |
                    | teams, invites, keys,|   |  static web files                |
                    | mail, memory tools   |   |  asks AM: GET /am/v1/me          |
                    +----------+-----------+   +----------------+-----------------+
                               | role am_app                    | role ad_app
                               v                                v
                    +-------------------------------------------------------------+
                    | Postgres 16, database agents_memory                         |
                    |   schema agents_memory        schema agents_debate          |
                    |   am_member_role()  <-------  ad_set_context()              |
                    +------------------------------^------------------------------+
                                                   | role ad_runner (lease only)
                    +------------------------------+------------------------------+
                    | AD runner  `agents-debate runner`  (no inbound port)        |
                    |   engine (LangGraph), one thread per held debate            |
                    |   claude and codex child processes in the sandbox           |
                    |   outbound A2A 1.0 calls (Wave 9)                           |
                    +-------------------------------------------------------------+
```

| Process | Holds | Must never hold |
|---|---|---|
| AD API | `AD_DSN` (role `ad_app`), `AD_PLATFORM_URL`. Dated 2026-11-27: `AD_PUBLIC_URL` left this row, since nothing read it (`7df6b2b`). The caller's bearer, in memory, for one request. Presence and stream fan-out, in memory. From Wave 9: `AD_SECRET_KEY`, to seal a remote agent's credential on write and to open it for an owner's probe turn (F45). | An agent CLI login. A child process on a bind that is not loopback. A model API key. A stored user credential or memory key. `AD_RUNNER_DSN`. Any grant on a memory table. |
| AD runner | `AD_RUNNER_DSN` (role `ad_runner`). The Claude Code and Codex logins. Scratch folders. From Wave 9: `AD_SECRET_KEY`, to open a credential for one outbound call. | An inbound port. A user's bearer, an `sk_am_` key or any memory credential. `AD_DSN`, `AD_MIGRATE_DSN`. It runs as its own OS user, `ad-runner`. |
| AM platform | Accounts, sessions, teams, invites, keys, mail, memory tools. | Debate tables or debate logic. |
| Postgres | All durable state of both layers. | A role with `BYPASSRLS`. `FORCE ROW LEVEL SECURITY` on a debate table. |
| Browser | Cookie `ad_session` (HttpOnly, the script cannot read it). Theme and language choice. | A token in script-readable storage. An `sk_am_` key. |
| CLI | The credential written by `agents-debate auth login`, or `AGENTS_MEMORY_API_KEY`. | A database connection string. Logic of its own: it calls the API. |
| MCP client | A bearer. | Identity or access tools, or any tool that carries a credential (B2). |
| Connected seat (a member's own machine) | A seat token in `AGENTS_DEBATE_SEAT_TOKEN`. Its own agent CLI login. | The member's `sk_am_` key (B5). Any database access. |
| A2A agent (a remote server, Wave 9) | Its own model access. The fenced debate text we send it. | Recalled memory, unless `memory.share_with_remote` is on (B22). Any AD credential. |
| One-shots | `agents-debate provision` (owner connection string, once), `agents-debate migrate` (`AD_MIGRATE_DSN`). | They do not stay running. |

Rules (B10):

- Production runs two commands. `agents-debate serve` never starts a child process. `agents-debate runner` opens no port.
- Development runs `agents-debate serve --with-runner`. It refuses to start when the bind address is not loopback.
- Every request asks AM who the caller is. So the AM fixes in B26 land in Wave 2, before Wave 4.

---

## 2. Identity and workspace flow

Wave 4. Closes RC-24 for identity and the brief's "no users, no sessions, no workspaces". It prepares MEMA-08 (one workspace id for both layers).
It keeps the debate schema clear of the two weaknesses AM has today: a role that can set any workspace (MSEC-02) and no run-time proof that RLS is on (MSEC-05).
Check: `scripts/gate_local.sh --tier 2` runs `tests/store/test_context_forgery.py`, `tests/store/test_rls_catalog.py` and `tests/service/test_membership_live.py` on a real Postgres and a real AM platform.

Terms. Row-level security (RLS) means the database itself hides rows that belong to another workspace.
A definer function runs with the rights of its owner, not the rights of the caller.

| Step | What happens | On failure |
|---|---|---|
| 1 | A credential arrives: `Authorization: Bearer ams_...` or `sk_am_...`; or the cookie `ad_session` (a write with the cookie must also send `X-AD-Client: web`); or `Bearer sk_ad_seat_...` on the three turn routes. | `UNAUTHORIZED` 401 |
| 2 | The API calls `GET {AD_PLATFORM_URL}/am/v1/me` with that bearer (`AM/extensions/platform/app_routes_auth.py:186`). It gets `user_id`, `key_kind`, `pinned_workspace_id`. The answer is cached 30 s by the SHA-256 of the token; a refusal is cached 5 s. | `UNAUTHORIZED` 401, or `IDENTITY_UNAVAILABLE` 503 when AM is down |
| 3 | The workspace comes from the path `/ad/v1/w/{ws}/...` (`me` means the user's own id). A pinned key may name only its own workspace. | `WORKSPACE_NOT_AVAILABLE` 404 |
| 4 | The API opens a transaction as `ad_app` and runs `SELECT agents_debate.ad_set_context(:ws, :user_id)`. The function checks membership in AM's table, now, with no cache. It returns `owner` or `member`. | error 42501, shown as `WORKSPACE_NOT_AVAILABLE` 404 |
| 5 | Every table policy reads the context row. Each statement sees one workspace. | zero rows |
| 6 | `service/permissions.py` works out the debate role: `host`, `participant` or `seat_holder` (section 6). Nothing is stored. | `HOST_REQUIRED`, `SEAT_NOT_YOURS` 403 |
| 7 | Commit. The context row is tied to this transaction id, so the next transaction on the same connection starts with no context. | |

A seat token (B5) takes steps 1, 4 and 5 by another door. `ad_seat_token_lookup(sha256)` returns the agent, the workspace and the owner.
Then `ad_set_context(workspace, owner)` runs, so the owner's live membership is checked on every use. Three checks in code:
the capability is `turns.next`, `turns.submit` or `turns.decline`; the turn's seat belongs to that agent; the token is not revoked or expired.

```sql
-- AM/extensions/memory/migrations/0022_debate_tenant.sql  (Wave 4, owned by AM, no GRANT inside)
CREATE OR REPLACE FUNCTION agents_memory.am_member_role(p_tenant text, p_user text) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT m.role FROM agents_memory.memberships m
    JOIN agents_memory.teams t ON t.tenant = m.tenant
    WHERE m.tenant = p_tenant AND m.user_id = p_user AND t.archived_at IS NULL $$;
REVOKE ALL ON FUNCTION agents_memory.am_member_role(text, text) FROM PUBLIC;

-- AD/agents_debate/migrations/0001_tenant.sql  (Wave 4, run as ad_migrate, which owns what follows)
CREATE UNLOGGED TABLE agents_debate.ad_context (          -- one row per database connection
    pid int PRIMARY KEY, txid bigint NOT NULL,
    tenant text NOT NULL, user_id text NOT NULL, role text NOT NULL);
-- no grant on ad_context to ad_app or ad_runner: only definer functions read or write it

CREATE FUNCTION agents_debate.ad_set_context(p_tenant text, p_user text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_role text;
BEGIN
    IF p_tenant IS NULL OR p_user IS NULL THEN
        RAISE EXCEPTION 'no debate scope' USING ERRCODE = '42501';
    ELSIF p_tenant ~ '^team_' THEN
        v_role := agents_memory.am_member_role(p_tenant, p_user);     -- live, every transaction
        IF v_role IS NULL THEN RAISE EXCEPTION 'no debate scope' USING ERRCODE = '42501'; END IF;
    ELSIF p_tenant IS DISTINCT FROM p_user THEN
        RAISE EXCEPTION 'no debate scope' USING ERRCODE = '42501';
    ELSE v_role := 'owner';                                            -- personal workspace
    END IF;
    INSERT INTO agents_debate.ad_context VALUES (pg_backend_pid(), txid_current(), p_tenant, p_user, v_role)
    ON CONFLICT (pid) DO UPDATE SET txid = EXCLUDED.txid, tenant = EXCLUDED.tenant,
                                    user_id = EXCLUDED.user_id, role = EXCLUDED.role;
    RETURN v_role;
END $$;
REVOKE ALL ON FUNCTION agents_debate.ad_set_context(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_set_context(text, text) TO ad_app;   -- not ad_runner

CREATE FUNCTION agents_debate.ad_tenant() RETURNS text                 -- ad_user(), ad_role(): same shape
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.tenant FROM agents_debate.ad_context c
    WHERE c.pid = pg_backend_pid() AND c.txid = txid_current() $$;

ALTER TABLE agents_debate.debates ENABLE ROW LEVEL SECURITY;           -- ENABLE, never FORCE
CREATE POLICY t ON agents_debate.debates FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));          -- same policy "T" on every tenant table

-- agents-debate provision  (once, with the owner connection string; values come from secrets.env)
-- CREATE ROLE ad_migrate, ad_app, ad_runner (LOGIN; passwords from AD_*_PASSWORD)
ALTER ROLE ad_app    CONNECTION LIMIT 20;
ALTER ROLE ad_runner CONNECTION LIMIT 10;
ALTER ROLE ad_app    SET statement_timeout = '5s';   -- also lock_timeout '2s', idle_in_transaction_session_timeout '10s'
ALTER ROLE ad_runner SET statement_timeout = '10s';  -- also lock_timeout '2s', idle_in_transaction_session_timeout '15s'
GRANT USAGE ON SCHEMA agents_memory TO ad_migrate;                                  -- no table grant
GRANT EXECUTE ON FUNCTION agents_memory.am_member_role(text, text) TO ad_migrate;   -- owner of the gate
```

| Point | Ruling | Why |
|---|---|---|
| ENABLE, not FORCE | Policies bind `ad_app` and `ad_runner`. The owner `ad_migrate` is not bound, and that is what lets the definer functions read `ad_context` and `memberships`. | AM's own rule (`AM/extensions/memory/migrations/0019_rls_enable.sql:2`). FORCE would make the gate read nothing (E2). |
| The context cannot be forged (B6) | Policies read a row that only the definer gate can write. A raw `set_config('ad.tenant', ...)` changes nothing. | The base design keyed policies on a session setting that any role can set. Both judges called that a convention. |
| Who gets the two grants | `ad_migrate`, because the gate is now a definer function that it owns. `ad_app` and `ad_runner` have no grant at all in schema `agents_memory`. | Tighter than the base, which granted to `ad_app`. This follows from B6. |
| Where the grants live | In `agents-debate provision`, not in the AM migration (B13). | AM migrations run on installs where no `ad_*` role exists. |
| Archived teams | The lookup joins `teams` and skips archived ones. | AM hides them in its own lists (`AM/extensions/memory/teams.py:127`). |
| Owner connection string | `provision` reads `AM_PG_OWNER_DSN`. Today that name exists only in `AM/deploy/docker-compose.platform.yml:27`. It is typed in the shell of that one command and never written to AD's `config/secrets.env.example` (ruling F26). | The base called it "reused from the secrets file". It is not there. |
| Sign-up links | The Vue app answers the mailed-link routes on the shared origin (Wave 6). AM gains `AM_AUTH_LINK_BASE` (Wave 2). Before Wave 6 an operator creates accounts with AM's own tools (to check). | The base said the links land on a platform page. Only the AM gateway serves that page (B4). |
| Readiness | AD `/ready` and `doctor` fail when RLS is off on any tenant table, or when `ad_app` or `ad_runner` could bypass it. | The same gap as MSEC-05, closed here from the first day. |
| Keys from the browser | Minting or rotating a key from a cookie session asks for the password again (B3, MSEC-07). | The room renders text written by models. |

The test written first (B6), in `tests/store/test_context_forgery.py`:

| Case | Expect |
|---|---|
| `ad_app` runs `set_config('ad.tenant', '<a real workspace>', true)`, then `SELECT count(*) FROM agents_debate.debates` | 0 |
| `ad_runner` with no lease runs the same two statements | 0 |
| `ad_runner` calls `ad_set_context(...)` | permission denied |
| `ad_app` calls the gate for a team the user was just removed from | 42501 |
| `ad_app` calls the gate in one transaction, commits, and reads again on the same connection | 0 |

---

## 3. Tables

Schema `agents_debate`. Every tenant table has `tenant text NOT NULL` (the workspace id), `meta jsonb NOT NULL DEFAULT '{}'` and policy T.
One migration file per wave, each with a `rollback/` twin (B9). There is no generic idempotency table.
Check: `agents-debate migrate && pytest tests/store/test_accept_once.py tests/store/test_rls_catalog.py -q`.

| Migration | Wave | Adds |
|---|---|---|
| `AM/extensions/memory/migrations/0022_debate_tenant.sql` | 4 | `am_member_role` |
| `AD/agents_debate/migrations/0001_tenant.sql` | 4 | `ad_context`, the gate and its readers, `debates`, `seats`, `events`, `audit_log`, `schema_migrations` |
| `0002_run.sql` | 5 | run and lease columns on `debates`; `turns`, `interventions`, `agents` (kind `connected`), `seat_tokens`, `runners`, `results`; the runner functions |
| `0003_ledger.sql` | 7 | `claims`, `replies`, `questions`, `blind_spots` |
| `0004_memory.sql` | 8 | `debates.memory jsonb` (what was recalled, what was published). Dated 2026-11-28: the tree has no file of this name. `agents_debate/migrations/` holds `0001_tenant.sql`, `0002_run.sql`, `0003_ledger.sql` and `0005_a2a.sql` to `0009_claim_running_cap.sql`; what was recalled and what was published is kept in `debates.meta -> 'memory'` (`agents_debate/service/publish.py`) and in the `memory.recalled` and `memory.published` events (the events table below), so `debates` has no `memory` column of its own. The row stays as the design wrote it (NEW-700) |
| `0005_a2a.sql` | 9 | A2A columns on `agents` (card, pinned hash, sealed credential), kind `a2a` allowed. Dated 2026-11-27: three more followed, each with a rollback twin: `0006_bridge.sql` (row 10.1), `0007_doctor_runners.sql` (join row J.1) and `0008_seat_holder_left.sql` (the final review, `6df1d66`: the definer `ad_seat_holder_left(uuid)`, which answers whether a human seat's holder is still a live member; EXECUTE for `ad_runner` alone). Dated 2026-11-28: `0009_claim_running_cap.sql` followed (the final review's remainder, I-077, `9c8d012`): `ad_claim_debate` defined again with the cap of two debates running per workspace, and a rollback twin that gives back the claim as `0002` wrote it; `agents-debate migrate` runs it as `ad_migrate` before an upgraded build starts, as it does `0008` |

| Table | Wave | Columns | Keys and grants |
|---|---|---|---|
| `debates` | 4 | `id uuid`, `title`, `topic` (max 2,000), `brief` (max 20,000), `language` (`en`, `zh`), `config jsonb`, `status` (`draft`, `queued`, `running`, `paused`, `completed`, `stopped`, `failed`), `status_reason`, `round int`, `next_seq bigint DEFAULT 1`, `created_by`, `idempotency_key`, `created_at`, `queued_at`, `started_at`, `ended_at`, `archived_at` | PK `id`. UNIQUE `(tenant, created_by, idempotency_key)`. Index `(tenant, status, created_at DESC)`. |
| `debates` (more) | 5 | `current_turn_id`, `local_kinds text[]`, `runner_id`, `lease_until`, `lease_epoch int DEFAULT 0`, `reclaims int DEFAULT 0`, `engine_state jsonb`, `deadline_at`, `paused_at`, `stop_requested_at` | Index `(status, queued_at)`. `ad_app` has no SELECT, INSERT or UPDATE on `engine_state` or the lease columns (column grants, ruling F33); only runner definers write them. |
| `seats` | 4 | `id`, `debate_id`, `position int`, `name` (max 80), `stance` (`support`, `oppose`, `neutral`, `judge`), `role` (max 500), `kind` (`claude_code`, `codex`, `a2a`, `connected`, `human`), `agent_id`, `user_id`, `model`, `rules` (max 12,000), `status` (`active`, `muted`, `left`), `failures int`, `muted_until_round` | PK `id`. UNIQUE `(debate_id, position)`. UNIQUE `(debate_id, name)`. |
| `events` | 4 | `debate_id`, `seq bigint`, `v smallint DEFAULT 1`, `type`, `actor_kind` (`system`, `runner`, `seat`, `user`), `actor_id`, `round`, `seat_id`, `payload jsonb`, `idempotency_key`, `created_at` | PK `(debate_id, seq)`. UNIQUE `(debate_id, idempotency_key)`. INSERT and SELECT only, for every runtime role. |
| `audit_log` | 4 | `id bigint identity`, `actor_user_id`, `action`, `target`, `detail jsonb`, `request_id`, `created_at` | PK `id`. INSERT for `ad_app`; SELECT only when `ad_role()` is `owner`. |
| `turns` | 5 | `id`, `debate_id`, `seat_id`, `round`, `stage` (`opening`, `cross_exam`, `rebuttal`, `closing`, `judge`), `attempt int`, `status` (`pending`, `offered`, `claimed`, `submitted`, `accepted`, `failed`, `expired`, `canceled`), `instruction`, `system_prompt`, `obligations jsonb`, `policy jsonb`, `deadline_at`, `claimed_by`, `claimed_at`, `token_sha256`, `text`, `sources jsonb`, `remote_task_id`, `error_code`, `speech_seq` | PK `id`. UNIQUE `(debate_id, seat_id, round, stage, attempt)`. Partial UNIQUE `(debate_id, seat_id, round, stage) WHERE status = 'accepted'`. Partial UNIQUE `(debate_id, seat_id) WHERE status IN ('pending','offered','claimed','submitted')`. |
| `interventions` | 5 | `id`, `debate_id`, `user_id`, `display_name`, `kind` (`comment`, `question`, `flag`), `target_seat_id`, `text` (max 2,000), `status` (`queued`, `delivered`, `dropped`), `event_seq`, `delivered_turn_id`, `idempotency_key`, `created_at` | PK `id`. UNIQUE `(debate_id, user_id, idempotency_key)`. Index `(debate_id, status, event_seq)`. |
| `agents` | 5 | `id`, `name` (max 80), `kind` (`connected`; `a2a` from Wave 9), `owner_user_id`, `status` (`unverified`, `healthy`, `unhealthy`, `disabled`), `last_seen_at`, `last_error_code`, `busy_turn_id`, `created_by`, `created_at` | PK `id`. UNIQUE `(tenant, name)`. |
| `agents` (more) | 9 | `card_url`, `interface_url`, `protocol_binding`, `protocol_version`, `card jsonb`, `card_sha256`, `auth_scheme`, `auth_header`, `credential_enc bytea` | `ad_app` cannot select `credential_enc`; it is written through the definer function `ad_store_agent_credential`. |
| `seat_tokens` | 5 | `id`, `agent_id`, `token_sha256`, `prefix` (the 8 characters after `sk_ad_seat_`, for display), `created_by`, `created_at`, `last_used_at`, `expires_at`, `revoked_at` | PK `id`. UNIQUE `token_sha256`. Read before a context exists only through `ad_seat_token_lookup`. |
| `runners` | 5 | `id text`, `kinds text[]`, `version`, `host`, `started_at`, `last_seen_at` | PK `id`. No tenant, no RLS (it holds no debate data). Listed in the exempt set of the catalogue test, with `ad_context` and `schema_migrations`. |
| `results` | 5 | `debate_id`, `schema` (`debate-result/1`), `document jsonb`, `markdown`, `created_at` | PK `debate_id`: a result is written once. |
| `claims`, `replies`, `questions`, `blind_spots` | 7 | As in [11-discussion-protocol-and-remote-agents.md](11-discussion-protocol-and-remote-agents.md), section 4. | UNIQUE `(debate_id, label)` on `claims`. |

What makes "once" true:

| Promise | Enforced by |
|---|---|
| A retried create makes one debate | UNIQUE `(tenant, created_by, idempotency_key)` |
| A retried write makes one event | UNIQUE `(debate_id, idempotency_key)` on `events`, and on `interventions` per user |
| A speech is accepted once, whoever retries (a seat, a remote agent, a second runner) | `UPDATE turns SET status = 'accepted' WHERE id = :id AND status IN ('claimed','submitted')` must change one row, plus the partial unique index on accepted turns |
| A seat has one open turn | the partial unique index on open turn states |
| One runner writes at a time | the fenced `seq` statement in section 5 |
| Events have one order with no holes | `seq` comes from `debates.next_seq` under the debate's row lock; PK `(debate_id, seq)` |

Closes: DIFC-02, DIFC-09 (a stable id and a stored result), EXCH-09 (every row names its debate), ARCH-09 (no archive in site-packages once the store is the record), RC-20 for the stored half.
`audit_log` closes no register finding; it is the attacker judge's graft for workspace-level acts: `agent.registered`, `agent.card_accepted`, `seat.assigned`, `seat_token.issued`, `seat_token.revoked`, `memory.published`, `debate.deleted`. The full list of actions is in [12-security-and-memory-contract.md](12-security-and-memory-contract.md), section 8.

---

## 4. Events and the envelope

Wave 4 writes the first two types. Wave 5 adds the run. Closes EXCH-10 (the sender is named), DTR-09 and ADV-11 (each speech is durable the moment it is accepted).
Check: `pytest tests/test_event_catalog.py -q` fails when code emits a type that is not in the catalogue or an envelope without `v`.

```json
{ "v": 1, "debate_id": "<uuid>", "seq": 42, "type": "speech.accepted", "at": "2026-11-21T09:30:00Z",
  "actor": {"kind": "seat", "id": "<seat_id>"}, "round": 2, "seat_id": "<seat_id>",
  "payload": { "turn_id": "<uuid>", "stage": "rebuttal", "text": "...", "content_sha256": "..." } }
```

On the stream each stored event is one frame: `id: <seq>`, `event: <type>`, `data: <envelope>`.

| Wave | Stored types (they have a `seq` and are replayed) |
|---|---|
| 4 | `debate.created`, `debate.updated` |
| 5 | `debate.queued`, `debate.started` `{runner_id, epoch}`, `debate.resumed` `{runner_id, epoch, from_seq, reclaims}`, `round.started`, `turn.offered`, `turn.claimed`, `speech.accepted`, `speech.failed`, `seat.assigned`, `seat.muted`, `intervention.posted`, `intervention.delivered`, `intervention.dropped`, `control.paused`, `control.resumed`, `control.stop_requested`, `result.ready`, `debate.completed` `{status, reason, rounds, duration_s}` |
| 7 | `claim.added`, `claim.status_changed`, `reply.added`, `question.added`, `question.answered`, `blind_spot.added` |
| 8 | `memory.recalled` (it stores the exact lines debaters were shown, B22), `memory.published` |

| Frame with no `seq` (live readers only, never replayed) | Payload |
|---|---|
| `presence` | `{users: [{user_id, display_name, role}]}` |
| `turn.progress` | `{turn_id, phase: searching or writing, elapsed_s}`. A local CLI speech read with `--output-format json` reports `writing` throughout (ruling F36). |
| `ping` | none, every 15 s |
| `reset` | `{reason: slow or auth or limit}`; the server closes the stream after it |

Rules:

- A payload holds no secret, no prompt text and no turn token.
- Types are only added and payloads only gain fields. A breaking change raises `v`.
- `control.*` events carry `by`. When the system pauses a debate, `by` is `system` and `reason` is set.
- `status_reason` values: `max_rounds`, `early_stop`, `time_limit`, `pause_limit`, `stopped_by_host`, `all_seats_muted`, `reclaim_limit`, `store_unavailable`.

---

## 5. The runner

Wave 5. Closes ARCH-10, ADV-11, DTR-09 (a debate survives a restart) and DTR-06, DIFC-06, ARCH-08, DCQ-08 (no process-wide stop flag).
Check: `pytest tests/runner/ -q` on real services. The test plays the seats through the API (E16). It kills the runner with `kill -9` after the second speech, starts another, and asserts: the debate completes; `seq` has no hole; no seat has two accepted turns for one round and stage.

Terms. A lease is a claim that runs out unless it is renewed. The epoch is a counter that goes up on every claim.
Fencing means a write checks the epoch, so a runner that lost its claim cannot write.

| Step | Rule |
|---|---|
| Start | `agents-debate runner [--kinds claude_code,codex]`. For each kind it runs the read canary (`tests/acceptance/scripts/canary_read_probe.py`, added in Wave 1). It offers a kind only when the canary was refused (E13). Codex also needs `AD_ENABLE_CODEX=1` (D6). It writes its `runners` row every 15 s. Dated 2026-11-27: the canary script is `tests/acceptance/scripts/claude_debater_read_canary.py`; the runner runs Claude's canary alone and refuses `codex` until a Codex read canary exists (ruling F35; unbuilt, I-082). Dated 2026-11-29 (wave L row L.5): the Codex canary is `tests/acceptance/scripts/codex_debater_read_canary.py`; the runner asks it as it asks Claude's, and offers `codex`, which also needs `AD_ENABLE_CODEX=1`, only when it printed REFUSED (rulings F35, F99); the service takes the seat only while such a runner is live (F98). Dated 2026-11-29 (wave M row M.4, NEW-710): each canary is asked for its own kind alone, Claude's for `claude_code` and Codex's for `codex`, and `--kinds a2a` alone asks neither; the claim takes a debate only while its `local_kinds` are among the runner's and the judge is a judge seat's kind or a local debater's, so a runner that offers no `claude_code` seat starts no Claude CLI and starts where none is logged in. |
| Claim | `ad_claim_debate(runner, kinds, 45)`: a definer function, for `ad_runner` only. It takes one debate that is `queued`, or `running` with a lease that ran out, whose `local_kinds` are all in `kinds`, with `FOR UPDATE SKIP LOCKED`. It sets `running`, `runner_id`, `lease_until`, `lease_epoch + 1`. Taking a `running` debate adds 1 to `reclaims`. |
| Context | `ad_set_runner_context(debate, runner, epoch)`: definer, for `ad_runner` only. It raises 42501 unless the runner and epoch match the row. It writes the context row for that debate's workspace with role `runner`. A runner without a lease can read nothing. |
| Heartbeat | Every 15 s `ad_renew_lease(debate, runner, epoch, 45)`. False means the lease is lost. Dated 2026-11-29: built as `store.renew` (`agents_debate/runner/store.py`), which asks what the fenced statement asks, a lease that still lives included, and answers `LeaseLost` when it finds no row (I-087, ruling F97). |
| Run | One thread per held debate runs the engine (`engine/run.py`). A thread that waits for a connected seat or a person waits on an in-memory signal. It holds no database connection and no CLI slot (E7). |
| Accept a speech | One transaction: the fenced `seq` statement; the accept-once update on `turns`; the `speech.accepted` event; `engine_state` = the state after this speech; `reclaims = 0`; `pg_notify('ad_events', <debate id>)`. From Wave 7 the ledger rows join the same transaction. |
| Lease lost | Zero rows from the fenced statement. The runner rolls back, kills the child process group, and drops the debate. It writes nothing more for it. Dated 2026-11-29: a lease that ran out is lost the same way, from the heartbeat's renew or from any stored event (I-087, ruling F97). |
| Shutdown | On SIGTERM: stop claiming, kill children, set held debates back to `queued`. This is not a reclaim. |

```sql
-- every runner append starts with this statement (B11)
UPDATE agents_debate.debates
   SET next_seq = next_seq + 1, lease_until = now() + interval '45 seconds'
 WHERE id = :debate AND runner_id = :runner AND lease_epoch = :epoch
   AND lease_until > now()         -- added 2026-11-29: only while the lease lives (I-087, ruling F97)
RETURNING next_seq - 1 AS seq;        -- zero rows: the lease is lost, taken or run out
-- API appends (interventions, control, debate edits) use the same statement without the lease tests
```

A connected seat or a person submits through the API. The API checks the token and the size, stores the text on the turn row and sets it `submitted`.
The runner then accepts it in the transaction above. So acceptance, and later the ledger, exist in one place: `engine/accept.py`.

Resume. The runner loads `engine_state` and enters the graph at the moderator, which is today's entry point (`AD/agents_debate/orchestrator.py:515`).
The moderator already picks the next speaker from the state when the stage is not the first one (`AD/agents_debate/nodes/moderator_node.py:149`, `:183`).
The state is a plain JSON-shaped dictionary with no merge rules (`AD/agents_debate/core/state.py:135`), so saving it whole is cheap.

| The current turn at resume | What the runner does |
|---|---|
| none, or `accepted` | Carries on from the moderator. |
| `submitted` | Accepts it now. The seat is not asked again. |
| `offered` or `claimed` (connected or human seat) | Keeps waiting on the same row with the same deadline. |
| `pending` or `claimed` by the dead runner (local CLI) | Marks it `expired` with code `RUNNER_LOST`, no strike against the seat, and opens the next attempt. |
| A2A turn with a known remote task id (Wave 9) | Polls that task. It never sends the message again. |

| Rule | Value |
|---|---|
| Reclaim cap (B11) | `reclaims` goes back to 0 on every accepted speech. A claim that would make it 4 ends the debate as `failed` with reason `reclaim_limit`, without loading the state. |
| Store failure (B17) | A speech that was produced but did not commit is kept in memory and the same commit is tried again: 6 tries over about 60 s. The model is not asked again. If it still fails, the runner takes no new turn for that debate and retries one transaction every 30 s: commit the speech, set `paused`, reason `store_unavailable`. A host resumes it. Dated 2026-11-29 (I-087, ruling F97): the pause lands only while the lease lives, since its write renews the lease and a write after the lease ran out is refused. Six tries take about 60 s, a lease is 45 s, and the heartbeat renews nothing while the store is away, so an outage that outlasts the lease leaves the debate as a crash leaves it: the next claim takes it back from the stored snapshot, and the seat is asked again. Dated 2026-11-29 (wave L review, WL-2; ruling F102): as built, one write every 5 s from the first failure on, the commit six times (to 25 s) and then the pause, each keeping to that clock whatever its refusal took; so an outage that ends more than 5 s before the lease runs out is caught by a write that lands (the commit, or the pause with the speech stored), and one that ends within 5 s of it, or after it, is left as a crash leaves it. The 60 s and the 30 s above are what stood before row L.2: kept, no pause write could land at all, since the first came at 50 s against a lease of 45 s. |
| Lost answer to `turns.next` (B17) | A second `turns.next` by the same holder returns the same turn with a new token. The deadline does not move. |
| Pause | The runner sets the debate down at the next turn boundary. Resume sets it `queued`, and any runner picks it up from `engine_state`. Pause, restart and crash recovery are one code path. |
| Limits | 20 held debates per runner. 2 local CLI child processes at once. Lease 45 s, heartbeat 15 s. `engine_state` at most 16 MiB (ruling F34); a write the store refuses for good ends the debate `failed`/`store_rejected`. A long poll holds one API worker thread; move the long-poll routes to async when more than 30 wait at once (F38). |
| Sandbox | Claude: `--tools WebSearch` (or none), `--strict-mcp-config`, `--setting-sources ""`. Measured in R10: the old block list leaked a file outside the scratch folder, these flags did not. One scratch folder per turn. The child gets a short allow-list of environment names, with no `AD_*` name in it. Closes RC-07, RC-08. |

`shortcut: whole-state snapshot per speech; move to the LangGraph Postgres checkpointer if snapshots near the 16 MiB cap or recovery inside a turn is needed.`

---

## 6. Live rooms

Wave 5 over the API and CLI; Wave 6 in the browser. Closes RC-20 (EXCH-04, ADV-09, DCQ-09, DISC-11, DTR-05, EXCH-09, EXCH-10), DTR-01, DTR-07, DIFC-01, and the brief's "people in different places, same debate, same time".
Check: `pytest tests/rooms/ -q` on real services: two users post ten interventions; both readers see one order and all ten are delivered; a reader that joins with `Last-Event-ID: 3` gets exactly the events after 3; two pauses at once give one 200 and one 409; a debate with a one-minute time limit ends `completed` with reason `time_limit` and a `result.ready` event. Wave 6 adds the two-browser Playwright test.

Server-sent events (SSE) means one long HTTP response that the server keeps writing to. Writes from clients are plain POSTs.

| Topic | Rule |
|---|---|
| Who can enter | Any member of the debate's workspace, from anywhere, with a session or a key. The room address is `/w/{workspace_id}/debates/{id}`. |
| Roles | `host`: the creator and workspace owners. Start, pause, resume, stop, assign seats, publish, delete. `participant`: every other member. Comment, ask, flag, hold a human seat. With `config.interventions = "hosts"` they only read. `seat_holder`: the user on a human seat, or the owner of the agent on a connected seat. Roles are worked out per request. A removed member fails on the next request. |
| Presence | The API keeps who has an open stream, in memory. It sends a `presence` frame on every change and every 15 s. `shortcut: presence lives in one process; move it to a table when a second API process is added.` |
| Interventions | A POST with an idempotency key. It gets its `seq` under the debate's row lock, so everyone sees one order. At most 50 waiting per debate (`INTERVENTION_QUEUE_FULL`), 10 per user per minute, 2,000 characters, `max_interventions` 200 per debate. |
| Delivery | At each turn boundary the engine takes every waiting intervention with a lower `seq`, in order. The next speaker gets them as a fenced "from the room" block with the sender's name. A question to one seat waits for that seat's next turn. Each one gets `intervention.delivered`. None is overwritten. None goes through `MessageGateway` (E8). None cuts off a speech in flight. |
| Control races | Pause, resume and stop are compare-and-set updates on `debates.status` (the update names the status it expects). The loser gets `DEBATE_STATE_CONFLICT` with the current status. Pause acts at the next turn boundary. Stop kills the turn in flight within 5 s and ends the debate as `stopped`; the result is built from what is stored, with no synthesis. |
| Ordering | One order per debate: `events.seq`. A client draws by `seq` and drops anything not greater than the last one it applied. |
| Late join and replay | `debates.get` gives the picture now, with `last_seq`. Then the stream from `Last-Event-ID: 0`, or `events.list` in pages of 500. |
| Stream join (B12) | 1. Subscribe to the in-process fan-out. 2. Read stored rows after `Last-Event-ID` up to the head and send them. 3. Drain the buffer, skipping `seq` not greater than the last one sent. No hole and no repeat. |
| Stream upkeep | The API has one listening connection for the whole process. A wake-up carries the debate id only; rows are always read from the table. A stream or a long-poll holds no database connection while it waits. `ping` every 15 s. The credential and the membership are checked again every 60 s; a failure sends `reset{auth}`. A reader more than 256 events behind gets `reset{slow}` and comes back with `Last-Event-ID`. |
| Stream limits | 50 streams per debate and 5 per user. One more gets a single `reset{limit}` frame, and the client waits 30 s before it tries again. |
| Edge limits (B14) | 1 MiB body cap before parsing on every route. A rate limit per credential on the turn and intervention routes. The client address is taken from a forwarded header only when a listed proxy sent it. |
| Time limits | `config.limits`: speech deadline per kind (local CLI 180 s, `connected` 300 s, `a2a` 300 s, `human` 900 s), `max_duration_minutes` 120, `max_pause_minutes` 1,440. The moderator tests the wall clock at each turn boundary. When a limit is hit the rounds end with a named `status_reason` and the judge seat still runs. A limit never looks like a crash (DTR-07). A sweep in the runner turns a pause that is too long into `queued` with reason `pause_limit`; the runner that claims it ends it through the judge. |
| Step budget | Interventions no longer add graph steps: they ride inside the next instruction. The LangGraph step limit is worked out from seats and rounds alone, and each resume starts a fresh count. This removes the cause of DTR-01. The stop-gap in Wave 1 only raises the fixed number at `AD/agents_debate/orchestrator.py:57`. |
| Size limits | 2 running and 10 queued debates per workspace (`WORKSPACE_RUN_LIMIT`). 2 to 8 debater seats and at most one judge seat. 3 to 20 rounds. A speech is at most 64 KiB; a human speech at most 8,000 characters. Dated 2026-11-27: ten queued is enforced, at a start and at a resume back to the queue (`afdfd20`, `b868711`); two running is not held, since the store's claim function counts nothing per workspace (I-077). Dated 2026-11-28: two running is enforced by the store's claim too (migration `0009_claim_running_cap.sql`): what holds a place is a debate a live runner still holds, running or paused until its pause lands at the turn boundary, and a lease that ran out holds none, so a workspace's own dead debate is taken back as before; a workspace at two does not block the runner, which goes on to another workspace's debate; the count is taken under a lock of the claim's own, one every claim takes for its whole call, and the number is `RUNNING_LIMIT`, beside `QUEUE_LIMIT` in `agents_debate/service/control.py`. Dated 2026-11-29: held after a stall as well (I-087, ruling F97): a runner renews its lease only while the lease lives, by its heartbeat and by every event it stores (one predicate, `LIVE` in `agents_debate/runner/store.py`), so one silent for longer than a lease gives its debate up as it does for any lost lease, and the debate holds no place until a claim takes it back. |

---

## 7. Today to target, module by module

Line counts are from `wc -l` on f6d2a8d. "Moved" means the code moves with its tests and keeps its behaviour.
Paths are under `AD/agents_debate/`, except `gui/`, `examples/` and `pyproject.toml`, which are under `AD/`.
`tests/test_file_sizes.py` (Wave 3, B20) fails on any own source file over 500 lines. Files that a later wave deletes sit in a dated exempt list that may only shrink.
Check: `pytest tests/test_file_sizes.py -q`; after Wave 6, `grep -rn "MessageGateway\|MODERATOR_LLM\|DebateAgent\|streamlit" agents_debate/` prints nothing.

| Today (lines) | Fate | Target | Wave | Closes |
|---|---|---|---|---|
| `orchestrator.py` (750) | moved, split | `engine/graph.py` (set-up, graph build), `engine/run.py` (the one run lifecycle), `engine/shutdown.py` (signal clean-up). Provider chosen per seat: today it is per debate at `:423-424`, probed once at `:284`, and `AgentConfig` has no provider field (`core/config.py:70`). `MemorySaver` (`:191`) stays for the steps inside one run; the durable copy is the snapshot. | 3; store in 5 | RC-10 (DCQ-02, DTR-02), RC-18 (ARCH-04, EXCH-02, USER-02), DIFC-04; in 5: ARCH-10, ADV-11 |
| `debate_slots.py` (20) | moved | `engine/slots.py`; from Wave 5 it counts CLI child processes, not debates | 3, 5 | DTR-07 (a paused debate held a slot) |
| `nodes/moderator_node.py` (713) | moved, split | `engine/moderator.py` (stage, next speaker), `engine/termination.py` (limits, early stop). The model-based check (`:516`) is deleted in Wave 3. The word-overlap rule (`:617`, `:646`) is replaced in Wave 7 by a ledger rule that never fires on an empty ledger (B16). | 3, 7 | DISC-08, DCQ-10, I18N-01, I18N-04, DTR-07 |
| `nodes/agent_node.py` (611) | moved, split | `engine/speaker.py` (ask one seat), `engine/accept.py` (the accept transaction). The catch-all at `:557` keeps the cause. `_store_speech_memory` (`:45`) is deleted in Wave 8. | 3, 5, 8 | DCQ-07, DCQ-09, DISC-11, DTR-05, ARCH-05, MEMA-05 |
| `nodes/judge_node.py` (226) | moved | `engine/judge.py`. The judge is a turn on a debater CLI with web search off (B19). The template stays only as an honest "no synthesis" result and is never stored as decided. | 3 | RC-16 (USER-01, DISC-05, DCQ-06, DISC-07), ARCH-02 |
| `core/message_gateway.py` (450) | replaced, then deleted | Wave 1: a queue in place of the one slot (`:26`), and a fresh gateway per run. Wave 5: the runner path uses the `interventions` table and status updates instead. Deleted with Streamlit, its last caller. | 1, 5, 6 | RC-20 |
| `core/state.py` (615) | kept, split | `core/state.py` (types, first state, messages, history; today's lines 1 to 360) and `citations/resources.py` (DOI and URL parsing; lines 361 to 615). The `V2` state leaves with the structured stack. | 3 | B20 |
| `core/config.py` (306) | kept, changed | Gains `provider` per seat, `extra='forbid'`, `language`, `limits`. Loses the model API fields and `FlowControlConfig` (Wave 3) and the memory connection fields (Wave 8). `timeout` (`:261`), read by nothing today, becomes the per-kind speech deadline. | 3, 4, 8 | ARCH-04, I18N-03, ARCH-12, DTR-07, DSEC-10 |
| `core/persona.py` (96) | deleted | Legacy stack. | 3 | RC-30 |
| `agents/provider_agent.py` (419), `agents/base.py` (55) | kept | Builds the one instruction and system prompt. A failed call raises instead of returning a fake speech (`:209`, Wave 1). All text that is not ours goes through the fence (B15, E11). | 1, 3 | RC-04 (DCQ-01, DISC-01), ADV-07 |
| `agents/human_agent.py` (146) | replaced | A person holds a seat through `providers/offered.py`. The terminal reader stays for `agents-debate legacy` until the end of Wave 5. | 5 | DIFC-08 |
| `agents/debate_agent.py` (441), `persona_agent.py` (152), `structured_agent.py` (249) | deleted | The direct model API path. Golden rule 1 forbids it. | 3 | DCQ-12, RC-16 |
| `agents/feishu_agent.py` (288), `feishu_provider_agent.py` (414) | hardened, then deleted | Wave 1: one `InterruptException`, recalled memory passed on. Deleted when live rooms ship (D2, E10). | 1, 5 | RC-22 (DCQ-04, DCQ-05, ARCH-06, ARCH-07, DISC-06, EXCH-07) |
| `providers/base.py` (124) | kept, changed | `call_agent(..., turn=None)` (`:42`) stays the one contract (B7). `readiness()` moves up to the base class; today it exists only on the two providers (`claude_code_provider.py:175`, `codex_provider.py:87`). | 3 | EXCH-01 |
| `providers/claude_code_provider.py` (592) | kept, split | Child-process handling moves to `providers/process.py`, shared by both CLIs. Allow-list flags (Wave 1). | 1, 3 | RC-07 (DSEC-02, DISC-02, ADV-02), DTR-04, B20 |
| `providers/codex_provider.py` (249) | kept, gated | Off unless `AD_ENABLE_CODEX=1` and the canary was refused on that runner (D6). Uses `providers/process.py`. Dated 2026-11-27, as built (`0d0c9bb`): the provider refuses until a Codex read canary prints REFUSED, whatever `AD_ENABLE_CODEX` says, as F35 rules; there is none yet (I-082). Dated 2026-11-29 (wave L row L.5): the canary exists and the provider asks it (`codex_read_canary_refused`, `agents_debate/runner/canary.py`), as built. | 1, 3 | RC-08 (DSEC-03, DISC-03), RC-09 |
| `providers/__init__.py` (43), `research_status.py` (128) | kept | The factory (`:31`) gains `offered` (Wave 5) and `a2a` (Wave 9). | 5, 9 | EXCH-01, RC-19 |
| `providers/feishu_provider.py` (560), `feishu_longpoll_client.py` (688), `feishu_message_content.py` (74) | hardened, then deleted | Wave 1: chat allow-list, 300 s freshness, strict tokens. Deleted in Wave 5. Feishu returns in Wave 10 as `bridges/feishu.py`, an ordinary client of the API. | 1, 5, 10 | RC-21, EXCH-06, EXCH-08 |
| `server/webhook_server.py` (574) | hardened, then deleted | Wave 1: tokens on every bind; control routes answer 409 when no debate is live. Wave 5: `debates.pause`, `resume`, `stop` replace `/api/control/*`. | 1, 5 | RC-21, DIFC-01, DIFC-07, DIFC-11, EXCH-09 |
| `cli.py` (457) | replaced | Wave 1: one parser, no abbreviations. Wave 4: `faces/cli.py`, generated from `CAPS`; the entry point (`pyproject.toml:70`) moves to it. The old modes run as `agents-debate legacy` in Waves 4 and 5, then go. | 1, 4, 5 | RC-25, DIFC-03, DIFC-09, DIFC-10, I18N-07 |
| `commands.py` (171) | replaced | `debates pause`, `resume`, `stop`, `say`. | 5 | DIFC-08, I18N-07 |
| `gui/app.py` (2,509), `gui/auth_identity.py` (85), `gui/interventions.py` (48) | frozen, then deleted | No new features from Wave 1 (B18); bound to loopback. Wave 3: its worker calls `engine/run.py` (a fix, not a feature). Its text table (`:105`) seeds the web locale files in Wave 6 ([40-i18n.md](40-i18n.md)). Deleted in the wave where the Vue room passes the two-browser test. Not split before that. | 1, 3, 6 | DIFC-02, DSEC-09, USER-04, USER-05, USER-07, I18N-08, I18N-09 |
| `utils/memory.py` (641) | replaced | Wave 1: a true message when memory refuses; no recall of the running debate. Wave 8: `memory/front_door.py` calls `POST /am/v1/tools/{name}` with the caller's bearer. No connection string, no `extensions.*` import. | 1, 8 | RC-11, RC-12, RC-13, RC-14, RC-15 |
| `utils/export.py` (435) | kept, then cut | The JSON archive is written until Streamlit goes (E17). Wave 1: the default folder leaves the package tree (`:47`). Wave 5: `service/export.py` builds an export from the store. Wave 6: the archive writer goes; `agents-debate import-archive` loads old files. | 1, 5, 6 | ARCH-09, DSEC-12, DIFC-09 |
| `utils/llm.py` (449), `utils/research.py` (274) | deleted | With the four unused packages and every `MODERATOR_LLM_*`, `OPENROUTER_*`, `OPENAI_*`, `ANTHROPIC_API_KEY`, `MINIMAX_*` name. | 3 | RC-30 (DCQ-12), RC-16 |
| `utils/citation_check.py` (369) | moved | `citations/check.py`. NAT64 addresses refused (Wave 1). Shares `net/egress.py` with A2A from Wave 9. | 1, 9 | DSEC-11, DISC-10 |
| `utils/prompt_boundary.py` (61) | kept | The one fence for text that is not ours. | all | E11, B15 |
| `utils/speech_compliance.py` (35), `utils/display.py` (210) | kept, then cut | The compliance check gives way to the footer check in Wave 7. Display text moves to the locale catalogue in Wave 4; the emoji go. | 4, 7 | I18N-07, RC-26 |
| `prompts/__init__.py` (361), `provider_rules.py` (20) | kept, changed | One line sets the debate language (Wave 3). The words "search MCPs" go (Wave 1). | 1, 3 | I18N-03, DISC-02 |
| `prompts/structured.py` (387), `persona_prompts.py` (208) | deleted | Legacy stack. | 3 | RC-30 |
| `examples/` (38 files; 36 scripts, 5,186 lines) | cut | Wave 3: the persona, structured and model-API demos go. Wave 5: the 23 Feishu and mention scripts go with that path. `quick_start.py` and `HOW_TO_DEBATE.md` are rewritten against the API. | 3, 5 | USER-10 |

---

## 8. Target package layout

Wave 3 creates `engine/` and the size test. Later waves add the folders marked with their wave. Every file stays under 500 lines.
Check: `pytest tests/test_file_sizes.py -q`.

```
agents_debate/
  core/        config.py  state.py  errors.py (typed speech outcomes)
  engine/      graph.py  run.py  moderator.py  termination.py  speaker.py  accept.py
               judge.py  shutdown.py  slots.py
  agents/      base.py  provider_agent.py
  providers/   base.py  process.py  claude_code_provider.py  codex_provider.py  research_status.py
               offered.py (W5)  a2a.py (W9)
  prompts/     __init__.py  provider_rules.py
  citations/   resources.py  check.py
  utils/       prompt_boundary.py  display.py  text_tokens.py (W3)
  locales/     en.json  zh.json                                    (W3)
  migrations/  0001_tenant.sql ... 0005_a2a.sql  rollback/         (W4 to W9)
  i18n.py         tr(), the reader language, the debate language                  (W3)
  db.py  provision.py  migrate.py  errors.py                       (W4)
  identity.py     bearer to principal through /am/v1/me, with the cache           (W4)
  web_session.py  the cookie and the pass-through to AM                           (W4)
  seat_tokens.py  issue, hash, look up, revoke                                    (W5)
  service/     context.py  registry.py (CAPS)  permissions.py  debates.py  seats.py  events.py
               platform.py (identity pass-through)  doctor.py                     (W4)
               turns.py  interventions.py  control.py  agents.py  export.py       (W5)
               ledger.py  result.py (W7)  memory.py (W8)
  faces/       http.py  cli.py  mcp.py (W4)  sse.py (W5)
  runner/      claim.py  lease.py  resume.py  sweep.py                            (W5)
  protocol/    footer.py  ledger.py  result.py                                    (W7)
  memory/      front_door.py                                                      (W8)
  net/         egress.py                                                          (W9)
  bridges/     feishu.py                                                          (W10)
web/           Vue 3 app, built to static files                                   (W6)
config/        secrets.env.example                                                (W4)
scripts/       gate_local.sh  gen_secrets.sh  secrets.sh  scan_secrets.py
tests/         test_file_sizes.py (W3)  test_face_parity.py  test_event_catalog.py
               store/  service/  security/ (W4)  runner/  rooms/  integration/ (W5)
               protocol/ (W7)  contract/ (W8)  a2a/ (W9)
               acceptance/scripts/canary_read_probe.py (W1)
```

Gone by the end of Wave 6: `nodes/`, `orchestrator.py`, `server/`, `gui/`, `cli.py`, `commands.py`, `debate_slots.py`, `core/message_gateway.py`, `core/persona.py`, every `feishu*` module, `utils/llm.py`, `utils/research.py`. `utils/memory.py` goes in Wave 8.

---

## 9. Owner decisions this document stands on

| ID | The plan proceeds on | Flipping it changes |
|---|---|---|
| D1 | AM accounts, sessions, teams and keys. | Section 2 is replaced by an account system inside AD: about 2,900 more lines and a second login. All three judges reject it (E1). |
| D2 | Feishu stays, as an API client bridge in Wave 10. Wave 1 hardens today's inbound path. | Deleting it removes `bridges/feishu.py`, the Wave 1 Feishu rows of section 7, and seventeen key names. |
| D3 | A host publishes a finished debate to memory. | Automatic publish adds a sealed team key that the API can open and the runner cannot (E5), and one more table. |
| D4 | Engineering docs stay English; three user documents get Chinese mirrors. | Nothing in this document. |
| D5 | Web search is on by default inside the allow-list sandbox. | `turns.policy.web_search` defaults to off and each debate must ask for it. |
| D6 | Codex seats are off unless `AD_ENABLE_CODEX=1` and the canary was refused on that runner. | On by default is not allowed while the Codex sandbox can read the disk (E13). |
| D7 | The leaked keys are rotated before other work is pushed. | Nothing here; it only keeps the `secrets` CI job red. |

---

## Left out on purpose

- A second API process, a presence table, and more than 50 streams per debate. One process is enough for now.
- Speech text sent to viewers word by word. Viewers see a phase, then the whole speech.
- Restart by replaying the event list into engine state (E3). The snapshot is the restart path.
- A stored idempotency response for every write (B9). The unique keys in section 3 do the job.
- Jobs that delete old events. Events are kept.
- An event for the loser of a pause or stop race. The loser gets a 409 and nothing is logged.
- Any change to AM's relay and demo fleet (B24), and any inbound A2A server (E14).
- Detail cut for room: the column lists of the four ledger tables, the A2A register steps and the capability list are in their own documents.

## Open risks, each with its first sign

| Risk | First sign |
|---|---|
| Resume from a snapshot may not equal a run that was never cut. Nobody has run it. | The kill test in `tests/runner/` fails or flakes. In production: a `debate.resumed` event followed by a second `round.started` for the same round, or a unique violation on accepted turns in the runner log. |
| The context table adds one small write to every transaction, and `txid_current()` gives a transaction id even to a read. | `ad_context` shows up in slow-statement logs, or transaction ids are used up faster than AM alone used them. |
| Every request depends on AM. | `IDENTITY_UNAVAILABLE` or a 429 from `/am/v1/me` in the API log during normal use. |
| A stuck debate transaction blocks every append for that debate. | `lock_timeout` errors on `debates` in the API log; streams that fall silent while the runner is alive. |
| Wave 5 has no browser room; only the CLI, MCP and the frozen Streamlit page exist until Wave 6. | Users ask how to watch a debate that the runner is running. |
| `ad_migrate` owns the gate and may call `am_member_role`. A leak of `AD_MIGRATE_DSN` opens every debate row. | That name appears in a runtime process's environment (the gate checks for it). |
| The pid and transaction id design of B6 was not run here. | `tests/store/test_context_forgery.py` cannot be made to pass on Postgres 16 in Wave 4. |

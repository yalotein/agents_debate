# 12. Security model and the memory contract

- Status: proposed, 2026-11-21.
- Scope: who may do what in the target product, how that is enforced and tested, and the exact contract between the debate layer (AD, agents_debate @ f6d2a8d) and the memory layer (AM, agents_memory @ 5677bdf).
- Sources: the review folder [`../../../review/2026-11-21-three-layer-review/README.md`](../../../review/2026-11-21-three-layer-review/README.md) and the plan [`../2026-11-21-three-layer-rescue.md`](../2026-11-21-three-layer-rescue.md).

1. Every caller is a named person or a credential that belongs to one. AM issues accounts, sessions, teams and keys. AD stores none of them.
2. The database decides which workspace a request may touch. The debate tables get row-level security and a context that the runtime roles cannot forge.
3. All text written by a debater, a remote agent, a person in a chat or an old debate is untrusted. It is fenced in prompts and sanitised in the browser.
4. AD reaches memory only through the AM front door, with the caller's own credential, at two moments: recall at start and publish after the end.
5. AM must change first in eight places. Wave 1 also carries small stop-gaps for today's direct database path and today's Feishu webhook.

Reading notes. A rule counts here only when a database, a process boundary or a test enforces it. Every check below is a test or command to add in the named wave; nothing exists today unless a file and line is cited. Waves 0 to 10, changes B1 to B26, owner decisions D1 to D7 and the "must not ship" list E1 to E18 are the resolved decisions of the plan, listed in [README.md](README.md). R1 to R10 are the coordinator's measurements. Names follow the other design files: the gate SQL and the tables are in [10-target-architecture.md](10-target-architecture.md) (sections 2 and 3), the ledger and the result document in [11-discussion-protocol-and-remote-agents.md](11-discussion-protocol-and-remote-agents.md), capabilities, routes and error codes in [20-interfaces-and-parity.md](20-interfaces-and-parity.md), key names in [50-keys-and-secrets.md](50-keys-and-secrets.md).

## 0. What this document corrects in the base design

| Base design said | Fact | Fixed by |
|---|---|---|
| "There is no memory-security review" | It exists, 11 findings. MSEC-05 and MSEC-07 are now preconditions | section 11 |
| "Context only through `ad_set_context`", "a runner has no standing access" | Intent only. Any session of a runtime role can call `set_config` | B6, section 3 |
| A connected seat uses its owner's `sk_am_` key | That key opens all memory tools, never expires and can mint keys (MSEC-07) | B5, section 2 |
| The browser pass-through covers `keys*` | A cookie on a page that shows model text could mint a permanent key | B3, section 2 |
| AM migration 0022 grants to `ad_app` | AM creates no `ad_*` role, so the migration fails on every AM-only install | B13, section 3 |
| The membership lookup reads `memberships` only | AM hides archived teams (`teams.archived_at`, `AM/extensions/memory/migrations/0013_membership_lifecycle.sql:20`) | B13, section 3 |
| Mail links land on a platform page | `/workbench` is served only by the gateway (`AM/extensions/memory/auth_links.py:77-79`) | B4, row 12 of section 11 |
| The phase 0 check runs `canary_read_probe.py` | The file is not in `AD/tests/acceptance/scripts/` | added in Wave 1, TB6 |
| "The six tools" of the memory contract (plan row 8.1 repeats it) | The contract needs seven tools | section 9.2 |
| Publish is idempotent by key alone | AM's key is unique per workspace, user and investigation (`AM/extensions/memory/repo_base.py:167`) | section 9.6 |
| Recall hands back speaker and stance | `recall_investigation` returns plain summary strings (`AM/extensions/memory/recall_select.py:350-366`) | section 9.3 |
| The child environment holds no key | The allow-lists pass `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` (`AD/agents_debate/providers/claude_code_provider.py:45-46`) and `OPENAI_API_KEY` (`AD/agents_debate/providers/codex_provider.py:26`) | section 6 |

Owner decisions that touch this document:

| ID | The plan proceeds on | Flipping it changes |
|---|---|---|
| D1 | AM accounts, sessions, teams and keys | A second account system in AD (about 2,900 lines, a second login). Sections 2 and 3 would lose the live membership lookup. E1 forbids it |
| D2 | Feishu kept as an API client bridge in Wave 10; Wave 1 hardens the current webhook | Deleting Feishu removes section 7's bridge rows, closes eleven findings and removes seventeen key names |
| D3 | A host publishes a finished debate to memory | Section 9.7 lists what automatic publish needs |
| D5 | WebSearch on by default inside the allow-list sandbox | Opt-in only changes one default and one test. TB6 stays the same |
| D6 | Codex seats off unless `AD_ENABLE_CODEX=1` and the read canary passes | On by default would offer a debater that can read the whole disk (DSEC-03). E13 forbids it |
| D7 | Rotate the Firecrawl key and both Feishu app secrets before anything else is pushed | No alternative. Until then the `secrets` job stays red and the webhook tokens count as leaked (DSEC-01, RC-01) |

## 1. Trust boundaries

A trust boundary is a line where data or a request passes from a side we do not control to a side we do.

| # | Boundary | Control | Closes | Wave | Test that proves it |
|---|---|---|---|---|---|
| TB1 | Browser to AD API | Cookie `ad_session` (section 2). Non-GET cookie requests need header `X-AD-Client: web`. No CORS. CSP (section 5). Key minting needs the password (B3) | RC-24, DSEC-09, E15 | 4, CSP in 6 | `tests/security/test_browser_session.py`: a POST without the header is refused; cookie flags are asserted; a mint without `password` is refused |
| TB2 | CLI and MCP clients to AD API | AM bearer (`ams_` or `sk_am_`), checked with `GET /am/v1/me`, cached 30 s by SHA-256 of the token, failures 5 s. A pinned key names only its own workspace. No identity or secret capability is an MCP tool (B1, B2) | RC-24, E4 | 4 | `tests/test_face_parity.py` asserts each missing face has a `face_reason`; `tests/service/test_membership_live.py`: a removed member's next request fails with no restart |
| TB3 | Connected seat to AD API | Seat token (B5) plus a per-turn `turn_token`. Three calls only | MSEC-07 exposure, RC-19 | 5 | `tests/integration/test_connected_seats.py`: `debates.get` with a seat token is 401 `UNAUTHORIZED`; after the owner leaves the team the next `turns.next` fails |
| TB4 | AD API to AM | Front door only (A9). The caller's bearer is forwarded from memory, never stored or logged. AD sends the real client address in `X-Forwarded-For` and is listed in AM's `AGENT_TRUSTED_PROXIES` (`AM/extensions/platform/rate_limit.py:82-90`) | RC-12 (DSEC-05, MEMA-02, MSEC-02, ARCH-11), ADV-12 | 4 identity, 8 memory | `tests/contract/test_memory_front_door.py`; `grep -rn -e AGENTS_MEMORY_DSN -e "import extensions" agents_debate/` prints nothing |
| TB5 | API and runner to Postgres | RLS on every tenant table, unforgeable context, role limits (section 3). No grant on any `agents_memory` table | MSEC-02 (same weakness, AD side), E2 | 4, runner in 5 | `tests/store/test_context_forgery.py`, `tests/store/test_rls_catalog.py` |
| TB6 | Runner to a local CLI debater | Claude: `--tools WebSearch --strict-mcp-config --setting-sources ""` (R10: not leaked). Scratch folder per turn. Child environment allow-list (section 6). Runner is a dedicated OS user (B10). Codex per D6 | RC-07, RC-08, E6, E13 | 1 flags and canary, 5 runner user | `python tests/acceptance/scripts/canary_read_probe.py --confirm-live` (to add) exits 0 only when the debater could not read a marker outside scratch; a unit test pins the argv |
| TB7 | Hub to a remote A2A agent | Outbound only. HTTPS on 443, address resolved once and pinned, no redirects, loopback, private, link-local, CGNAT and NAT64 refused. Agent Card hash pinned. One probe turn. Owner-only registration. Sealed credential. 256 KiB reply cap. `memory.share_with_remote` false | DSEC-11, RC-19, B23 | 9 | `pytest tests/a2a/` against a server built with the official SDK, plus `tests/security/test_egress.py` |
| TB8 | Debater text to other debaters | The fence in `AD/agents_debate/utils/prompt_boundary.py`. The "You must answer" line holds claim labels and seat letters only (B15). Strict footer, hub-assigned labels | E11, E12, ADV-05 | fence today, B15 in 7 | `pytest tests/test_prompt_fence.py`: every agent-written string sits between a matching begin and end marker, and the obligations line holds no free text |
| TB9 | Debater text to browsers, terminals and MCP clients | Section 5. The CLI strips control characters before printing. MCP tool descriptions say the text is data | DSEC-09 | 6, Streamlit stop-gap in 1 | Playwright: a speech with a remote image and a script tag causes zero requests to another origin |
| TB10 | A human chat channel to AD | One gate, `authorize_inbound` (section 7) | RC-21 | 1 stop-gap, 10 bridge | `tests/security/test_authorize_inbound.py` |

## 2. Credentials

| Credential | Issued by | Held by | Lifetime | Revoked by | Rules |
|---|---|---|---|---|---|
| `ams_` session | AM, on password or magic-link sign-in | The browser cookie, or the CLI profile | 8 hours (`AM/extensions/memory/accounts.py:34`) | Sign-out; setting a password | AD never stores it. A stream checks it again every 60 s |
| `sk_am_` key, personal or pinned to a team | AM | A person's CLI or MCP client; the Feishu bridge (its own account, key pinned to one workspace) | Today forever. After MSEC-07: optional expiry | `keys revoke`; removal from the team (`AM/extensions/memory/teams.py:374-381`); password reset (after MSEC-07) | Never given to a seat process, never to the runner (E5) |
| Seat token `sk_ad_seat_...` (B5) | AD, `seat_tokens.create`, shown once | The `agents-debate seat` process on the member's machine | Until revoked; optional `expires_at` | `seat_tokens.revoke`, `agents.remove`, or the owner leaving the workspace | Random 256 bits. Stored as SHA-256 in `seat_tokens`. Bound to one registered agent. Valid for `turns.next`, `turns.submit`, `turns.decline` only; any other call is 401 `UNAUTHORIZED` |
| `turn_token` | AD, in the answer to `turns.next` | The seat that claimed the turn | One turn | The deadline; a second `turns.next` by the same holder rotates it (B17) | Stored as SHA-256 in `turns.token_sha256` |
| A2A agent credential | The remote agent's owner; entered once by a workspace owner | AD, sealed with Fernet key `AD_SECRET_KEY` in `agents.credential_enc` | Until the agent is removed | `agents.remove` or a new registration | Never returned. `ad_app` has no grant on the column. The runner reads it under a live lease; the API reads it only through the definer `ad_agent_credential` for a probe turn started by the agent's registrant or a workspace owner (ruling F45). Fernet is symmetric, so the key that seals also opens |
| Database role passwords | `scripts/gen_secrets.sh` | The API (`ad_app`), the runner (`ad_runner`), the migrate step (`ad_migrate`) | Until rotated | `agents-debate provision` sets them again | Never in the child environment |

Browser cookie rules. `ad_session` carries the `ams_` token and is HttpOnly, Secure, SameSite=Strict, Path=/ad, with Max-Age set to the session's end. The token is never put in a JSON body that script can read. Sign-out revokes the session at AM, then clears the cookie.

Key minting (B3, E15). A page in the debate product shows text written by models. One sanitiser bug must not become a permanent key. So `keys.create` carries `password` on every call, on every face. AD has no rotate capability: `keys rotate` stays in `am` and follows the same AM rule. AD forwards it and AM checks it before it mints (plan row 2.4). A check made with the call is always younger than the five minutes B3 allows, and AD keeps no "checked a moment ago" state. A wrong password answers `UNAUTHORIZED` with `details.reason = "password_check_failed"`, the browser stays signed in, and AM must count the failure in its login throttle.

AM key rules that must exist first (MSEC-07, RC-45): keys get an optional expiry, a password reset revokes the user's active keys, and `POST /keys` and rotate accept an `ams_` session only, so a key cannot mint keys. Today `create_key` accepts any personal key (`AM/extensions/platform/app_routes_keys.py:75`) and a reset revokes tokens only (`AM/extensions/memory/accounts.py:315-318`).

Seat token check. `ad_seat_token_lookup(sha256)` returns the agent, the workspace and the owner. Then `ad_set_context(workspace, owner)` runs, so the owner's live membership is checked on every use. Three checks in code: the capability is one of the three turn calls; the turn's seat belongs to that agent; the token is not revoked or expired. Any call that takes or returns a seat token or an agent credential is off MCP with `face_reason = "secret_in_or_out"` (B2).

Wave: 4 (cookie, bearer, B3), 5 (seat and turn tokens), 9 (A2A credential). AM rules in Wave 2.
Check: `pytest tests/security/test_browser_session.py tests/integration/test_connected_seats.py -q` on gate tier 2.

## 3. Tenant isolation

Row-level security (RLS) means Postgres itself hides rows of other workspaces, whatever SQL the application sends. Every table in schema `agents_debate` that has a `tenant` column gets one policy for `ad_app` and `ad_runner`: `USING (tenant = (SELECT agents_debate.ad_tenant())) WITH CHECK (same)`. RLS is ENABLED, not FORCED, as AM does (`AM/extensions/memory/migrations/0019_rls_enable.sql:2-3`). No role has BYPASSRLS (E2).

### 3.1 The unforgeable context (B6)

The base design kept the tenant in a session setting, and any session can write a session setting. The fix: a definer function (one that runs with the rights of its owner, here `ad_migrate`) checks the caller and writes one row into table `ad_context`, and the policies read that row. The runtime roles have no grant on the table. The SQL is in [10-target-architecture.md](10-target-architecture.md), section 2.

| Gate | Who may call it | What it checks before it writes the row |
|---|---|---|
| `ad_set_context(p_tenant, p_user)` | `ad_app` | Team: `agents_memory.am_member_role` answers a role, now, with no cache. Personal: tenant equals user. Otherwise SQLSTATE 42501 |
| `ad_set_runner_context(debate, runner, epoch)` | `ad_runner` | That runner holds the lease on that debate, with that epoch |
| `ad_seat_token_lookup(sha256)`, then `ad_set_context` | `ad_app` | Section 2 |

Rules this document adds to that SQL:

- The check always runs. AM's own gate skips it when RLS is off (`AM/extensions/memory/migrations/0018_rls_prepare.sql:46`); AD's must not copy that line.
- The row is tied to the backend and the transaction id. After a commit, the next transaction on the same connection has no context.
- No policy and no code reads a session setting. One test greps the migrations for `current_setting('ad.`.
- `am_member_role` is a copy of `am_is_member` (`AM/extensions/memory/migrations/0018_rls_prepare.sql:21-25`) that returns the role and leaves out archived teams. AM's migration only creates it. The two `GRANT` lines are run by `agents-debate provision` and go to `ad_migrate`, which owns the gates (B13). `ad_app` and `ad_runner` cannot call the lookup themselves.

The two tests of B6, written first and seen to fail, in `tests/store/test_context_forgery.py` on a real Postgres:

1. As `ad_runner` with no lease: `SELECT count(*) FROM agents_debate.debates` returns 0, and `ad_set_runner_context` for a debate it does not hold raises 42501.
2. As `ad_app`, after `SELECT set_config('ad.tenant', '<a real workspace id>', true)` and no gate call: the same read returns 0.

The same file also asserts: an `INSERT INTO agents_debate.ad_context` by either runtime role fails with "permission denied"; `ad_runner` cannot call `ad_set_context`; a read after commit on the same connection returns 0.

### 3.2 Role limits (B13)

Set by `agents-debate provision`, so a stuck debate transaction cannot take the memory layer down with it. Starting values.

| Setting | `ad_app` | `ad_runner` | Why |
|---|---|---|---|
| `statement_timeout` | 5 s | 10 s | No request waits on one query for longer |
| `lock_timeout` | 2 s | 2 s | A held debate row fails fast instead of queueing |
| `idle_in_transaction_session_timeout` | 10 s | 15 s | A leaked transaction is ended by the server |
| `CONNECTION LIMIT` | 20 | 10 | AM's own roles always keep their share of connections |

Streams and long-polls hold no database connection while they wait (B12).

### 3.3 Catalogue test and readiness

`tests/store/test_rls_catalog.py`, modelled on `AM/extensions/memory/test_rls_catalog.py:29-51`, reads the Postgres catalogue and fails when:

- a table in `agents_debate` outside the exempt set (`runners`, `schema_migrations`, `ad_context`) has RLS off or no policy for both runtime roles;
- `ad_app` or `ad_runner` is a superuser, has BYPASSRLS, owns a table, or holds any grant on a table in `agents_memory` or on `ad_context`;
- `events` or `audit_log` has an UPDATE or DELETE grant for a runtime role;
- a gate or reader function is not SECURITY DEFINER with a pinned `search_path`.

Readiness fails closed (MSEC-05). AD `GET /ready` and `agents-debate doctor` run one query as `ad_app`: `row_security_active('agents_debate.debates')` must be true, and `rolbypassrls` and `rolsuper` for `current_user` must be false. If not, `/ready` answers 503 with reason `rls_unbound` and `doctor` prints `rls: unbound`. AM does the same on its side with reason `rls_inactive` (section 11, row 7).

Closes: B6, B13, MSEC-02 (the same weakness on the AD side), MSEC-05. Wave: 4; the runner gate in 5.
Check: `scripts/gate_local.sh --tier 2` runs `tests/store/test_context_forgery.py` and `tests/store/test_rls_catalog.py`; then `ALTER TABLE agents_debate.debates DISABLE ROW LEVEL SECURITY` on the test database makes `curl -s -o /dev/null -w '%{http_code}' localhost:8010/ready` print 503.

## 4. Edge limits and rate limits

Numbers for AD are starting values. A refused call answers `RATE_LIMITED` with `Retry-After`.

| Limit | Value | Where | Closes | Wave |
|---|---|---|---|---|
| Request body | 1 MiB, counted before parsing, on every AD route; `PAYLOAD_TOO_LARGE` | AD, one ASGI wrapper | B14 | 4 |
| Forwarded client address | Trusted only from peers listed in `AD_TRUSTED_PROXIES` | AD | ADV-12 (AD side) | 4 |
| Identity lookups | One `GET /am/v1/me` per credential per 30 s | AD cache | MCQ-01 exposure | 4 |
| Turn routes | Per credential: `turns.next` 30 a minute, `turns.submit` and `turns.decline` 20 a minute | AD | B14 | 5 |
| Interventions | 10 a minute per user; 50 undelivered per debate (`INTERVENTION_QUEUE_FULL`); 2,000 characters | AD | B14, RC-20 | 5 |
| Live streams | 50 per debate, 5 per user, waiting long polls counted with them; a reader 256 events behind is cut with `reset{slow}`. `events.list` (stream form included) 60 a minute per credential (ruling F37) | AD | B12 | 5 |
| Runs | 2 running and 10 queued per workspace (`WORKSPACE_RUN_LIMIT`). Dated 2026-11-27: ten queued is enforced, at a start and at a resume back to the queue (`afdfd20`, `b868711`); two running is not held (I-077). Dated 2026-11-28: enforced by the store's claim as well (migration `0009_claim_running_cap.sql`: a queued debate of a workspace waits while two of its debates are held by live runners, running or paused until the pause lands; a lease that ran out holds no place; `RUNNING_LIMIT` in `agents_debate/service/control.py`). Dated 2026-11-29: held after a stall as well (I-087, ruling F97): a runner renews its lease only while it lives, by its heartbeat and by every event it stores, so a runner silent for longer than a lease gives its debate up and no write of it takes a place back | AD | RC-23 | 5 |
| Speech and reply size | Speech 64 KiB; A2A response 256 KiB; human turn 8,000 characters | AD | TB7 | 5, 9 |
| AM: caller limits | Probes exempt above both limiters; the shared bucket off by default; signed-in traffic counted per credential hash; the statistics route needs a credential | AM | MCQ-01, MSEC-04, MSEC-09 | 2 |
| AM: settings reach the container | Four `RATE_LIMIT_*` lines in the compose file | AM | MTO-03 | 2 |
| AM gateway: client address | `X-Forwarded-For` honoured only from `AM_GATEWAY_TRUSTED_PROXIES` | AM | ADV-12, MSEC-04 | 2 |
| AM gateway: body | The same 1 MiB cap on the routes the gateway parses itself. Streamed uploads are left alone | AM | ADV-06 | 2 |

`shortcut: AD's counters live in one API process; move them to Postgres when a second API process is added.` AM's tool route keeps its own 16 MiB cap (`AM/extensions/memory/web_api.py:37`); AD's calls to it are a few KiB each.

Check (Wave 4): `head -c 1100000 /dev/zero | curl -s -o /dev/null -w '%{http_code}' --data-binary @- localhost:8010/ad/v1/auth/session` prints 413 (any AD route gives the same answer). Check (Wave 2, AM): 100 fast `GET /health` calls all return 200 (R7 measured a 429 on the 30th).

## 5. Untrusted text in the browser

| Rule | Detail |
|---|---|
| One renderer | `web/src/render/markdown.ts` is the only place that turns speech, intervention, ledger, result and recalled text into HTML. A lint rule forbids `v-html` anywhere else |
| Markdown | Raw HTML off. Output passes a sanitiser with an allow-list of tags and attributes |
| Links | Only `http`, `https` and `mailto`. `rel="noopener noreferrer nofollow"`, opened in a new tab, with the host shown |
| Images | Never loaded. `![alt](url)` and `<img>` become a plain link with the text "image:" and the alt text. An image address is a way to send data out the moment a speech is shown (DSEC-09) |
| CSP | Content-Security-Policy tells the browser what a page may load. Sent by the API with the static files: `default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'` |
| Other headers | `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`. Fonts are served from our own origin |
| Other outputs | The CLI strips control characters and terminal escape codes. Markdown exports (the CLI's `debates export` and `result show --format md`, the web app's export and "Copy Markdown") write an image as text (`![…]` gets a backslash, so the address stays a link to click) and every tag-shaped `<` (a letter, `/` or `!` after it) as `&lt;`: there is no list of image tags, so no element of an agent's is drawn as HTML and nothing is fetched from its address (ruling F85; until 2026-11-25 this row said "images as links" and ruled images only) |

Wave 1 stop-gap for Streamlit (frozen, B18): escape `![` before `st.markdown` at `AD/gui/app.py:1246` and the four sibling call sites (`:1218`, `:1225`, `:1231`, `:1234`).
Closes: DSEC-09, RC-28. Wave: 1 (stop-gap), 6 (Vue).
Check: `pnpm -C web test:e2e security.spec.ts` posts a speech with `![x](https://canary.invalid/p.png)`, `<img src=...>` and `<script>`, then asserts the page made no request to another origin and holds no `img` or `script` element from the speech.

## 6. Secrets never enter state, events, exports or logs

Which process gets which key, and the full allow-list, are in [50-keys-and-secrets.md](50-keys-and-secrets.md) (sections 3.3 and 3.4). This section holds the rules and the test.

| Rule | Detail | Closes | Wave |
|---|---|---|---|
| `SecretStr` | Every secret config field is a Pydantic `SecretStr`, a type that prints as stars. Today the whole config is copied into debate state at `AD/agents_debate/orchestrator.py:571`; secret fields are excluded there | DSEC-10, RC-28 | 1 |
| The bearer stays in memory | `Ctx.bearer` is a `SecretStr`, is never part of a request or response model, and is dropped when the request ends | TB4 | 4 |
| Event and export rule | Payloads carry no credential and no prompt text. The engine snapshot holds no config secret | DSEC-10 | 5 |
| Log filter | One logging filter replaces anything shaped like `ams_`, `sk_am_`, `sk_ad_seat_`, a bearer header or a connection string | DSEC-10 | 4 |
| Child environment allow-list | The lists exist (`AD/agents_debate/providers/claude_code_provider.py:28-63`, `AD/agents_debate/providers/codex_provider.py:23-34`). The three model key names leave them when model keys leave the product (A11). No `AD_*`, no `AGENTS_MEMORY_*`, no connection string | DSEC-10, DSEC-05 | 3 |
| History scan | `scan_secrets.py --history` is a gate step, with an allow file for dead blobs after D7 | RC-01 | 1 |

Check: `pytest tests/security/test_no_secret_leaks.py -q`. It runs one scripted debate with marker values as bearer, seat token, agent credential and role password, then searches every event payload, the engine snapshot, both exports, the audit log and the captured log output for the markers. The child allow-list has its own test, `tests/test_secrets_pattern.py -k child_env` ([50-keys-and-secrets.md](50-keys-and-secrets.md), section 3.7). Dated 2026-11-27: that file holds the filter's unit cases alone; the sweep it describes is `tests/integration/test_no_secret_leaks_live.py` (gate tier 2, `83231f9`), on real services.

## 7. Inbound human channels

Every message that reaches a debate from a chat tool passes one function, used by every transport:

```python
authorize_inbound(event: InboundEvent) -> Allowed | Dropped   # Dropped.reason is one of:
# bad_source, stale, replay, wrong_chat, not_human, not_text, not_bound, too_large (ruling F65)
InboundEvent = {source, event_id, chat_id, sender_id, sender_kind, sender_name, text, sent_at, is_command}
```

Under D2 the Feishu bridge (`AD/agents_debate/bridges/feishu.py`, Wave 10) is an ordinary API client. It signs in with its own `sk_am_` key, pinned to one workspace, and holds no engine code. It must check, in this order:

| Check | Rule | Finding |
|---|---|---|
| Source | Signature over the raw body when an encrypt key is set. Verification tokens are strict on every bind address; a bot with no token answers 503 | ADV-03, DSEC-08 |
| Freshness | The signed timestamp and the message `create_time` are both within 300 s of now | ADV-10, DSEC-07 |
| Replay | Every call the bridge makes carries `Idempotency-Key: feishu:<event_id>`. The unique keys on `interventions` and `events` are the store, so it survives a restart | ADV-10, DSEC-07 |
| Chat | `chat_id` is read from the message and must equal `FEISHU_GROUP_CHAT_ID` | ADV-04, DSEC-06 |
| Sender | A human sender only. The stored intervention names the person (`sender_name`, `sender_id`, channel `feishu`) | EXCH-10 |
| Commands | A workspace owner binds each Feishu sender to an agents_memory account (`bridges.bind`); the bridge calls `debates.pause`, `debates.resume`, `debates.stop` as that account, so the API's host check decides; an unbound sender is told so (ruling F65) | ADV-04, DSEC-06 |
| Size | 2,000 characters, the intervention limit | B14 |

Wave 1 stop-gap for the current webhook and long-poll client (plan row 1.9; no rebuild; the old path is deleted in Wave 5, E10):

| Change | Where today |
|---|---|
| Always `strict_bot_tokens=True`; delete the loopback branch | `AD/agents_debate/server/webhook_server.py:548` |
| Read `chat_id` from the message; drop events from any other chat | `AD/agents_debate/providers/feishu_provider.py:240` |
| Refuse a signature whose timestamp is older than 300 s, and a message whose `create_time` is | `AD/agents_debate/providers/feishu_provider.py:411-419` |
| Run a command only for an allowed sender (added by this document, from ADV-04) | `AD/agents_debate/server/webhook_server.py:391` calls `handle_command(content)` with no sender check |
| Put the four checks in one `authorize_inbound` and call it from the long-poll path too | `AD/agents_debate/providers/feishu_longpoll_client.py:242` |

What stays open after Wave 1: the replay list is 1,000 ids in process memory (`AD/agents_debate/server/webhook_server.py:245-246`), so a captured request replayed within 300 s of a restart passes. It ends when the old path is deleted in Wave 5.

Closes: RC-21 (ADV-03, ADV-04, ADV-10, DSEC-06, DSEC-07, DSEC-08). Wave: 1 and 10.
Check: `pytest tests/security/test_authorize_inbound.py -q`, one case per reason. It extends the signed-request cases in `AD/tests/test_webhook_auth.py`.

## 8. Audit log

Acts inside a debate are already in `events` (pause, stop, intervention, published). `audit_log` records workspace-level acts. The row is written in the same transaction as the act. The table is the one in [10-target-architecture.md](10-target-architecture.md), section 3: `id`, `actor_user_id`, `action`, `target`, `detail jsonb`, `request_id`, `created_at`. `ad_app` may INSERT; a SELECT returns rows only when `ad_role()` is `owner`. `detail` holds the actor kind (`user`, `seat`, `bridge`) and the client address, never text or a secret.

| Action | Recorded when | Wave |
|---|---|---|
| `key.minted`, `key.revoked`, `key.password_check_failed` | A key call passes through AD. The key itself is never recorded. Dated 2026-11-27: none of the three acts is written by anything (the `audit_log` writers are `agents.py`, `control.py`, `debates.py`, `publish.py` and `turns.py` alone); they stay in the design until the owner rules on the three decisions I-078 names | 4 |
| `debate.deleted` | The call succeeds | 4 |
| `debate.exported` | Out since 2026-11-24 (ruling F74): an export is a client-side composition of four reads a member may make unaudited, so a row on it alone would record one path and none of the others. Listed here until then | 4 |
| `tenant.denied` | A gate raises 42501. At most one row per user and workspace a minute | 4 |
| `seat.assigned` | A host gives a seat to a person or releases it | 5 |
| `agent.registered`, `agent.removed`, `agent.card_accepted`, `agent.credential_stored` | The call succeeds | 5 connected, 9 A2A |
| `seat_token.issued`, `seat_token.revoked`, `seat_token.refused` | Issue, revoke, or a refused token (rate-capped as above) | 5 |
| `memory.published`, `memory.share_with_remote_enabled` | A host publishes, or turns sharing on for a debate | 8, 9 |

Member, invite and role changes are not copied: AM records them itself (`AM/extensions/memory/migrations/0006_membership_events.sql:37`). The table arrives in Wave 4 with its first act (B9). It has no capability and no page in this plan; an owner reads it with SQL.
Check: `pytest tests/security/test_audit_log.py -q`: each act writes exactly one row; a member who is not an owner reads zero rows; an UPDATE as `ad_app` fails.

## 9. The memory contract

### 9.1 Front door only (A9)

`POST {AD_PLATFORM_URL}/am/v1/tools/{name}` with the JSON body as the tool's arguments (`AM/extensions/memory/web_api.py:130-148`). Nothing else: no connection string, no `import extensions.*`, no SQL on memory tables. The credential is the caller's own bearer, forwarded from the request that triggered the call and never stored. `workspace_id` is the debate's workspace on every call; it is left out for a personal workspace (to check in step 9 of the contract test). AM resolves identity, checks live membership, applies its limits and keeps its own trail.
Closes: RC-12 (DSEC-05, ARCH-11, MEMA-02, MSEC-02, MEMA-10, MEMA-08). Wave: 8. Check: the contract test in 9.9.

### 9.2 The seven tools and their arguments

Argument names checked against `AM/extensions/memory/server_tools_investigations.py` and `AM/extensions/memory/server_tools_memory.py`. This table is the constant `MEMORY_CONTRACT`, shown in `GET /ad/v1/meta` as `memory_tools`.

| Tool (line) | Called by | Arguments AD sends | AD reads |
|---|---|---|---|
| `list_investigations` (`:280-284`) | `debates.start` | `workspace_id`, `limit` (exists after row 4 of section 11) | `investigations[].id, title, finding_count, last_activity` |
| `search_memory` (memory file `:170-175`) | `debates.start` | `query`, `top_k`, `workspace_id` | `degraded`, `results[].metadata.namespace, thread_id`. Dated 2026-11-27: the platform's guard deletes `degraded` and reports a bad index as `warnings[]`; recall trusts an answer with a `results` list and neither flag, and waits 1.5 s at most (`120c9cd`) |
| `recall_investigation` (`:175-181`) | `debates.start`, at most 3 calls | `investigation_id`, `budget_chars` (1,000,000, enough for everything AM fetches of the investigation; 4,000 until wave K), `narrative` (false), `with_items` (true; since wave K. An AM whose tool takes no `with_items` fails the handshake of 9.9 with `MEMORY_CONTRACT_MISMATCH`, `missing_argument`), `workspace_id` | `decided[]`, `still_open[]` (a still-open line is its summary alone) and `items.still_open[]` (`summary`, `gap`: why each still-open line is open, `no_provenance` or `weak_evidence`; a code is found for a line by its text, never by its place). Not read: `what_matters_now`, `why`, `items.what_matters_now`, `items.decided` and `budget`. Since wave K AM packs the coded items first under the one `budget_chars` and the four lists last, so AD asks a budget that holds everything and keeps the lines itself to 4,000 characters an investigation (ruling F95; 9.8 step 3; corrected 2026-11-26) |
| `start_investigation` (`:38-43`) | `memory.publish` | `investigation_id`, `title`, `workspace_id`, `idempotency_key` | `investigation_id` |
| `record_finding` (`:73-80`) | `memory.publish` | `investigation_id`, `summary`, `detail`, `status`, `workspace_id`, `idempotency_key` | `event_id` |
| `record_ruled_out` (`:101-107`) | `memory.publish` | `investigation_id`, `direction`, `reason`, `workspace_id`, `idempotency_key` | `event_id` |
| `record_claim_provenance` (`:129-144`) | `memory.publish` | `investigation_id`, `claim`, `source_ref`, `source_title`, `stance`, `source_metadata`, `workspace_id`, `idempotency_key` | `event_id` |

Never sent: `quote`, `locator`, `source_version`, `patent_claim_no`, `confidence`, `jurisdiction`, `since`, `until`, `min_score`. `record_ruled_out` and `record_claim_provenance` have no `detail` argument, so the structure of a conceded claim travels in `reason` and that of a source in `source_metadata`.

### 9.3 Debate Record v1: one investigation per debate

`investigation_id` is the debate id. `title` is the topic. Each item of the result document (`debate-result/1`) becomes one call. `<id>` below is the debate id. Claim states are the ledger's: `open`, `contested`, `conceded`, `agreed`, `unanswered`.

| Result item | Tool | `status` or `stance` | `idempotency_key` |
|---|---|---|---|
| The debate | `start_investigation` | | `ad:<id>:start` |
| Claim that ended `agreed` | `record_finding` | `decided` | `ad:<id>:claim:<label>` |
| Claim that ended `contested` or `unanswered` | `record_finding` | `open` | `ad:<id>:claim:<label>` |
| Claim that ended `conceded` (`conceded[]`) | `record_ruled_out` | | `ad:<id>:conceded:<label>` |
| Claim still `open` at close | not written as a claim; its `unexamined_claim` blind spot is. Dated 2026-11-27, as built (`517edd1`): a claim another seat examined, and that stays open, is an open finding written with the `contested` group and its sources as provenance; only a claim nobody replied to stays with its blind spot alone | | |
| Question that ended `unanswered` (`open_questions[]`) | `record_finding` | `open` | `ad:<id>:question:<Qn>` |
| Blind spot (`blind_spots[]`, any source) | `record_finding` | `open` | `ad:<id>:blind_spot:<position in the list>` |
| Source in `evidence[].supports` for a written claim | `record_claim_provenance` | `support` | `ad:<id>:source:<label>:support:<Sn>` |
| Source in `evidence[].against` for a written claim | `record_claim_provenance` | `contradict` | `ad:<id>:source:<label>:contradict:<Sn>` |
| Verdict, only when `synthesis.decided` is true | `record_finding` | `decided` | `ad:<id>:verdict` |

`summary` is one line. It is the only thing AM's recall gives back (`AM/extensions/memory/recall_select.py:350-366`), so it carries the trust label:

| `detail.kind` | `summary` |
|---|---|
| `claim` | `[<label> <claim state>] <seat name> (<stance>): <claim text>` |
| `question` | `[<Qn> unanswered question] <asker>: <question text>` |
| `blind_spot` | `[blind spot: <source>] <text>` |
| `verdict` | `[verdict, judge seat] <recommendation>`; the verdict text goes in `detail.text` |

`claim` in `record_claim_provenance` is the bare claim text. AM links a source to a finding when one text contains the other (`AM/extensions/memory/recall_select.py:232-239`), which holds here for English and for Chinese. Dated 2026-11-27: a labelled source attaches to the finding of its label first (agents_memory `3ef13fb6`, migration 0026); the text match is the fallback.

The `detail` object of `record_finding`, then `source_metadata`, then the `reason` of a ruled-out row:

```json
{"schema": "debate/1", "kind": "claim|question|blind_spot|verdict", "debate_id": "<id>", "language": "en",
 "label": "A1", "seat": "Lin", "stance": "support", "round": 1, "claim_state": "agreed",
 "relation": [{"by": "Omar", "round": 2, "move": "concede"}]}

{"schema": "debate/1", "debate_id": "<id>", "label": "A1", "evidence_id": "S1", "cited_by": ["Lin"],
 "reachable": true, "grounded": true}

"conceded by <seat> in round <n> after <attacker>: <rebuttal text>"
"<seat> 在第 <n> 轮因 <attacker> 的反驳让步：<rebuttal text>"
```

`relation` is the claim's `replies` from the result document without their text. `memory.publish` takes `include`, default all of: `agreed`, `contested`, `unanswered`, `conceded`, `open_questions`, `blind_spots`, `evidence`, `verdict`.

The `reason` of a ruled-out row is in the debate's language (`detail.language`), from the server catalogue's `publish.reason.*`: the English line above for `en`, the Chinese one for `zh`. Without a cause the line ends after the round: `conceded by <seat> in round <n>`, `<seat> 在第 <n> 轮让步`. When the rebuttal was a person's and `human_text` is off, it is not quoted (F71): `conceded by <seat> in round <n> after <attacker>.`. Until wave K the reason was English for every debate (I-067).

Closes: RC-13 (ARCH-05, MEMA-04, MEMA-05, MEMA-06, ADV-05, ARCH-02). The stance fix replaces the fixed `uncertain` at `AD/agents_debate/utils/memory.py:386`. Wave: 8 (the ledger it reads lands in 7). Check: steps 2 to 4 of the contract test in 9.9.

### 9.4 Two worked examples

An agreed claim with a source. Seat A, Lin (support), made claim A1 in round 1. Seat B, Omar (oppose), replied `concede` in round 2. With two debaters that makes A1 `agreed`.

```
POST /am/v1/tools/record_finding
{"investigation_id": "<id>", "workspace_id": "team_<hex>", "status": "decided",
 "summary": "[A1 agreed] Lin (support): A four-day week cut sick leave in the 2022 UK pilot.",
 "detail": {"schema": "debate/1", "kind": "claim", "debate_id": "<id>", "language": "en", "label": "A1",
            "seat": "Lin", "stance": "support", "round": 1, "claim_state": "agreed",
            "relation": [{"by": "Omar", "round": 2, "move": "concede"}]},
 "idempotency_key": "ad:<id>:claim:A1"}

POST /am/v1/tools/record_claim_provenance
{"investigation_id": "<id>", "workspace_id": "team_<hex>", "stance": "support",
 "claim": "A four-day week cut sick leave in the 2022 UK pilot.",
 "source_ref": "https://example.org/uk-pilot-report", "source_title": "UK pilot results",
 "source_metadata": {"schema": "debate/1", "debate_id": "<id>", "label": "A1", "evidence_id": "S1",
                     "cited_by": ["Lin"], "reachable": true, "grounded": true},
 "idempotency_key": "ad:<id>:source:A1:support:S1"}
```

A conceded claim. Omar made claim B2 in round 1; Lin rebutted it in round 2; Omar, its owner, conceded in round 3.

```
POST /am/v1/tools/record_ruled_out
{"investigation_id": "<id>", "workspace_id": "team_<hex>",
 "direction": "[B2] Omar (oppose): Output per worker always falls with fewer hours.",
 "reason": "conceded by Omar in round 3 after Lin: the pilot firms kept output level.",
 "idempotency_key": "ad:<id>:conceded:B2"}
```

A later recall shows the first as a `decided` line and the second as `Ruled out: [B2] Omar (oppose): ...`.

### 9.5 What is never written

Whole speeches or the first N characters of one. A template or the "no synthesis" line (B19). A verdict whose footer did not parse. Anything from a debate that has not ended. Prompts and instructions. Room comments that did not become a question or a blind spot. Lines that were recalled from an earlier debate. Sources of a conceded claim. Any credential. A debate cannot recall itself, because it is not in memory until it is over (closes DTR-08, MEMA-03 for the new path).

### 9.6 Idempotency

AM stores one event per key and answers a repeat with the first event id. The key is unique per workspace, user and investigation (`AM/extensions/memory/repo_base.py:167`), and the same key with other content is `CONFLICT` (`AM/extensions/memory/idempotency.py:106-116`). Two rules follow. The result is written once when the debate ends, so a retry always sends the same content. The first host who starts a publish owns it: `memory.publish` sets `debates.memory.publisher` by compare-and-set, only that user can retry, and any other host gets `CONFLICT` with the publisher's name. When all calls are done the `memory.published` event is written and later calls return the stored `Publication`.

### 9.7 Who publishes (D3)

The plan proceeds on: a host publishes, with one button, `agents-debate memory publish ID`, or the MCP tool `debate_publish_memory`. `agents-debate run` publishes at the end unless `--no-publish`. An unpublished result page says "not in memory yet". Nothing publishes on a timer, because no process holds a credential to do it with.

Flipping D3 to automatic publish for team workspaces needs all of this: a team-pinned `sk_am_` key stored sealed with a second key, `AD_MEMORY_SEAL_KEY`, that only the API process has (the runner holds `AD_SECRET_KEY` from Wave 9, so that key cannot be reused, E5); an owner-only "connect memory" capability that is off MCP; the API, not the runner, doing the publish when it sees `debate.completed`; a test that the runner's environment and role cannot open the key; expiry and rotation of that key under MSEC-07. Personal workspaces stay manual, because AM cannot pin a key to them.

### 9.8 Recall at start (B22)

`debates.start` runs recall with the starting host's bearer, 5 s in total. Any failure starts the debate without recall and says why.

1. Title match, the default. `list_investigations`, drop rows with `finding_count = 0` and the debate's own id, keep rows whose title shares at least two tokens with the topic, newest first (AM already sorts by last activity, `AM/extensions/memory/repo_reads.py:168`), take three. Tokens come from the one word splitter in AD, `agents_debate/utils/text_tokens.py` ([40-i18n.md](40-i18n.md), section 6; I18N-01): Latin words, plus any two neighbouring characters inside a run of Chinese characters. For this match, Latin words shorter than three letters and stop words are dropped first.
2. Semantic search replaces step 1 only when `search_memory` answers with `degraded` false and at least one hit in namespace `investigation`. Recall never depends on it alone (E18). Dated 2026-11-27: `search_memory` never answers `degraded`; recall runs the search in a pool of its own, waits 1.5 s at most, and trusts an answer with a `results` list and no warning (`120c9cd`); a case on services with a search index is still to write (I-086). Dated 2026-11-29 (wave L row L.6): that case is written, `tests/service/test_recall_index_live.py`, opt-in on the owner's search stack (`AD_SEARCH_INDEX_LIVE=1`) and run by the owner, so far unrun on a platform with an index; it reaches both services through their front doors and opens no database (ruling F100).
3. For each of the three: `recall_investigation` with `narrative = false` (model prose for three recalls could outrun the 5 s; NEW-299) and `with_items = true`. Why a line is still open is the `gap` code of its item, never words on the line (I-048 a, I18N-10): AM sends the line as its summary alone and `items.still_open` beside it, and a code is found for a line by its text. Only `decided` and `still_open` lines are used. The budget: AM packs the coded items first under the one `budget_chars` and the four string lists last, so AD asks for `budget_chars = 1,000,000`, enough for everything AM fetches, and keeps the lines itself, counted as AM counts a line, while they fit 4,000 characters an investigation: the still-open lines first, each with its code, then the decided lines; a line that does not fit is dropped whole and a shorter one after it is kept. The decided lines come first in the opening instruction and on the screen, the still-open ones after them. AM's two sentences for an empty axis ("Nothing settled yet." and "No evidence gaps — every open finding has supporting provenance.") are not findings and are not shown. (Until wave K this step said `budget_chars = 4000`, no items and the lines as AM packed them; ruling F95, corrected 2026-11-26.)
4. The lines go into the opening instruction inside the fence, under the header "unverified claims from earlier debates", each with the earlier debate's title and date. The label that publish wrote gives speaker, stance and final state. A line with no such label was written by someone else in the workspace and is marked "unlabelled". Only `agreed` and `verdict` lines are worded as settled.
5. `memory.share_with_remote` is false by default: `a2a` seats get no recalled lines.
6. The `memory.recalled` event stores `status` (`ok`, `none`, or `failed` with its `reason`), `method` (`title` or `semantic`), `investigations`, the `lines` (bare: each as AM gave it, its whitespace collapsed, after its trust label and the earlier debate's title and date), `gaps` (one a line: the still-open line's code or null), `carried` (a follow-up's carried items, else an empty list; ruling F70) and `shared_with_remote`. The lines of the opening instruction are not the event's exactly: the runner ends each still-open line with the sentence of its gap code, in the debate's language, as the block's header and the trust labels are worded (`agents_debate/runner/seats.py`; design 40, I18N-10), and a screen words the code in its reader's language. (Until wave K this step said the event stores "the exact `lines` shown" and named neither `gaps` nor `carried`; corrected 2026-11-26.)

Closes: RC-14 (MEMA-03, USER-06, DTR-08), ADV-05, RC-27. Wave: 8; the token helper in 3. Check: step 8 of the contract test in 9.9, and `pytest tests/test_text_tokens.py -q` with one English and one Chinese pair.

### 9.9 Version handshake and the contract test (B21)

Handshake. `GET /am/v1/tools` returns each tool's name and input schema (`AM/extensions/memory/web_api.py:119-128`). It needs a credential, so AD calls it with the first caller's bearer, caches the answer for 10 minutes, and repeats it in `doctor`. AD checks that the seven tools exist, that every argument in `MEMORY_CONTRACT` is in the tool's schema, and that `status` allows `open` and `decided` and `stance` allows `support` and `contradict` (how the schema lists allowed values: to check). A mismatch turns recall and publish off with `MEMORY_CONTRACT_MISMATCH`, naming the tool and the argument. Debates still run.

The contract test is `AD/tests/contract/test_memory_front_door.py`. AD's gate runs it in tier 2. AM's `scripts/gate_local.sh` runs the same file when an AD checkout is present. Either gate prints `SKIPPED: AGENTS_MEMORY_TEST_QA_DSN` when it cannot run. Against a real AM platform and Postgres, with accounts A and B in one team and C outside it:

1. The handshake passes.
2. A publishes a seeded ended debate: one agreed claim with a source, one conceded claim, one contested claim with a source, one unanswered question, no judge.
3. B's `recall_investigation` shows the agreed line under `decided`, a `Ruled out:` line, and the contested claim not listed as "no provenance recorded yet".
4. A publishes again: same event ids, same row counts.
5. B tries to publish: `CONFLICT`, same row counts.
6. C gets `WORKSPACE_NOT_AVAILABLE`.
7. No finding of kind `verdict` exists.
8. A second debate with a Chinese topic that shares two character pairs with the first recalls it, with `method = "title"` while search is degraded.
9. The same round trip works in A's personal workspace.

Closes: MEMA-07, MEMA-10, RC-12. Wave: 8.
Check: `scripts/gate_local.sh --tier 2` in AD and `scripts/gate_local.sh` in AM both list `tests/contract/test_memory_front_door.py` as passed.

## 10. Wave 1 stop-gap for today's direct database path

The direct path stays until Wave 8 deletes `AD/agents_debate/utils/memory.py`. Until then it must be honest. Measured in R3 and R4. This is plan row 1.8.

| Fix | Where today | Closes |
|---|---|---|
| Say why memory is off. Name the step: import failed, connect failed, schema missing, scope refused. No exception text | `AD/agents_debate/utils/memory.py:143` prints "Failed to connect" for every cause; R3 found AM's gate refusing the scope underneath | MEMA-01, ADV-01, ARCH-01, DSEC-04, MSEC-03, USER-03, USER-08 |
| Document the rule: tenant must equal user, and both must be a real account id; a team needs `team_<hex>` and a member. Make the default pair legal (user defaults to the tenant value) | `AD/agents_debate/utils/memory.py:87-88`, `AD/agents_debate/core/config.py:122-123`, `AD/docs/agents_memory_integration.md` | MEMA-01, USER-03, MSEC-03 |
| Leave the running debate out of its own recall | The loop at `AD/agents_debate/utils/memory.py:458` has no check on its own id; R4 saw its own claims come back as "[Prior debate]" | DTR-08, MEMA-03 |
| Never store the template as decided | `AD/agents_debate/nodes/judge_node.py:212` stores the fallback text; `AD/agents_debate/utils/memory.py:342` writes it with status `verified`; R4 found it under `decided` | ARCH-02, ADV-05, B19 |
| Add SQLAlchemy to the `memory` extra | `AD/pyproject.toml:53-56` lists only `psycopg` | MEMA-10 |
| Same file, same wave: turn memory off only after three failures in a row, and say `memory: partial` in the result | `AD/agents_debate/utils/memory.py:565` | ADV-08, MEMA-09, RC-15 |

Not fixed in Wave 1 and said so in the docs: the process still holds a database login that can name any personal workspace (DSEC-05, MSEC-02). Wave 8 removes it.
Wave: 1. Check: `pytest tests/test_memory_seam_real.py -q` against a real AM database writes and recalls one finding with tenant equal to user, gets "scope refused" with the old default pair, and prints `SKIPPED: AGENTS_MEMORY_TEST_QA_DSN` when the key is not set.

## 11. What AM must change first (B26)

Rows 1 to 8 are B26 and land in Wave 2, before AD's Wave 4. Rows 9 to 13 are the other AM changes this document relies on.

| # | Change | Finding | File today | Check |
|---|---|---|---|---|
| 1 | Limits count callers; probes exempt; shared bucket off by default | MCQ-01 | `AM/extensions/platform/rate_limit.py:252` | 100 fast `GET /health` all return 200 |
| 2 | The four `RATE_LIMIT_*` settings reach the container | MTO-03 | `AM/deploy/docker-compose.platform.yml` (none of them is there today) | one assertion in `AM/tests/test_compose_env.py` |
| 3 | `/ready` and the gateway usable with no RAGFlow | MUI-02 | `AM/extensions/platform/app.py:249-273`, `AM/extensions/platform/gateway/app.py:133` | `/ready` is 200 in a memory-only setup; the gateway starts |
| 4 | `limit` on `list_investigations` | MCQ-06, MIFC-05 | `AM/extensions/memory/server_tools_investigations.py:280-284`, `AM/extensions/memory/repo_reads.py:43` | the tool schema lists `limit` |
| 5 | Recall reads the newest rows | MCQ-03 | `AM/extensions/memory/repo_reads.py:270` | the newest finding of a long investigation is in recall |
| 6 | Key rules: optional expiry, reset revokes keys, a key cannot mint keys, minting checks a password sent with the call | MSEC-07, B3 | `AM/extensions/memory/accounts.py:315-318`, `AM/extensions/platform/app_routes_keys.py:75` | a key on `POST /am/v1/keys` is refused; keys are revoked after a reset |
| 7 | RLS health fails closed, reason `rls_inactive`, unless `AM_RLS_OPTIONAL=1` | MSEC-05 | `AM/extensions/platform/app.py:254`; the check lives only in `AM/scripts/acceptance/stack.py:210` | `/ready` is 503 with RLS disabled |
| 8 | Encoded `?`, `#` and `;` refused in gateway paths | MSEC-01 | `AM/extensions/platform/gateway/policy.py:114` | the six probes join the denied cases |
| 9 | 1 MiB body cap on routes the gateway parses itself | ADV-06 (B14) | `AM/extensions/platform/gateway/app.py:421` | an oversized body gets `PAYLOAD_TOO_LARGE` |
| 10 | Gateway trusts `X-Forwarded-For` only from `AM_GATEWAY_TRUSTED_PROXIES` | ADV-12, MSEC-04 | `AM/extensions/platform/gateway/proxy.py:71` | two users behind one proxy have two counters |
| 11 | New function `am_member_role`, no grants, archived teams excluded | B13 | new migration `0022_debate_tenant.sql` | AM's own gate passes on a database with no `ad_*` role |
| 12 | Mail links can point at the debate origin: `AM_AUTH_LINK_BASE` | B4 | `AM/extensions/memory/auth_links.py:77-79` | an invited new account sets a password and signs in |
| 13 | Chinese-aware word match when linking a source to a finding | I18N-02 | `AM/extensions/memory/recall_select.py:195` | a Chinese case in the recall tests |

## 12. Threat table

| Failure | What stops it | What stays open |
|---|---|---|
| Removed member | The next transaction fails in the gate, with no cache. AM revokes that member's team keys. Seat tokens are checked against the owner's live membership. Streams check again every 60 s and close with `reset{auth}`. Dated 2026-11-27, as built (`c72b475`, `6df1d66`): a member removed from the workspace, or leaving it by any road, loses the human seats they hold in its live debates and a turn they still held fails at once (migration 0008's `ad_seat_holder_left`); a leave the platform refuses changes nothing (`5770d36`) | A revoked personal credential is accepted for up to 30 s on routes that touch no workspace. What the member already said stays in the log |
| Hostile remote agent | Owner-only registration, pinned card, probe turn, egress guard, size and time caps, strict footer, hub-assigned labels, the fence, B15, no recalled memory, one turn in flight | It reads the transcript by design. It can argue in bad faith or stall to each deadline until the breaker mutes it; the ledger shows both |
| Hostile web page read through WebSearch | Allow-list sandbox with no file, shell or MCP tool (R10), no secret in the child environment, scratch folder, the fence, images never loaded, publish needs a host | It can steer that one debater's speech. `grounded` says a URL came from search, not that it is true. The flags are proven on one CLI version |
| Recalled poison | Only result items are stored, never raw speech. Trust labels, the "unverified" header, the fence. Not sent to `a2a` seats. Recalled lines are never written back. The event keeps what was shown | A claim every debater wrongly accepted is stored as `decided`. Other tools in the workspace can write lines with no label |
| Two moderators | Compare-and-set on `debates.status`; the loser gets `DEBATE_STATE_CONFLICT` with the current status. Publish belongs to the first publisher | The losing attempt leaves no event |
| Runner killed mid-speech | Lease with an epoch (B11), snapshot in the same transaction as each accepted speech, accept-once index, reclaim cap of three then `failed` | Snapshot resume must pass the kill test before Wave 5 ships. A killed runner's child CLI can live until its own timeout |
| Duplicate delivery | `messageId = turn_id`, accept-once on `turns`, unique keys on events and interventions, keys on every memory write | A remote agent may do its work twice, at its own cost |
| Slow database | Role timeouts and connection limits (B13), waits hold no connection (B12), a store failure pauses the debate with a reason, a produced speech is retried against the database and not asked of the model again (B17) | No event retention, so tables grow. One Postgres serves both layers |
| Lost connection | `Last-Event-ID` resume, idempotency keys on writes, a second `turns.next` rotates the token, publish can be retried | Text a person was typing is lost unless the page keeps a draft |

## Left out on purpose

- JWS signatures on Agent Cards, OAuth, OIDC and mTLS for A2A (B23).
- Rotation of `AD_SECRET_KEY`. Changing it means entering each agent credential again.
- Seat tokens narrower than the three turn calls, or bound to one debate.
- Writing claims to memory during the run, and a `findings.resolve` tool in AM. Publishing once, after the end, needs neither.
- A contract version number in `GET /am/v1/tools`. The argument check does the job.
- Splitting AM's `am_app` role. That is AM's decision.
- A page or a capability for the audit log. Retention jobs for `events` and `audit_log`. Encryption of debate text at rest.
- A second API process. The limit counters and stream counts assume one.
- Cut for room: per-route limit numbers beyond the table in section 4, and the full list of sanitiser tags.

## Open risks, each with its first sign

| Risk | First sign |
|---|---|
| The API role still says who the user is. A taken-over `ad_app` can name any user of a personal workspace | `tenant.denied` rows rising, or gate calls for a user with no matching `/am/v1/me` line in the API log |
| One context row per transaction adds a write to every read | The p95 time of `debates.get` rises after migration 0001; `ad_context` shows up in slow-statement logs |
| AM is needed for every AD request | `IDENTITY_UNAVAILABLE` or an AM 429 in the API log; `doctor` shows `memory_contract: mismatch` after an AM upgrade |
| The Claude allow-list flags are proven on one CLI version (2.1.329) | The canary fails when a runner starts after a CLI update; that runner stops offering `claude_code` |
| The summary line is the only carrier of trust labels through AM recall | Step 3 of the contract test fails after an AM change; recalled lines show as "unlabelled" |
| Hosts forget to publish (D3) | The share of completed debates with `memory.published` stays low in `debates.list` |
| A half-published debate whose publisher left the team | `debates.memory.publisher` set and no `memory.published` event a day later. Dated 2026-11-28: in the tree the publisher is kept in `debates.meta -> 'memory'` (`agents_debate/service/publish.py`), `debates` having no `memory` column of its own (NEW-700) |

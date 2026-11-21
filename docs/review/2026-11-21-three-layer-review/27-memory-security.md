# 27 · Memory security

**Lens:** tenant isolation, keys and the gateway in agents_memory
**Score:** **6.6 / 10**
**Bottom line:** Team isolation in agents_memory is much stronger than on 2026-11-19: the gateway has a real deny-by-default table and no service key, membership is checked live on every surface, keys and tokens are hashed or sealed, and Postgres row-level security is on. Three things still break the promise. One encoded character (%3F or %23) walks past six gateway deny rows (executed). The debate layer is told to hold the am_app database login, which can read every team and forge a session for any account. And the debate layer's default identity is refused by the new database gate, so its memory turns off without a clear message. Not checked: the 145 DB-backed tests (no QA database in this shell), live RAGFlow behaviour for the bypassed paths, and git history.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Memory security: team isolation after the 2026-11-19 rescue

Role: security reviewer for agents_memory (commit 5677bdf, v0.3.1), with the debate-side seam in agents_debate (f6d2a8d). Score: **6.6 / 10**.

### Scope read

Own code only; the vendored `ragflow/` tree only where the gateway calls it. Read: `extensions/platform/gateway/*.py`, `extensions/platform/app.py`, `app_routes_*.py`, `a2a_web.py`, `mcp_http.py`, `rate_limit*.py`, `auth/*.py`, `extensions/auth/*.py`, and in `extensions/memory/`: `server_auth.py`, `rls.py`, `keymint.py`, `keyring.py`, `token_vault.py`, `auth_links.py`, `accounts.py`, `teams.py`, `team_invites.py`, `team_lifecycle.py`, `ragflow_tenants.py`, `web_api.py`, migrations 0015 to 0019, the RLS and route-audit docs, the 2026-11-19 security review, and `agents_debate/utils/memory.py`.

Executed: a DB-free probe that drives the real `gateway.app.create_app` with a fake session store and fake upstreams (`<review-scratch>/scratch/msec_probe.py`), a direct call of the key-route trigger matcher, and 14 security test files: **89 passed, 145 skipped** (the skipped ones need `AGENTS_MEMORY_TEST_QA_DSN`).

### What is good

- **Deny by default, no service key.** `gateway/policy.py:119-125` returns `DENY_RULE` for anything unmatched; `gateway/proxy.py:188-191` always sends the workspace's own RAGFlow token.
- **Live membership everywhere.** `auth/live_principal.py:76-98` (HTTP and remote MCP), `server_auth.py:117-120` (team keys), `gateway/sessions.py:255-268` (cookie sessions). `teams.py:331` revokes a removed member's keys in the same transaction.
- **Secrets at rest.** Keys are sha256 only (`extensions/auth/apikey.py:128`); link and session tokens are hashed and single use (`auth_links.py:60-70`); gateway credentials are sealed with a key derived from the cookie (`gateway/sessions.py:51-59`); RAGFlow tokens use AES-GCM with a rotating key ring (`token_vault.py`).
- **Row-level security** is on for every workspace table, with honest limits in `docs/architecture/team-shared-memory.md:195-202`.
- **Browser safety.** SameSite=strict HttpOnly cookie, Origin check, custom header plus path allowlist (`gateway/app.py:96-106`, `proxy.py:54-66`). No CORS is opened. A2A peers must be https or loopback http (`a2a_web.py:57-75`).

### Findings (worst first)

**MSEC-01 High (executed): one encoded character passes six deny rows.** `gateway/policy.py:114`: `if any(ch in api_path for ch in ("\\", "%", "\x00")):`. An encoded `?` or `#` is not refused. The rule match sees the long path; `app.py:373` (`url = state.ragflow + url_path`) sends RAGFlow the path cut at that character. Probe: `POST /api/v1/agents/test_db_connection` gives 403 and no upstream call, but `POST /api/v1/agents/test_db_connection%3F` gives 200 and upstream `POST /api/v1/agents/test_db_connection?` with the workspace token. The same works for agent webhooks, `/chats/ID/completions`, the `type=web` upload and `DELETE /datasets/ID%3F/x`, which lets a plain member delete the team's dataset (the platform route needs the owner and a typed name).

**MSEC-02 High (cross-repo, read): the debate layer holds the memory database login.** `agents_debate/utils/memory.py:172`: `return MemoryRepo.from_url(_psycopg3_dsn(dsn))`. The `am_app` role can call `set_config('am.tenant', ...)` itself (`rls.py:37`) and has full write access to the RLS-exempt `accounts` and `auth_tokens` tables. A bug in the debate process can read any team or forge a session for any account.

**MSEC-03 High (cross-repo, read): the debate default identity is refused.** `agents_debate/utils/memory.py:87-88`: `tenant: str = "agents_debate",` and `user: str = "debate_system",`. `0018_rls_prepare.sql:48` refuses a non-team tenant that is not the user. The client prints "Failed to connect" and turns memory off, so debates neither recall nor record.

**MSEC-04 Medium (read): one shared rate-limit bucket.** `gateway/proxy.py:71`: `# shortcut: the gateway is the edge; behind a TLS proxy every user shares that proxy's address.` In compose or behind Tailscale Serve, 50 anonymous requests a minute make every user's membership lookup answer 429.

**MSEC-05 Medium (read): RLS can be off and nothing says so.** `platform/app.py:254` is the whole database readiness check; `0018:46` skips the membership check when row security is inactive; `docs/usage/row-level-security.md:136` shows the owner-DSN override.

**MSEC-06 Medium (executed): stale trigger text.** `app_routes_keys.py:36` looks for `"shared-scope key requires membership"`; the trigger raises `'shared-scope key rejected'` (`0018:67`). The matcher returns False for the real text, so a closed 404 becomes a 500. `test_provision_key_db.py:270` invents the old text.

**MSEC-07 Medium (read): keys can outlive every cleanup.** No expiry; a personal key can mint keys (`app_routes_keys.py:75`); a password reset revokes tokens only (`accounts.py:317`).

**MSEC-08 Medium (read): membership without consent.** `app_routes_teams.py:234` adds any account at once and `:240` returns `account_status`, which reveals whether an email is registered.

**MSEC-09 Low:** `rate_limit.py:401` serves `/_internal/rate_limit_stats` with no credential. **MSEC-10 Low:** login lockout keyed on email alone (`app_routes_auth.py:113`). **MSEC-11 Low:** the key-ring file is loaded with no mode check (`keyring.py:79`).

### Lead verification

| Lead | Result | Note |
|---|---|---|
| M2 gateway allowlist | Confirmed, with one hole | Deny by default is real; MSEC-01 walks past six deny rows. |
| M1 local gate | Confirmed for the subset run | 89 passed, 145 skipped without the QA database. |
| D2 direct DSN | Confirmed, worse than stated | The login is tenant-wide (MSEC-02) and the default identity is refused (MSEC-03). |
| SECU-01, 02, 04 (2026-11-19) | Closed, except via MSEC-01 | Per-workspace tokens; `test_db_connection` is reachable again through %3F. |
| SECU-05, 06, 09 | Closed | Caller's Authorization wins; Postgres sessions with cap and sweep; strict cookie plus Origin check. |
| SECU-07 | Closed | RAGFlow ports default to 127.0.0.1 in `deploy/docker-compose.platform.ragflow.yml`. |
| SECU-08 | Closed in part | Isolation tests exist but skip without a database. |
| SECU-10 | Closed | RLS enabled, not forced; see MSEC-05. |
| Removed member, all surfaces | Confirmed safe by read | MCP, HTTP, cookie session, pinned keys, RAGFlow token lookup all re-check membership. |

### Recommendations

1. Deny `?`, `#`, `;` and control characters in `_non_canonical`, quote the upstream path, add the six probes to `DENIED_FAMILIES`.
2. Move the debate client to `POST /am/v1/tools` with a team-pinned key; drop the DSN from agents_debate.
3. Until then, set the debate default user equal to its tenant and test against migration 0019.
4. Make `/ready` fail when RLS does not bind the app role.
5. Give the gateway a trusted-proxy list; limit signed-in traffic per credential.
6. Fix the trigger matcher and its test.
7. Revoke keys on password reset; require a session to mint or rotate keys.
8. Use the invite accept flow for existing accounts; delete the stats route; check the key-ring mode.

### Rotate today, and what stays on localhost

Nothing in the current tree forces a new rotation; this review did not scan git history. Still open in the records and only checkable at the providers: the Firecrawl key and both Feishu app secrets (agents_debate I-001), and the RAGFlow service key on any host that ran `0e8de3a`. If the `am_app` password was ever given to a debate deployment that other people could reach, rotate `AM_APP_PASSWORD` and delete unknown `auth_tokens` and `api_keys` rows.

Do not expose past localhost: the platform port (18080), Postgres, every RAGFlow port (API, admin, MCP and its stores), the A2A test fleet, and any agents_debate GUI or webhook server that holds the DSN. The gateway (18081) may go behind a private, authenticated ingress only, and only after MSEC-01 and MSEC-04 are fixed.

Not checked: the DB-backed tests, live RAGFlow behaviour for the bypassed paths (RAGFlow has its own SSRF guards on two of them), and script injection inside the vendored RAGFlow frontend.

### What this role would do first

Close the `%3F` / `%23` hole in `gateway/policy.py`. It is a four-line change, it has an executed reproduction, and it restores the one control the whole 0.1.1 rescue was built on. Then rerun the gateway suites with the QA database, because 145 of the isolation tests did not run here.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| One canonical upstream URL builder for the gateway | policy.classify matches the decoded path, while app.dispatch_ragflow, dispatch_platform and ownership.py each build upstream URLs by string concatenation (state.ragflow + url_path, f'{state.ragflow}/api/v1/chats/{chat_id}'). | A single function upstream_url(base, api_path, query) in gateway/policy.py that accepts only [A-Za-z0-9._~@:+,=-] and '/' in the path, percent-quotes it, and is the only way any gateway module builds a RAGFlow or platform URL. classify and the URL builder then always agree on the path. | Step 1: add '?', '#', ';' and control characters to _non_canonical (closes MSEC-01 today). Step 2: add upstream_url and switch the three call sites in app.py. Step 3: switch the id-bearing calls in ownership.py. |
| Debate talks to memory through the front door | agents_debate imports extensions.memory.repo.MemoryRepo in-process and connects with AGENTS_MEMORY_DSN as am_app; AGENTS_MEMORY_API_KEY is reserved and unused; the default identity (agents_debate, debate_system) is refused by the RLS gate. | MemoryClient is a small HTTP client: AGENTS_MEMORY_URL plus AGENTS_MEMORY_API_KEY (a key pinned to a team such as team_<hex> created for debates). It calls POST /am/v1/tools/start_investigation, record_finding, record_claim_provenance, recall_investigation, list_investigations and search_memory. agents_debate needs no agents_memory package, no DSN and no psycopg. | Add an _http_call(name, args) helper in agents_debate/utils/memory.py, map the six repo calls to it one by one behind the same public methods, keep the DSN path for one release behind a deprecation warning, then delete _create_repo and _memory_api. |
| A cookie session cannot create permanent credentials | proxy.IDENTITY_PATH_RE lets the Workbench cookie act on /am/v1/keys (mint and rotate) and on every /am/v1/tools/* call, and the Workbench shares one origin with the vendored RAGFlow frontend. Any script that runs on that origin can set X-AM-Workbench: 1 and mint a permanent key. | The cookie session is read-and-work only. Minting or rotating a key needs a fresh password or magic-link check that returns a short-lived ams_ token used for that one call. Forwarded RAGFlow responses carry X-Content-Type-Options: nosniff and a restrictive Content-Security-Policy. | Remove 'keys' POST and rotate from the identity-injection allowlist (GET stays), make the Workbench keys screen ask for the password and call POST /am/v1/auth/session first, and add the two headers in proxy.forward for scoped RAGFlow responses. |
| Split the application database role | One role am_app serves every route. It has full DML on the RLS-exempt accounts, auth_tokens and gateway_sessions tables and can call set_config for any tenant. | am_app keeps only workspace tables under RLS. Sign-in work goes through four SECURITY DEFINER functions owned by am_migrate (find account for login, open session, verify session, consume link token), so a leaked am_app login or a workspace-path SQL bug cannot forge a session or read password hashes. | Add migration 0020 with the four functions and REVOKE INSERT, UPDATE, DELETE on accounts and auth_tokens from am_app; change extensions/memory/accounts.py to call the functions; keep operator verbs on the owner DSN. |
| Rate limits keyed on who, not on where | One per-IP sliding window (50 per minute) and one global bucket (100 per minute) in process memory; the gateway forwards a single address in compose or behind a proxy. | Unauthenticated routes (/am/v1/auth/*) are limited per real client IP taken from a trusted-proxy list at the gateway. Authenticated routes are limited per credential hash. The gateway's own membership lookups are not charged to the user. | Add AM_GATEWAY_TRUSTED_PROXIES to ClientAddress, add a credential-hash key in RateLimitMiddleware when an Authorization header is present, and mark gateway lookups with an internal header that the platform trusts only from AGENT_TRUSTED_PROXIES. |
| Isolation health that an operator can see | RLS state, the app role's bypass flag, the token key ring and trusted proxies are checked only by a manual acceptance preflight script. | /ready and a new `am doctor` verb report rls_active, app_role_bypass, token_keys, tenant_salt and trusted_proxies, and /ready fails closed on the first two. | Move check_rls_roles from scripts/acceptance/stack.py into extensions/memory/rls.py, call it from /ready, and print it from the CLI. |

## Keys this role needs (names only)

- `AGENTS_MEMORY_TEST_QA_DSN`: The DB-backed tests, including the gateway native, removed-member and RLS isolation suites (145 skipped in this review's run).
- `AGENTS_MEMORY_MIGRATE_DSN`: The owner login the QA tests use to seed and clean rows; required together with the QA DSN.
- `AGENTS_MEMORY_DSN`: The am_app runtime login for the platform and the gateway session store.
- `AM_RAGFLOW_TOKEN_KEYS`: The key ring that seals each workspace's RAGFlow token; the gateway serves no workspace without it.
- `AM_RAGFLOW_TENANT_SALT`: Per-workspace RAGFlow tenant creation.
- `RAGFLOW_PROVISIONER_EMAIL`: With its password, minting workspace tokens on a live RAGFlow so MSEC-01 can be replayed against the real upstream.
- `RAGFLOW_PROVISIONER_PASSWORD`: See RAGFLOW_PROVISIONER_EMAIL.
- `RAGFLOW_API_KEY`: The service key for the memory search index on the platform side.
- `AGENTS_MEMORY_API_KEY`: A team-pinned sk_am_ key for the debate client once it uses /am/v1/tools instead of the DSN.
- `AM_MAINT_PASSWORD`: The am_maint role for retention and other cross-workspace jobs.
- `MAIL_BACKEND`: With MAIL_FROM and either the SMTP_* values or RESEND_API_KEY, live tests of magic-link, reset and invite mail.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| MSEC-01 | CONFIRMED | Re-ran <review-scratch>/scratch/msec_probe.py against the real create_app at AM 5677bdf with fake upstreams. Plain paths give 403 with no upstream call; the encoded ones give 200 with an upstream call carrying the workspace token: POST /api/v1/agents/test_db_connection%3F, /agents/a1/webhook%3F, /agents/a1/webhook%23, /chats/c1/completions%3F, DELETE /datasets/ds-a%3F/x and POST /datasets/ds-a/documents%3Ftype=web%26x=. Direct call confirms the cause: classify('POST','/agents/test_db_connection?') returns scope 'tenant', classify('POST','/datasets/ds-a/documents?type=web&x=') returns 'dataset'. policy.py:114 rejects only backslash, '%' and NUL; app.py:373 concatenates the decoded path into the upstream URL, and httpx then reads '?' as the start of the query. The gateway runs under uvicorn (deploy/docker-compose.platform.yml:108), which percent-decodes the path (uvicorn h11_impl.py:205), so this is not a TestClient artefact. No guard elsewhere: no test mentions %3F or %23, and test_classify_denies_other_non_canonical_paths covers only './', backslash and NUL. Two limits on the stated scenario, neither of which removes the hole: (1) the vendored RAGFlow has no DELETE /datasets/<id> route (dataset_api.py has only DELETE /datasets with a body, and DELETE '/datasets?' stays denied), so the 'delete the whole dataset' headline is not reachable in this tree; the other five targets are real routes (agent_api.py:1323, :1841, backward_compat.py:91, document_api.py:522). (2) RAGFlow keeps its own host checks on test_db_connection (assert_host_is_safe) and web upload (assert_url_is_safe), and the caller needs a signed-in same-origin session. High stands: the deny-by-default table that closed the 2026-11-19 Critical can be bypassed for rows the policy itself marks as SSRF blocks. |
| MSEC-02 | **[Correction]** High → Medium | Every quoted fact holds. AD memory.py:172 builds MemoryRepo.from_url from AGENTS_MEMORY_DSN and docs/agents_memory_integration.md:47 names role am_app. AM rls.py:37 shows the raw set_config path, team-shared-memory.md:198-199 says any am_app session can call set_config, rls.py:19-21 exempts accounts and auth_tokens from RLS, provision.py:146-148 gives am_app SELECT, INSERT, UPDATE, DELETE by default privileges, and no migration revokes auth_tokens from am_app (0018 revokes UPDATE only on api_keys, team_invites, memberships). The six front-door tools named in the fix exist (server_tools_investigations.py, server_tools_memory.py) and so does POST /am/v1/tools/{mcp}. What does not hold is High as a stand-alone finding: the scenario starts from 'any bug or injected code path' in the debate process and shows none. The debate client reaches the database only through six parameterised MemoryRepo calls (memory.py lines 141, 192, 242, 274, 308, 416; no raw SQL), and debater child processes get an allowlisted environment (claude_code_provider.py:56-63) that does not carry the DSN. am_app being trusted to assert identity is the memory layer's own documented limit; the defect is that a second application was handed that login, which is least-privilege and layering debt. Treat it as the amplifier of any credential-leak or code-execution finding on the debate host, and fix it with the same change as MSEC-03 (move the debate to the HTTP front door with a team-pinned key). The ground for the downgrade is the missing precondition, not a missing demonstration of lead D2, which stands. |
| MSEC-03 | CONFIRMED | Traced by reading both repos; no database was available, so not executed. AD memory.py:87-88 and core/config.py:122-123 default to tenant 'agents_debate' and user 'debate_system'; get_memory_client (memory.py:635-639) passes them through. The start-up check at memory.py:141 calls list_investigations, which goes AM repo_base.py:127-131 _connect -> rls.connect -> rls.set_context (rls.py:24-31) -> am_set_context. AM 0018_rls_prepare.sql:46-49 raises 42501 when row security is active, the tenant does not start with 'team_' and differs from the user; rls.py:29-30 maps that to NOT_FOUND; AD catches it with a bare except and prints the line-143 warning, then sets enabled=False. 0019_rls_enable.sql:63 enables row security on the non-exempt tables, and the AM tree is v0.3.1-30. No guard on the debate side: no env override for tenant or user, no doc line saying tenant must equal user (docs/agents_memory_integration.md:85-86 documents the mismatched defaults), and the GUI path keeps tenant 'agents_debate' with a header-derived user (gui/auth_identity.py:81), so it is refused too. One evidence sentence is wrong: 'all debate-side memory tests use mocks' overlooks tests/acceptance/scripts/live_agents_memory_boundary.py, which runs against a real QA Postgres; but it uses tenant 'agents_debate_qa_<uuid>' with user 'isolated-boundary-test' (lines 105-108), so it shows the same mismatch and would itself be refused under am_app with 0019. The only escape is a DSN for the table owner or a BYPASSRLS role, which is not the documented login. High stands: wrong behaviour on the documented path, with the memory layer silently off. To settle by execution: run MemoryClient() with defaults against a QA database at migration 0019 as am_app, then again with user='agents_debate'. |

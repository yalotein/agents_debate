# 26 · Debate security

**Lens:** sandbox, secrets and inbound doors in agents_debate
**Score:** **5.4 / 10**
**Bottom line:** The outer doors are well built: the control API stays shut until a token is set, the link checker cannot be turned against internal hosts, archives are private files, and the container and service files are hardened. The inner wall is the weak part. A debater is a full coding agent that reads untrusted web pages, and today it can still read files on the host (Claude: Grep, Glob and the operator's own MCP servers are not denied; Codex: the read-only sandbox reads the whole disk). Old credentials are still in git history and nobody has confirmed they were rotated. The memory seam uses a raw database password that the memory layer's new row-level security most likely refuses, so memory is probably off without anyone noticing. Safe on one trusted laptop on localhost; not safe to expose or to feed hostile topics yet.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Security review: agents_debate (role key `debate-security`)

Score: **5.4 / 10** (works and is safe on one trusted laptop on localhost; not safe to expose or to feed hostile topics yet).

### Scope read

Branch `codex/sync-local-updates-2026-11-14`, commit `f6d2a8d`. Files read in full: `agents_debate/server/webhook_server.py`, `providers/claude_code_provider.py`, `providers/codex_provider.py`, `providers/feishu_provider.py`, `agents/provider_agent.py`, `utils/prompt_boundary.py`, `utils/citation_check.py`, `utils/export.py`, `commands.py`, `gui/auth_identity.py`, `gui/interventions.py`, `.env.example`, `.mcp.json`, `.claude/settings.local.json`, `Dockerfile`, `docker-compose.yml`, `deploy/agents-debate.service.example`. Read in part: `gui/app.py` (identity, archive, start, render paths), `utils/memory.py`, `providers/feishu_longpoll_client.py`, `core/message_gateway.py`, `docs/DEPLOYMENT.md`, and on the memory side `extensions/memory/rls.py`, `repo_base.py` and migration `0018_rls_prepare.sql`. No `.env` file was opened. No server, container, `claude` or `codex` was started. Probes ran in-process with the repo's own venv (script kept in `<review-scratch>/probes/`).

### What is good

- **Link checker cannot be aimed at internal hosts.** `utils/citation_check.py:93-127, 144-209` resolves once, refuses non-public answers, dials the checked IP itself and re-checks every redirect. Executed: 10 of 13 hostile address forms blocked.
- **Control API fails closed.** `server/webhook_server.py:248-262`: 503 until `DEBATE_CONTROL_TOKEN` is set, constant-time compare, Swagger off, 1 MiB body cap, default bind `127.0.0.1`.
- **Child process gets a short environment list.** `claude_code_provider.py:28-63`, `codex_provider.py:23-34`. Executed: the memory DSN is not passed to the debater process.
- **Untrusted text is fenced.** `utils/prompt_boundary.py:6-12` wraps topic, history, recalled memory and mentions in a random boundary that cannot appear in the payload.
- **Archives and identity.** `utils/export.py:130-174, 303-326` exports a config allowlist into 0600 files with atomic replace; `gui/app.py:2060-2076` blocks path traversal; `gui/auth_identity.py:14-52` fails closed. `Dockerfile:42-50` is non-root with a healthcheck; compose is read-only, capability-free and loopback-only.

### Findings, worst first

| ID | Sev | Where | What |
|---|---|---|---|
| DSEC-01 | Critical | `docs/issues/README.md:28`, history blobs | Old Firecrawl key and Feishu app secrets are still in git history; rotation never confirmed (open I-001). |
| DSEC-02 | High | `providers/claude_code_provider.py:75` | Claude debater uses a denylist. Grep, Glob and MCP tools are not denied; operator's user-level Claude config is inherited. |
| DSEC-03 | High | `providers/codex_provider.py:137` | Codex 'read-only' sandbox can read every file of the service user. |
| DSEC-04 | High | `utils/memory.py:87` + AM `0018_rls_prepare.sql:48` | Debate memory scope is refused by the memory layer's row-level security; memory is probably silently off. |
| DSEC-05 | High | `utils/memory.py:101` | Debate host holds a database password that can open every personal workspace. |
| DSEC-06 | Medium | `server/webhook_server.py:391` | No chat or sender check: any message to the bot can stop or steer a debate. |
| DSEC-07 | Medium | `server/webhook_server.py:324` | Signed requests never expire; replay list is 1000 ids in RAM. |
| DSEC-08 | Medium | `server/webhook_server.py:548` | Token checks are off on loopback, where tunnel traffic lands. |
| DSEC-09 | Medium | `gui/app.py:1246` | Debater markdown can load remote images, a way to send data out. |
| DSEC-10 | Medium | `orchestrator.py:571` | DSN and API key are plain strings copied into debate state. |
| DSEC-11 | Low | `utils/citation_check.py:122` | NAT64 prefix and odd ports pass the SSRF filter. |
| DSEC-12 | Low | `tests/test_gui_hardening.py:384` | The archive-contract guard test is red on the PR head. |

Motivating lines:

- DSEC-01: register row says `open; code half done in 6ebeb01; rotation confirmable only at the providers (M0.3)`. `scan_secrets.py --history` exits 1 on blob `4c425dbfd59c` (`.mcp.json:7`, added in `ebc893e`), blob `87c93a527f9e` (`docs/feishu_setup_guide.md`) and blob `027871f9c8ac` (`docs/DEPLOYMENT.md`). Values `<redacted>`.
- DSEC-02: `DEFAULT_DISALLOWED_TOOLS = [` with seven names. Real argv has no `--tools`, `--strict-mcp-config` or `--setting-sources`; `provider_agent.py:266` says `Use your available read-only search tools (WebSearch/search MCPs)`.
- DSEC-03: `"--sandbox", self.sandbox, "--skip-git-repo-check", "-C", scratch,`. Read-only stops writes, not reads.
- DSEC-04: `tenant: str = "agents_debate",` against `OR (p_tenant !~ '^team_' AND p_tenant IS DISTINCT FROM p_user)) THEN`.
- DSEC-05: `self.dsn = dsn or os.getenv("AGENTS_MEMORY_DSN")`; the gate takes tenant and user from the caller.
- DSEC-06: `handle_command(content)`; chat id parsed at `feishu_provider.py:240` as `chat_id = data.get("chat", {}).get("chat_id")`, which is empty on real events.
- DSEC-07: `if encrypt_key and event.type != "url_verification":` with no clock check; `app.state.webhook_seen_capacity = 1000`.
- DSEC-08: `strict_bot_tokens=not loopback,`.
- DSEC-09: `st.markdown(content, unsafe_allow_html=False)`.
- DSEC-10: `config=self.config.model_dump(),`.
- DSEC-11: `not allow_private_networks and any(not address.is_global for _, address in addresses)`.
- DSEC-12: `assert config_fields | metadata_fields | omitted_fields == set(model.model_fields)` fails on `system_rules`.

Also noted, not filed: `docs/assets/feishu/06-credentials.png` is a tracked screenshot showing a production app identifier and organisation name (the secret itself is masked; the scanner skips images). `.streamlit/config.toml` sets no bind address, so a bare `streamlit run gui/app.py` listens on all interfaces; the docs always add `--server.address 127.0.0.1`. `gui/app.py:1573` is an API-key input box, which golden rule 1 forbids.

### Lead verification

| Lead | Result | Evidence |
|---|---|---|
| D1 routes | confirmed | Only `/`, `/health`, `/webhook/feishu/{bot_id}`, `/api/control/*`, `/api/status`; all `/api/*` share one token guard. |
| D2 memory seam | confirmed and extended | Direct DSN; DSEC-04 (scope refused by RLS, static-read) and DSEC-05 (password scope). |
| D5 failing test | confirmed, plus one | Security test files: 2 failed, 287 passed. Second failure is DSEC-12. |
| D9 docker and checkpoints | still true | `Dockerfile:1` says 'GUI SHELL ONLY'; `orchestrator.py:191` is still `MemorySaver()`. |
| D10 prior reviews | I-001 still open | History scan executed today; rotation unverifiable from source. |
| 503-until-token rule | holds | `webhook_server.py:255-260`; covered by `tests/test_webhook_auth.py`. |
| Optional-token bypass | fixed off-loopback, open on loopback | Probe C (DSEC-08). |
| Replay protection | partial | Probe B (DSEC-07). |
| Env inherited by debaters | DSN not inherited; HOME is | Probe D. |
| SSRF in citation checks | strong, two small gaps | Probe F (DSEC-11). |
| Path traversal in archives | none found | `gui/app.py:2060-2076` resolve plus relative_to. |
| Trusted identity header | fails closed | `gui/auth_identity.py`; depends on the proxy being the only path. |
| Secrets in tracked files | clean | `scan_secrets.py` exit 0. |
| Dockerfile non-root and healthcheck | present | `Dockerfile:42-50`. |

### Recommendations

1. Rotate the Firecrawl key and the Feishu app secrets from history today; record it in I-001.
2. Move the Claude debater to a tool allowlist with no operator config, and prove it with a canary-file probe.
3. Mark Codex 'trusted topics only' until the same probe passes.
4. Use the memory front door with an API key; first check on a v0.3.1 database whether memory is on.
5. Scope Feishu events to the configured chat, add a timestamp check, make token checks strict everywhere.
6. Escape markdown images; make secret fields `SecretStr`.
7. Bind Streamlit to localhost in `.streamlit/config.toml`.
8. Fix the red contract test; remove the GUI key box.

### Rotate today

- The Firecrawl API key that was in `.mcp.json` (commit `ebc893e`).
- Every Feishu app secret, verification token or encrypt key that appeared in the old `docs/feishu_setup_guide.md` and `docs/DEPLOYMENT.md` blobs.
- The memory database password, if a Codex debate was ever run on a host that had it in a dotenv file.

### Do not expose past localhost

- The Streamlit GUI on 8501: it has no login of its own and can start debates that spend CLI quota.
- The webhook server on 8080, including `/api/*`: publish only `/webhook/feishu/*` through a TLS proxy.
- The agents_memory Postgres port and its DSN.

### What this role would do first

Rotate the two credential families that are still in history, because that risk exists whether or not anyone runs the product. Then spend one hour on a canary probe: put a marker file in the home directory, ask one real Claude debater and one real Codex debater to print it, and read the answer. That single test tells us whether DSEC-02 and DSEC-03 are theory or fact, and it becomes the acceptance test for the allowlist fix. Everything else on this list is small and can follow in one pull request.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| One debater sandbox policy, allowlist first | Claude: seven denied tool names, operator HOME and user-level MCP servers inherited (claude_code_provider.py:75). Codex: read-only sandbox that can read the whole disk (codex_provider.py:137). Each provider builds its own flags and no test runs a real CLI against a canary. | A single rule both providers must meet: a debater can call web search and nothing else, can read only its scratch directory, and loads no operator configuration. Claude: `--tools WebSearch --strict-mcp-config --setting-sources ""`. Codex: shell tool off, or run as a separate OS user or container whose home holds only the CLI login. One acceptance probe per provider asks for a canary file outside scratch and fails if it is returned. | 1) Add the three Claude flags and delete the denylist (15 lines). 2) Add tests/acceptance/scripts/canary_read_probe.py that runs with --confirm-live. 3) Run it for Codex; if it leaks, document 'trusted topics only' and open an issue for the OS-user wrapper. 4) Reuse the same wrapper to close the docker-image issue I-015. |
| Memory through the front door with a real identity | memory.py imports MemoryRepo in-process and logs in with AGENTS_MEMORY_DSN as am_app, naming its own tenant 'agents_debate' and user 'debate_system'. That scope is refused by the v0.3.x RLS gate, and the password can open any personal workspace. AGENTS_MEMORY_API_KEY is read and never used. | The debate holds AGENTS_MEMORY_URL and AGENTS_MEMORY_API_KEY only. The key belongs to one team workspace (for example team_debate) created in agents_memory. MemoryClient keeps its five public methods and calls the memory HTTP or MCP surface; the memory layer applies scope, quota and audit. | 1) Verify the break on a QA database. 2) Interim: set tenant to a 'team_' workspace and make the debate user a member, so the DSN path works again. 3) Add an HTTP transport behind the same MemoryClient methods, selected when AGENTS_MEMORY_URL is set. 4) Remove the DSN path and the psycopg dependency one release later. |
| One inbound-message gate for webhook and long-poll | Webhook and long-poll each parse mentions and commands themselves. The webhook has no chat or sender check, no timestamp check, an in-RAM replay list, and a permissive mode on loopback. | One function `authorize_inbound(event) -> Allowed \| Dropped(reason)` used by both transports: verified source (signature and fresh timestamp, or token), chat equals FEISHU_GROUP_CHAT_ID, sender is human, and control commands (/stop, /pause, /resume) limited to an optional operator allowlist DEBATE_OPERATOR_OPEN_IDS. Strict on every bind address. | 1) Fix the chat_id field and add the chat comparison (8 lines). 2) Add the 300-second timestamp check (4 lines). 3) Delete the loopback-permissive branch. 4) Move the three checks into one helper and call it from feishu_longpoll_client._handle_message too. |
| Secrets never enter state, logs or pictures | DSN and API keys are plain str in DebateConfig and copied into graph state; the GUI has a key input box; a tracked screenshot (docs/assets/feishu/06-credentials.png) shows a production app identifier and organisation name; the scanner skips images; history still holds old values. | Secret fields are SecretStr and excluded from state; keys come only from the environment or a secrets file, as agents_memory does; screenshots are redacted; the history scan is part of the local gate and is expected to be clean of live values because they were rotated. | 1) Rotate (I-001). 2) SecretStr plus exclude at orchestrator.py:571 (12 lines). 3) Delete the fc_key text input and its i18n strings. 4) Blur the identifier in the screenshot. 5) Add `scan_secrets.py --history` to the release checklist with an allow file for the dead blobs. |
| Token roles for the control API before it grows | One shared DEBATE_CONTROL_TOKEN guards pause, resume, stop and status. Lead D1 shows there is no API to start, list or read debates yet; the rescue plan will add one. | Two tokens checked by the same dependency: a read token (status, list, read transcript) and a control token (start, pause, resume, stop, inject). Both sent as `Authorization: Bearer`. Routes default to 503 without a token, exactly as today. The same check fronts any future MCP server. | 1) Accept `Authorization: Bearer` next to X-Debate-Token. 2) Add DEBATE_READ_TOKEN and a `require_token(role)` factory replacing require_control_token. 3) Apply it to every new /api/debates route as it is added. |

## Keys this role needs (names only)

- `FIRECRAWL_API_KEY`: A newly rotated key for the optional Firecrawl MCP entry in .mcp.json; the old one in history must be revoked.
- `FEISHU_APP_ID_1..4 and FEISHU_APP_SECRET_1..4`: Newly rotated bot credentials for live Feishu debates and webhook tests.
- `FEISHU_VERIFICATION_TOKEN_1..4`: Webhook token checks in strict mode; needed to test the fail-closed path.
- `FEISHU_ENCRYPT_KEY_1..4`: Signed and encrypted webhook events; needed to test the timestamp-freshness fix.
- `FEISHU_GROUP_CHAT_ID`: The one chat that inbound events must be scoped to.
- `DEBATE_CONTROL_TOKEN`: The /api/control/* and /api/status routes (503 without it).
- `AGENTS_MEMORY_TEST_QA_DSN`: A throwaway agents_memory v0.3.1 database to check whether the debate scope is refused by row-level security.
- `AGENTS_MEMORY_DSN`: The current direct database path of the memory seam (to be retired).
- `AGENTS_MEMORY_API_KEY`: The memory front door for the target design; reserved and unused today.
- `AGENTS_DEBATE_TRUSTED_USER_HEADER`: Multi-user GUI: the header name the login proxy sets.
- `AGENTS_DEBATE_USER_ID_SECRET`: Multi-user GUI: the 32+ character secret that turns the proxy subject into a memory and archive scope.
- `MODERATOR_LLM_PROVIDER and MODERATOR_LLM_API_KEY`: Optional flow-control LLM for early stop and the final summary; not needed for security tests.
- `Claude Code CLI login and Codex CLI login (not keys)`: The canary-file sandbox probes, which must run against the real CLIs on the owner's machine.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| DSEC-01 | CONFIRMED | Re-ran `scripts/scan_secrets.py --history` in AD: exit 1, and it lists blob 4c425dbfd59c `.mcp.json:7 firecrawl key`, blob 027871f9c8ac `docs/DEPLOYMENT.md` lines 235/239/298/302 and blob 87c93a527f9e `docs/feishu_setup_guide.md` lines 271/277/283/289 as `assigned secret`. The tracked tree scans clean. `.mcp.json` entered history in commit ebc893e, which is contained in origin/main, so the blobs are on GitHub, not only local. A masked shape check (length and character classes only, value never printed) shows real-looking values, not placeholders: 35 chars for the Firecrawl entry, 32 mixed-case alphanumerics in DEPLOYMENT.md, 36 chars in the Feishu guide. The register row is open and nothing in the repo records a rotation date. No guard exists in code; rotation can only be confirmed at the providers. Critical fits the scale (committed secret). The scan also flags `.env.example:35` and the scanner's own old fixtures in history; I did not check whether those are real. Not checked: whether the keys were in fact already rotated (that would drop this to a one-line doc fix). |
| DSEC-02 | CONFIRMED | Ran `create_provider('claude_code')` against a stand-in script (not the real CLI) and captured the argv: `-p --output-format json --permission-mode auto --allowedTools WebSearch --disallowedTools Bash,Read,Write,Edit,Task,WebFetch,Skill --append-system-prompt ...`. `--tools`, `--strict-mcp-config`, `--mcp-config` and `--setting-sources` are all absent, and HOME is in the child environment (line 30 of the allowlist). provider_agent.py tells debaters to use 'WebSearch/search MCPs', so MCP reach is intended, not accidental. tests/test_claude_code_provider.py:375 only asserts the seven names are in the list. No other guard found: the scratch working directory limits writes, not what user config is loaded. High stands (security hole on the default path, against the repo's own rule that debate text is untrusted). Two corrections for the plan. (1) The Grep leg of the failure scenario is weak: the Claude Code docs say the default tool set on macOS/Linux leaves out Glob and Grep, and Read deny rules are applied best-effort to them, so 'grep for the DSN' is unproven on a current CLI. The MCP and user-settings leg carries the finding by itself. (2) The proposed fix is incomplete: the CLI reference says `--tools` does not affect MCP tools, so the fix needs `--strict-mcp-config` and/or `--disallowedTools "mcp__*"` as well. Not checked: what a real `claude -p` run then permits (running claude was out of bounds). |
| DSEC-03 | CONFIRMED | Lines 135-139 build `exec --ignore-user-config --ephemeral --sandbox read-only --skip-git-repo-check -C <scratch>`; the constructor refuses any other sandbox value, and HOME and CODEX_HOME are in the child environment allowlist. Nothing disables the shell tool. OpenAI's own approvals-and-security page describes this exact combination: 'Read-only non-interactive (CI): --sandbox read-only --ask-for-approval never: Codex can read files and run commands within the read-only sandbox; it never asks for approval.' So shell reads outside the scratch directory are the documented behaviour, not a guess. The repo's wording only promises no file-write access (README.md:87), and CLAUDE.md:34 treats the read-only sandbox as the fence for untrusted debate text. tests/test_codex_provider.py has six tests, none about reads outside scratch. The env allowlist is real but beside the point: the dotenv file is on disk in the checkout (cli.py:406 loads it). Partial guard, one deployment path only: docs/DEPLOYMENT.md:76 sets ProtectHome=read-only for the systemd unit, which still allows reading. High stands (security hole on a documented, opt-in path that needs an injected instruction to fire). Not checked: an actual `codex exec` canary read (running codex was out of bounds). |
| DSEC-04 | CONFIRMED | Traced end to end by reading both repos. AD memory.py:87-88 and core/config.py:122-123 default to tenant `agents_debate`, user `debate_system`; `_make_scope` (line 575) passes them straight through; the GUI keeps the same tenant with a `web_<hmac>` user. The start-up check at memory.py:141 calls `list_investigations`, which goes through AM `repo_base._connect` -> `rls.connect` -> `rls.set_context` -> `am_set_context`. AM 0018_rls_prepare.sql:46-49 raises 42501 when row security is active and the tenant is not `team_*` and differs from the user; rls.py turns that into NOT_FOUND; AD catches it with a bare `except Exception` and prints 'Failed to connect to agents_memory; exception details omitted' (line 143). Migration 0019 enables row security on every non-exempt table and is in tags v0.3.0 and v0.3.1. The gate does apply to the documented login: AD's integration doc names role am_app, and AM's own acceptance stack rejects a DSN role with BYPASSRLS (scripts/acceptance/stack.py:233). No guard on the debate side: no env override of tenant, no doc line saying tenant must equal user, and AD's live boundary script still uses `agents_debate_qa_<uuid>` tenants with a different user. AD HEAD is dated 2026-11-16 and the RLS commit 2026-11-21, so the debate repo has never been run against it. High stands (wrong behaviour on the documented path; the memory layer silently off). Not executed: no database was available; one run of examples/verify_memory_integration.py against a v0.3.1 QA database would settle it. |
| DSEC-05 | **[Correction]** High → Medium | Every quoted fact holds. AD memory.py:101 reads AGENTS_MEMORY_DSN; docs/agents_memory_integration.md:47-51 tells the operator to use role am_app; AM 0018_rls_prepare.sql:43-52 takes both tenant and user from the caller and passes whenever they are equal (and the team arm trusts a caller-supplied member id); AGENTS_MEMORY_API_KEY is unused (lead D2). What does not hold is the severity as a stand-alone finding. There is no failure path of its own: the scenario needs a debater to leak the dotenv file first (DSEC-02 or DSEC-03) and then needs the attacker to reach the Postgres port. The DSN is not passed to debater child processes (neither child env allowlist contains it). am_app being trusted to assert identity is the memory layer's own design; the defect is that a second application was handed that role, which is a least-privilege and layering problem, that is design debt on this scale. The damage from the leak is already counted in DSEC-02/03. It should still be fixed, and by the same change as DSEC-04 (move the debate to the memory HTTP/MCP front door with a workspace-bound key), since against v0.3.x the direct-DSN path with the default identity does not work anyway. If the coordinator ranks by blast radius of the chain rather than per finding, treat this as the amplifier of DSEC-02/03, not as a third High. |

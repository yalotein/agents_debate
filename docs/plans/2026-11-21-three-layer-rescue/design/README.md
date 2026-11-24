# Design documents for the three-layer rescue

**Status:** proposed, 2026-11-21. **Plan:** [../2026-11-21-three-layer-rescue.md](../2026-11-21-three-layer-rescue.md). **Review:** [2026-11-21 three-layer review](../../../review/2026-11-21-three-layer-review/README.md).

Names used in every file here: **AD** = agents_debate, the discussion layer and, from now on, the information exchange layer. **AM** = agents_memory, the memory layer and the identity provider. Finding ids (DISC-02, MSEC-07) and root causes (RC-01 ...) point into the review's [findings register](../../../review/2026-11-21-three-layer-review/01-findings-register.md). Wave numbers point into the plan.

## Reading order

| File | What it settles |
|---|---|
| [10-target-architecture.md](10-target-architecture.md) | Processes, data model, runner, live rooms, what happens to each module of today's code |
| [11-discussion-protocol-and-remote-agents.md](11-discussion-protocol-and-remote-agents.md) | Speech contract, claim ledger, stages, judge, result document, A2A and pull seats, sandbox per seat kind |
| [12-security-and-memory-contract.md](12-security-and-memory-contract.md) | Trust boundaries, credentials, tenant isolation, the contract between the debate layer and the memory layer |
| [20-interfaces-and-parity.md](20-interfaces-and-parity.md) | Judgement of today's CLI, API, MCP and GUI; the target capability registry, routes, command tree and tools; the parity gate |
| [30-frontend-spec.md](30-frontend-spec.md) | Frontend overview: what it replaces, design principles, route map, navigation, who sees what, the six choices the owner should confirm |
| [31-frontend-tokens-and-rules.md](31-frontend-tokens-and-rules.md) | Design language (red brutalist, light and dark): tokens, the red family, error against brand red, stance colours, measured contrast, type, spacing, motion, icons, bilingual and theme rules; [tokens.css](tokens.css), [contrast_check.py](contrast_check.py) |
| [32-frontend-pages-core.md](32-frontend-pages-core.md) | Pages, every state: sign-in, workspace switcher, debate list, the guided create flow and lobby, the debate room, the result |
| [33-frontend-pages-more.md](33-frontend-pages-more.md) | Pages: lineage, archive and search, memory, agents, members, invites, access keys, settings, Feishu, errors |
| [34-frontend-components-live-parity.md](34-frontend-components-live-parity.md) | Component inventory, live updates and multi-user rules, accessibility checklist, the page-to-capability parity table |
| [35-frontend-open-points.md](35-frontend-open-points.md) | Where the pages still disagree with files 11, 20 and 40, and page actions with no capability; a ruling for each. Applied by plan row 6.0 |
| [40-i18n.md](40-i18n.md) | English and Chinese on every surface of both repos; the glossary |
| [50-keys-and-secrets.md](50-keys-and-secrets.md) | Every key and login, who provides it, and the secrets pattern copied from the memory repo |

## How the design was chosen

Three architectures were written independently (reuse the memory platform; a standalone debate service; protocol first) and scored by three judges with different lenses (fit to the owner's brief; an attacker and chaos engineer; a lazy senior engineer who will be paged). All three judges chose "reuse the memory platform" as the base: 7.9, 7.3 and 7.3 out of 10, against 5.6 to 6.9 for protocol first and 4.4 to 5.8 for standalone. Each judge also listed parts to graft from the other two designs and things that must not ship from any of them. The sections below record every ruling. Where a design file and this file differ, this file wins.

## A. Decisions that stand from the base


1. Identity, sessions, teams, invites and keys come from AM over HTTP (`/am/v1/*`). AD has no
   accounts table, no password code, no mail code.
2. Workspace = AM workspace id (personal user id or `team_<hex>`). Roles `owner` / `member` from AM;
   debate roles `host` / `participant` / `seat_holder` are derived per request.
3. Debate data lives in schema `agents_debate` in AM's Postgres database, with its own roles
   (`ad_app`, `ad_runner`, `ad_migrate`) and row-level security on every tenant table. The context
   gate `ad_set_context` checks live membership through one SECURITY DEFINER lookup in the AM
   schema. RLS is ENABLED, not FORCED (AM's own rule, `0019_rls_enable.sql:2`).
4. A run is an append-only `events` table with a gapless per-debate `seq`, plus one engine-state
   snapshot written in the same transaction as each accepted speech. Restart = load the snapshot.
5. Live stream = Server-Sent Events with `Last-Event-ID`; writes are plain POSTs.
6. One debater contract. Seat kinds: `claude_code`, `codex`, `a2a`, `connected`, `human`. Provider is
   chosen per seat.
7. Remote agents: public A2A 1.0 (HTTP+JSON binding, AD is the client) for agents that are servers;
   "connected seats" (pull: `turns.next` / `turns.submit`) for agents behind NAT and for humans.
   The private `/a2a/call` dialect in AM is not used and AD never becomes an inbound A2A server.
8. One capability registry (`CAPS`) in `agents_debate/service/`. HTTP routes, the CLI tree and the
   MCP tools are generated from it. The Vue app is a client of the same HTTP routes.
9. Memory is reached only through the AM front door (`POST /am/v1/tools/{name}`). No DSN in AD, no
   `import extensions.*`, no SQL on memory tables.
10. Frontend: Vue 3 + TypeScript + Pinia + vue-router + vue-i18n + Vite + pnpm in `web/`, built to
    static files, served by the AD API on the same origin.
11. No model API key anywhere in AD. The judge is a debater-CLI seat. `MODERATOR_LLM_*`,
    `OPENROUTER_*`, `OPENAI_*`, `ANTHROPIC_API_KEY`, `MINIMAX_*` leave the product.

## B. Changes to the base (grafts and conflict rulings)

| # | Topic | Ruling | Why |
|---|---|---|---|
| B1 | Identity on AD's own faces | Sign-in, sign-out, whoami, workspaces, members, invites and keys are **pass-through capabilities in `CAPS`** with faces `http`, `cli`, `web`. They are **not MCP tools**. CLI gets `agents-debate auth login|logout|whoami`, `workspaces list`, `members list|add|remove`, `invites create|list|revoke`, `keys list|create|revoke`. | Owner brief: CLI and API must do what the front end does. Attacker judge: identity administration must not pass through a model's tool call. |
| B2 | MCP exclusion rule | Each `Cap` has `faces` and, when a face is missing, `face_reason` in {`secret_in_or_out`, `administration`, `browser_transport`}. Off MCP: every B1 capability, `agents.register` when it carries a credential, `agents.check --accept-card`, `agents.remove`, `debates.delete`. The parity test asserts "every capability has every face **or a recorded reason**". | Standalone design rule, accepted by all three judges. |
| B3 | Key minting from the browser | Creating or rotating a key from a cookie session needs the password again (asked on every mint; see F1). AM side: keys get an optional expiry, a password reset revokes keys, a key cannot mint keys (MSEC-07). | Memory-security proposal 3; debate pages render model-written text. |
| B4 | Finishing sign-up inside the product | The Vue app owns the mailed-link routes (`/workbench#/auth/invite`, `/auth/reset`, `/auth/magic` on the shared origin) and calls the AM routes, with `auth/password` added to the pass-through allow-list. AM gains one setting, `AM_AUTH_LINK_BASE`, so links can point at the debate origin. Test: an invited new account sets a password and signs in. | Today the links land on a page only the RAGFlow-coupled gateway serves. |
| B5 | Seat credential for connected seats | AD issues a **seat token**: random, stored hashed, bound to one registered agent, valid only for `turns.next`, `turns.submit`, `turns.decline`, checked against the owner's live membership on every use, revocable. A member's `sk_am_` key is never handed to a seat process. | Attacker judge: an unscoped, non-expiring key beside an agent that reads hostile text. Small: one table, three checks. |
| B6 | Unforgeable tenant context | Add the test first: as `ad_runner` without a lease, and as `ad_app` after a raw `set_config('ad.tenant', ...)`, a read returns zero rows. Implement the gate so policies read a row written by the definer gate (keyed by backend pid and transaction id) in a table runtime roles cannot write. | "Context only through `ad_set_context`" is otherwise a convention. |
| B7 | Debater contract | Keep `AgentProvider.call_agent` as the one contract, with one optional `turn` argument. Add `A2AProvider` and `OfferedProvider` (connected and human seats) to it. Drop the base's new `Debater` protocol layer. Add `readiness()` to the base class (returns `tuple[bool, str]`, as both providers already do). | Lazy judge; less new code. |
| B8 | Web client types | Generated from `/openapi.json` (`pnpm -C web check:api`) plus a lint rule that forbids `fetch` outside `web/src/api/`. Drop `agents-debate dev gen-ts`. | FastAPI already publishes OpenAPI. |
| B9 | Migrations | One SQL migration per wave; a table arrives with the code that uses it. No generic idempotency-response table: keep unique keys on debate creation, events, interventions and accepted turns. | Lazy judge. |
| B10 | Processes | Production: `agents-debate serve` (API, no subprocesses) and `agents-debate runner` (no inbound port, dedicated OS user). Development: `serve --with-runner`, which refuses any bind that is not loopback. | Lazy judge wants one process by default; attacker judge forbids an API that spawns debaters when exposed. |
| B11 | Lease fencing | Lease carries an epoch. The statement that allocates `seq` also checks the epoch; zero rows means the lease is lost, the runner kills its child process group and drops the debate. A debate reclaimed more than three times ends as `failed` with a reason. | From protocol-first; closes the two-runners case. |
| B12 | Stream rules | Join = subscribe, read stored rows to head, then drain live skipping `seq <= last`. Frames `reset{slow|auth|limit}`; a reader more than 256 events behind is cut and resumes by `Last-Event-ID`. Streams and long-polls hold no database connection while they wait. | From protocol-first and the attacker judge. |
| B13 | Database role limits | `ad_app` and `ad_runner` get `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout` and `CONNECTION LIMIT`, set in `agents-debate provision`. The two `GRANT` lines for the membership lookup also live in `agents-debate provision`, not in an AM migration (AM's migration only creates the function, and filters `archived_at IS NULL`). | A stuck debate transaction must not take the memory layer down; AM migrations must run where no `ad_*` role exists. |
| B14 | Edge limits | 1 MiB request body cap before parsing on every AD route; per-credential rate limits on turn and intervention routes; forwarded client address trusted only from listed proxies. Same body cap on the AM gateway (ADV-06). | Attacker judge. |
| B15 | Fencing rule for obligations | The "you must answer" list given to a debater holds labels and seat names only. Claim and reply text always stay inside the untrusted-text fence. | A hostile remote agent must not write into the trusted part of an opponent's instruction. |
| B16 | Early stop | Needs parsed footers and at least one claim per active debater in the window. It never fires on an empty ledger. | Attacker judge. |
| B17 | Store failure | A speech that was produced but failed to commit is retried against the database, not asked of the model again. On a store failure the debate goes to `paused` with a reason. A second `turns.next` by the same holder rotates the turn token instead of losing the turn. | Attacker judge. |
| B18 | Streamlit | Frozen (no new features) from Wave 1. Deleted in the wave where the Vue room passes the two-browser test, not before. The JSON archive keeps being written until that same wave. | All three judges after grafts. |
| B19 | Judge | From the first engine wave the judge runs on a debater CLI (no web search, same sandbox) and returns the result shape. There is never a wave without synthesis. The template fallback remains only as an honest "no synthesis" result and is never stored as decided. | Standalone graft; golden rule 1 of the repo (no model API keys). |
| B20 | Code layout | Nodes and orchestrator move to `agents_debate/engine/`, split by job so every file is under 500 lines. `tests/test_file_sizes.py` fails on any own source file over 500 lines (docs and generated files exempt). | House rule; standalone graft. |
| B21 | Gate | `scripts/gate_local.sh` in AD with three tiers (no services / real Postgres and AM platform / live CLIs opt-in) that prints `SKIPPED: <key name>` for every tier it cannot run, plus a pre-push hook. A dump-and-restore drill is a gate step in AM. The memory contract test is run by both repos' gates. | Standalone graft; MTO-06; MEMA-07. |
| B22 | Recall | Title-word match (Chinese-aware: Latin words plus overlapping two-character pairs) is the default; semantic search replaces it only when AM answers without `degraded: true`. Recalled lines carry speaker, stance and final status under an "unverified claims from earlier debates" header. `memory.share_with_remote` defaults to false: recalled memory is not sent to `a2a` seats. What debaters were shown is stored in the `memory.recalled` event. | Keeps the cross-debate recall that works today in the memory-only setup; trust labels from ADV-05. |
| B23 | A2A scope | Register, pin the Agent Card hash, check at debate start, one probe turn before a new agent counts as ready, egress pinned to the resolved address, no redirects, private and NAT64 addresses refused. Not in scope: streaming, push notifications, gRPC, OAuth/OIDC/mTLS, JWS card signatures, 60-second card polling. | Lazy and attacker judges agree on this cut. |
| B24 | AM relay and demo fleet | Frozen. AD's plan does not delete or extend `extensions/platform/a2a_web.py` or `extensions/testing/demo_agent/`. AM decides its fate; the AM docs stop calling it the product's A2A layer. | Lazy judge; keeps the two release trains apart. |
| B25 | Exit codes and error codes | Shared error codes keep AM's names (`UNAUTHORIZED`, `INTERNAL_ERROR`, `RATE_LIMITED`, ...) and AM's exit codes for those names. AD-only outcomes use codes from 10 upward (10 stopped, 11 failed, 12 timed out). | Two judges found collisions in the designs. |
| B26 | AM preconditions | Before AD's tenant wave: MCQ-01 (per-caller rate limits, probes exempt), MTO-03 (limit settings reach the container), `/ready` and the gateway usable in memory-only mode (MUI-02), `limit` on `list_investigations` (MCQ-06, MIFC-05), newest-first recall (MCQ-03), MSEC-07 (key rules), MSEC-05 (RLS health check fails closed), MSEC-01 (encoded `?` and `#` in gateway paths). | The debate product stands on AM for every request. |

## C. Owner decisions (the plan proceeds on the recommended default; each can be flipped)

| ID | Question | Recommended default | Alternative | What changes |
|---|---|---|---|---|
| D1 | Identity source for the debate product | Reuse AM accounts, sessions, teams and keys | A standalone account system in AD | Alternative adds about 2,900 lines and a second login; all three judges reject it. |
| D2 | Feishu | Keep, but only as an **API client bridge** in the last wave (inbound gate with chat allow-list, freshness window, named senders). Wave 1 hardens the current inbound path; the old in-process Feishu agents are removed when live rooms ship. | Delete Feishu for good | Deleting closes eleven findings at once and removes seventeen keys; keeping honours "fix and harden everything investigated". |
| D3 | How a finished debate reaches memory | A host publishes (one button, one command, one MCP tool); `agents-debate run` publishes at the end unless `--no-publish`; the result page says "not in memory yet". | Automatic publish for team workspaces with a team-pinned `sk_am_` key sealed so only the API process can open it (the runner never can) | Automatic publish needs a stored credential and removes the person from the decision; two judges call that a risk, one asks for it. |
| D4 | Language of repository documents | Keep rule 4 (docs in English) for engineering docs; add Chinese mirrors for the user-facing three: README, install guide, user guide. Needs a one-line change to rule 4 in CLAUDE.md and AGENTS.md. | English only | The product becomes bilingual on every surface either way; this is only about docs. |
| D5 | WebSearch default for debaters | On by default **inside the allow-list sandbox**, off per debate with one flag; the test states that rule. PR #2 flipped the old opt-in test without a recorded decision. | Opt-in only | With an allow-list sandbox and fenced text the risk is bounded; research is the point of the product. |
| D6 | Codex seats | Off unless `AD_ENABLE_CODEX=1` and the read canary passes on that runner (separate OS user or container). | On by default | Codex's read-only sandbox can read the whole disk (DSEC-03). Not tested here: Codex is not logged in on this host. |
| D7 | Rotation of leaked credentials (I-001) | Rotate the Firecrawl key and both Feishu app secrets at the providers before any other work is pushed; then add the dead blobs to the history-scan allow file. | none | Owner action; it has been open since 2026-09-04 and keeps the `secrets` CI job red. |

## D. Wave order (each wave ships alone and has a runnable check)

| Wave | Name | Repo | Depends on |
|---|---|---|---|
| 0 | Owner actions and decisions: D1 to D7, key rotation, keys handed over | both | nothing |
| 1 | Make PR #2 green and safe (no rebuild) | AD | 0 (rotation for the `secrets` job only) |
| 2 | Harden the memory platform the product will stand on | AM | nothing; can run beside Wave 1 |
| 3 | One engine: delete the second code paths, per-seat agent kind, one run lifecycle, judge on a debater CLI, debate language, `engine/` split | AD | 1 |
| 4 | Tenant store, identity, service layer, generated HTTP + CLI + MCP, parity gate, bilingual error catalogue, secrets pattern | AD (+ one AM migration) | 2, 3 |
| 5 | Runner, events, turns, live rooms, connected and human seats, seat tokens | AD | 4 |
| 6 | Vue frontend in the red brutalist language, light and dark, English and Chinese; Streamlit deleted at the end | AD | 4 for the shell, 5 for the room |
| 7 | Discussion protocol v2: speech footer, claim ledger, answer obligations, cross-examination, evidence states, result document | AD | 5 |
| 8 | Memory through the front door: Debate Record v1, recall with trust labels, publish, contract test in both gates; Workbench shows evidence | both | 7 |
| 9 | Remote agents over A2A 1.0; a mixed-seat debate | AD | 5 |
| 10 | Bridges, operations and polish: Feishu bridge (D2), a Docker image that can run a runner, restore drill, Workbench restyle to the shared tokens, remaining Medium and Low rows | both | 6, 8 |

Rule from Wave 4 on: a capability is done only when HTTP, CLI and MCP have it (or carry a recorded
reason) and, from Wave 6 on, the Vue app has it too, in both languages and both themes.

## E. Things that must not ship (from the judges, all accepted)

1. A second account system in AD.
2. FORCE row-level security with definer functions owned by the table owner, or any BYPASSRLS role.
3. Restart by folding the event log into engine state.
4. Identity or access administration as MCP tools.
5. A stored memory key that the runner can open.
6. An API process that spawns debater CLIs on a non-loopback bind.
7. A worker slot held while waiting for a human or a pull turn.
8. Interventions delivered through the one-slot `MessageGateway`.
9. Turning CI green by deleting the Dockerfile or the `container-audit` job.
10. The old in-process Feishu path kept alive beside the new engine.
11. Agent-written text outside the untrusted-text fence.
12. An early stop that an empty ledger can trigger.
13. Any debater kind offered on a host where the read canary was not refused.
14. The private `/a2a/call` dialect, an inbound A2A server, or deleting AM's relay from AD's plan.
15. A browser cookie that can mint a permanent key without a fresh password check.
16. Fake CLIs as the proof that mixed seats work. Seats are played through the API by the test
    itself; real CLIs run in the opt-in live tier. Existing fixtures under
    `tests/acceptance/fixtures/` stay for process-level tests only.
17. Stopping the JSON archive before the wave that deletes Streamlit.
18. Recall that depends on semantic search alone.

## F. Rulings after the consistency pass

One editor aligned files 10, 11, 12, 20, 40 and 50 and left these for a ruling. Each is settled here.

| # | Question | Ruling |
|---|---|---|
| F1 | B3 says "fresh password check within 5 minutes"; 12 and 20 ask for the password on every key mint | Every mint asks. Stricter, and no timer to build |
| F2 | B15 says the obligations list holds seat names; 11 and 12 use seat letters | Seat letters. Names are free text and would carry untrusted text into every prompt |
| F3 | `AGENT_NOT_VERIFIED` status and exit code | 409, exit 7, as written in 20 |
| F4 | `agents-debate seat --model` | Not in the first build. A connected seat uses the seat holder's own CLI default |
| F5 | Debate language `auto` | Leaving the field out means auto. No explicit `auto` value |
| F6 | A capability for the account language (40 section 7) | `auth.language_set`, a pass-through to AM, added to the table in 20 when Wave 10 builds it. Until then the choice lives in the `ad_ui_language` cookie |
| F7 | `memory.publish` `include` values against the result-document keys | Two vocabularies on purpose. `include` is a filter (`agreed`, `contested`, `unanswered`, `conceded`, `open_questions`, `blind_spots`, `evidence`, `verdict`); 12 section 9 maps each value to result keys |
| F8 | Where the texts of speech-outcome codes (`AGENT_*`, `FOOTER_*`, `JUDGE_*`, `RUNNER_LOST` and the rest) live | In the locale files under `speech_outcome.<CODE>`, covered by the same key-parity test as API errors (40 section 4) |
| F9 | New AM setting names `AM_GATEWAY_TRUSTED_PROXIES`, `AM_RLS_OPTIONAL` | Proposals. The AM owner confirms or renames them in Wave 2 |
| F10 | Seat token prefix and environment name | `sk_ad_seat_` and `AGENTS_DEBATE_SEAT_TOKEN` |
| F11 | Headless Claude Code login for a runner with no browser | `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`, passed to the child from Wave 1; see 50 section 5 |
| F12 | CI | The owner ruled on 2026-11-21: no CI for agents_debate. The local gate (`scripts/gate_local.sh`, run by a pre-push hook) is the gate. Where a design file says a "CI job" must be green, read "the same step in the local gate". The old workflow file `.github/workflows/ci.yml` is not a gate; whether to delete it is the owner's call |
| F13 | A session signed in with an access key tries to mint or rotate a key (NEW-015) | New error `SESSION_REQUIRED`: 403 with no `WWW-Authenticate`, so the gateway keeps the session; the Workbench hides Create and Rotate for key sign-ins |
| F14 | Recall `items` share the character budget with the four string lists (NEW-058) | Keep one honest budget with the legacy lists first; a caller that needs every item (the Workbench evidence view) asks for a larger budget |
| F15 | What counts as a "recorded provider fault" in release acceptance (NEW-062) | Only agents_memory's own provider-fault log lines, matched by request id; anything else blocks the tag |
| F16 | The evidence view needs every source of an investigation (NEW-071) | `get_provenance` with no claim returns the whole investigation, capped at 500 rows with `truncated`; same tool on every face, no new tool |
| F17 | Callers may send their own `X-Request-ID` (NEW-075) | Accepted. Request ids are for correlation only and never decide access, tenant or limits |
| F18 | Which environment variables reach an agent CLI child (NEW-076, NEW-084, NEW-089) | A variable that is how that CLI itself logs in may pass (`CLAUDE_CODE_OAUTH_TOKEN`, `CLAUDE_CONFIG_DIR`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`; `CODEX_HOME` for Codex). agents_debate never asks for, stores, configures, displays or uses a model key; `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` stay dropped. Readiness proves a sandboxed call can log in. This refines design 50 section 3.4 |
| F19 | A stop has no reason code in design 11 section 7 (NEW-082) | `synthesis.reason = "STOPPED"`; the judge CLI is not called or retried after a stop; the catalogue has `speech_outcome.STOPPED` |
| F20 | A debate with no CLI debater (all human) has no judge (NEW-083) | Ends with `JUDGE_ABSENT` until the seats model (Wave 5) can seat a judge CLI on its own |
| F21 | Judge prompt language rule (NEW-091) | The judge gets its own key `prompt.rule.judge_language`: answer in the debate language, JSON keys stay English |
| F22 | CLI text: plan row 3.6 said Wave 3, design 40 section 11 said Wave 4 (NEW-092) | Wave 3 (the plan row); the reader language comes from `--lang`, `AGENTS_DEBATE_LANG`, then the locale |
| F23 | Do tests count under the 500-line rule (NEW-093, NEW-104) | Yes. Files a later wave deletes sit in a frozen ceiling list in `tests/test_file_sizes.py` that may only shrink |
| F24 | Per-seat provider in the frozen Streamlit GUI (NEW-086) | Not added (B18). Per-seat providers work from the CLI and Python now; the web seat builder is row 6.2 |
| F25 | Does the default gate run tier 2 (design 50 section 9 against B21) | No. The default is tier 1; `--tier 2` must be asked for, and a tier 2 that cannot run is INCOMPLETE, not a pass |
| F26 | `AM_PG_OWNER_DSN` in AD's secrets example (design 10 against design 50) | Never in the file. It is typed in the shell of the one `agents-debate provision` command |
| F27 | `provision` creates the schema with `AUTHORIZATION ad_migrate`, which needs a superuser owner | Accepted, the same need as agents_memory's own provision. Managed Postgres without a superuser is not supported until someone needs it |
| F28 | The `tenant.denied` audit act cannot be written by `ad_app` | Write it through a definer function `agents_debate.ad_audit_denied(tenant, user)` owned by `ad_migrate`, with the one-row-per-user-per-workspace-per-minute cap inside; EXECUTE for `ad_app` only. Lands in migration 0002 (row 5.1) |
| F29 | Imported history needs event types the catalogue lacks | `debate.imported` and `speech.imported` join the event catalogue (design 10 section 4) and its test (row 5.3) |
| F30 | Seats of imported debates from the deleted direct-API stack | Kind stays `claude_code` (they never run again); `seats.meta.imported_provider` keeps the original provider and the history page shows "imported" (row 6.2) |
| F31 | Re-guessing the debate language when only the topic changes | Not done. The language is settled at create, or again by an explicit null (`--language auto`) |
| F32 | `tenant.denied` can be flooded with made-up workspace ids (NEW-139) | A path workspace id that agents_memory could never issue is refused before the gate with `WORKSPACE_NOT_AVAILABLE` and no audit row; `ad_audit_denied` also stops at 10 rows per user per minute across workspaces |
| F33 | Who writes `engine_state` and the lease columns | Only the runner's definer functions. `ad_app` has no SELECT, INSERT or UPDATE on them (stricter than design 10 first said) |
| F34 | `engine_state` at most 1 MB cannot hold the largest allowed debate | The CHECK allows 16 MiB; a write the store refuses for good ends the debate `failed`/`store_rejected`. The LangGraph checkpointer stays the upgrade path |
| F35 | Codex seats | Never offered, even with `AD_ENABLE_CODEX=1`, until a Codex read canary prints REFUSED on the host (owner row 0.4 logs Codex in) |
| F36 | `turn.progress.phase` for a local CLI speech | `writing` for the whole speech while the runner reads `--output-format json`; `searching` appears only if the runner moves to stream-json |
| F37 | Rate of `events.list` | 60 a minute per credential, the stream form included; waiting long polls count against the stream limits (5 per user, 50 per debate) |
| F38 | A waiting long poll holds one API worker thread | Accepted at the target load (one team). Move the long-poll routes to async when more than 30 wait at once |
| F39 | Asking for the state a debate is already in (pause a paused debate) | `409 DEBATE_STATE_CONFLICT` with the current status in `details`, as design 10 and 12 say; design 20 corrected |
| F40 | Name shown for an intervention's sender | The email part before `@`, else the user id, fenced as untrusted text, until agents_memory has a display name |
| F41 | CLI flag names | The request field names (`--turn-token`, `--agent-id`, `--target-seat`): the parity test requires it; design 20 section 5.1 corrected |
| F42 | A human seat nobody holds | It starts held by the debate's creator until `seats.assign`; `debates.start` refuses an unheld human seat |
| F43 | Where a seat token is refused on other routes | An ASGI gate answers 401 before any body is parsed |
| F44 | A2A binding (the row text said JSON-RPC) | HTTP+JSON only, as A7 and B23 say; a card that offers only JSON-RPC answers `AGENT_PROTOCOL_UNSUPPORTED` |
| F45 | `agents.check` needs the sealed credential for its probe turn, in the API | The definer `ad_agent_credential` returns it only to the agent's registrant or a workspace owner; any member may still check the card without a probe |
| F46 | `AD_A2A_ALLOW_PRIVATE` admits loopback only | Renamed `AD_A2A_ALLOW_LOOPBACK`; test use only, off by default, never settable from a debate |
| F47 | A speech whose prose is empty and whose footer is valid | A failed speech, `EMPTY_SPEECH`, counted by the circuit breaker; its footer does not enter the ledger |
| F48 | Seat letters (design 11 said `seats.position`, which counts the judge) | Order among the debater seats, the judge left out; the judge is `J` |
| F49 | Rule 4 (drop a reply to one's own claim) against table 4.2 (the owner's rebut or clarify answers the attacks) | Table 4.2 when the own claim is `contested`; otherwise the reply is dropped |
| F50 | `shuffle_speakers` and `shuffle_seed` after ruling A5 | Rotation is the default; the shuffle options go with Streamlit, their only user, in row 6.5 |
| F51 | A cited source whose host does not resolve, or whose address the egress rules refuse | `not checked`, not `unreachable`; `unreachable` is a failed connection or HTTP answer from an allowed address |
| F52 | A claim whose every rebut was withdrawn while not every other seat agreed | Back to `open`; `unexamined_claim` only for a claim no other seat ever replied to |
| F53 | A human seat cannot answer a duty (it writes no footer) | The browser's human turn form builds the footer from fields (join row after Waves 6 and 7; built in `c0be978`); until then a duty put to a human seat is listed, not enforced |
| F54 | MUI-06 asks to rebuild the agents_memory Workbench in Vue 3; plan row 10.3 says restyle | Restyle stands: the existing app with the shared tokens, the same contrast script and keyboard walk. The Vue 3 house rule (A10) is about agents_debate's `web/` |
| F55 | MUI-07 asks for dashed destructive buttons and striped confirm headers | Design 31 wins: destructive is a solid error outline that fills on hover; stripes mean the oppose stance only, dashes an open dispute |
| F56 | agents_memory line length | `ruff format` wraps at 100; E501 at 120 catches only what the formatter cannot wrap |
| F57 | A version of agents_debate without agents_memory (asked 2026-11-22) | None. The owner ruled agents_memory required: it is the identity provider, the store's host and the memory layer. No standalone mode, no local accounts, no second store. `serve`, `runner` and `doctor` fail clearly when it is not reachable, and the README lists it as a prerequisite |
| F58 | Design 32 asks for a six-box sign-in code page | None: agents_memory mails a link, not a code. Sign-in by mailed link only |
| F59 | An existing account's invite mail points at `/workbench#/workspaces`, where the debate app cannot list invites | `invites.mine` (pending invites to the caller) is built in the join row on agents_memory's route, and that landing lists them with Accept (rulings B4 and 35 B4 move from Wave 10 into the join row) |
| F60 | Ruling 35 B2 links to the memory Workbench, but on the shared origin `/workbench` is the debate app's mailed-link landing | The link uses agents_memory's own public address from `AD_MEMORY_PUBLIC_URL`; with it unset the link is hidden and the page names the `am` CLI command |
| F61 | Design 31 wants the theme set before first paint with an inline script; the CSP forbids inline scripts | A same-origin script file loaded first in `<head>`; the CSP stays `default-src 'self'` |
| F62 | The word, icon and border for the claim state `agreed`; old font stacks and FOR/AGAINST in `tokens.css` | `Agreed` / `一致认可`, Lucide `check-check`, solid border with a 4 px text-primary left bar, in design 40's glossary; `tokens.css` takes design 40 section 10's font stacks and the words SUPPORT/OPPOSE |
| F63 | The create flow preselected `interventions: hosts` while the service default is `all` | One default on every face: `all`. The create flow preselects the service default |
| F64 | Pages drew totals (`1-25 of 27`), but lists page by cursor | No totals: the pager names the rows shown; a total appears only where the service returns one |
| F65 | Feishu command gate (design 12 section 7 named `DEBATE_OPERATOR_OPEN_IDS` and slotted `FEISHU_*_1..4`) | A workspace owner binds each Feishu sender to an agents_memory account (`bridges.bind`); the bridge acts as that account, so the API's own host check decides; an unbound sender is told so. `FEISHU_ENCRYPT_KEY` is required (signature always checked); one unslotted `FEISHU_*` set per bridge process |
| F66 | Audit act `inbound.dropped` (design 12 section 8), which a bridge has no capability to write | Dropped from the design: the bridge logs each drop with its reason and answers the sender; no audit row |
| F67 | Plan row 8.1 said six tool calls; design 12 sections 0 and 9.2 list seven (`record_ruled_out`) | Seven, as design 12 says; plan row 8.1 corrected |
| F68 | Design 12 section 9.1 leaves `workspace_id` out for a personal workspace, without saying how the client tells the two apart | The client sends `workspace_id` only for ids that start with `team_`; anything else goes as personal and agents_memory takes the workspace from the bearer. A malformed team id is still sent, so agents_memory refuses it instead of writing to the personal workspace |
| F69 | Design 12 section 8 records `memory.share_with_remote_enabled` when "a host turns sharing on", without naming the call | One audit row at `debates.start` when `config.memory.share_with_remote` is true and the debate has an A2A seat: one row per debate that ran with sharing |
| F70 | Design 35 B7/B8 (`from_debate_id`, `carried[]`, lineage) was listed for Wave 8, but no Wave 8 row named it | Built in row 8.3: `debates.create` takes `from_debate_id`, the follow-up recalls the parent first and `debate-result/1` carries `carried[]` (label, the parent's final state, text). The follow-up's own state per carried item and the lineage page are join-row web work (not built in the join row: deferred as [I-039](../../../issues/README.md), 2026-11-24) |
| F71 | Ruling A13 gates "claims from human seats" behind the host's tick; other text a person wrote was not named | Everything a person wrote is gated behind `include=human_text`: human-seat claims and questions, the room's questions and flags, blind spots that repeat them, a person's rebuttal quoted in a concession, sources only people cited, and, in a debate with a human seat, the verdict and judge notes |
| F72 | A second host publishing a debate already published | After a publish completes, any host gets the stored Publication; `CONFLICT` only while another host's publish is unfinished |
| F73 | Design 35 B7 says the follow-up "recalls the earlier result through memory"; agents_memory appends notes to open lines and leaves out open findings that have support | Recall lines still come through memory. `carried[]` is built from the parent's stored result filtered by its `Publication.include`, so it carries exactly what was published, word for word |
| F74 | Audit act `debate.exported` (design 12 section 8) is written by nothing: `debates export` is a client-side composition of four reads (join-lane review, J.1 SECURITY-3; I-042) | The act leaves design 12, as F66 did for `inbound.dropped`. An export is `debates.get`, `events.list`, `result.get` and `ledger.get`: four reads a member may make unaudited on every face. A row on one packaging of them would record one path and none of the others, so it would mislead rather than control. Nothing is given up, because no row is written today; and it is the smaller way (no route, no registry row) and no weaker (no new tool hands a model a whole debate in one call). Accounting for the four reads themselves would be a new decision and a new row, the owner's. Design 12 section 8 corrected 2026-11-24 |
| F75 | `debates.export` is a capability on all four faces in design 20 (HTTP `GET .../export?format=`, MCP `debate_export`), design 34 section 10.3, 11 and 40; the tree ships a client-side CLI composition (`faces/export.py`, under `COMPOSITIONS` in the parity test), the registry has no row and no reason, and `faces/mcp.py` still names a tool that does not exist (join-lane review, J.1 TRUTH-4; I-043) | A client-side composition, like `debates watch`, `run` and `seat`: the four reads of F74, then Markdown or a JSON bundle. It is not a capability. The names left design 20, 34, 11 and 40 on 2026-11-24, and an MCP client formats `debate_get`, `debate_events`, `debate_result` and `debate_ledger` itself. Smaller (no route, tool, registry rows or golden file) and no weaker: each read is permission-checked and rate-limited as before, and no MCP tool hands a model a whole debate in one call. One dead name stays for a code step: `debate_export` in `UNTRUSTED_TOOLS` (`agents_debate/faces/mcp.py`) |
| F76 | The Feishu page's readiness: design 33 section 7.15 and 35 B10 read it from `system.doctor`, while design 50 section 3.3 and F65 keep the `FEISHU_*` settings in the bridge process, which `system.doctor` cannot see (join-lane review, J.8 BACKEND-1, SECURITY-1, TRUTH-1, and the J.9 builder's note; I-052) | As built (`13c6818`, `05c2722`): `system.doctor` reports no bridge setting, and the API's environment is never read for readiness. The page's one check is whether a sender is bound (`bridges.list`, an owner's to read); a member's badge claims no readiness; the page says the bridge is checked where it runs. This replaces 35 B10 and the three settings checks of design 33 section 7.15 (both corrected 2026-11-24). Stricter: the only way to turn the old checks green was to put `FEISHU_APP_SECRET` and `FEISHU_ENCRYPT_KEY` into the internet-facing API process. Smaller: the settings report and its three tests are deleted. A real "configured and running" check needs the bridge to tell the API over an authenticated call: a new capability, the owner's call and a new row |
| F77 | Who reads the sender bindings: the J.9 ask said members read the list; `bridges.list` is a workspace owner's in the registry (permission `owner`) and in the service (the J.9 builder's note) | As built (`479f1b3`): owners only. A member sees the badge and the check and is told the bindings are an owner's; the page never asks a member's browser for the list. Stricter: the list pairs chat ids with accounts and names who bound each one. Smaller: no registry, golden-file or service change. Design 33 section 7.15 corrected 2026-11-24 |
| F78 | `AD_MEMORY_PUBLIC_URL` with user information (an address of the shape `https://<user>:<password>@host`): F60 does not say whether it may appear, the validator refused `javascript:` only, and `GET /ad/v1/meta` needs no credential (join-lane review, J.8 SECURITY-4 and J.1 SECURITY-1) | As built (`13c6818`, `05c2722`): refused like `javascript:`. `public_memory_url()` answers none for user information and for a port that is not one, so the link is hidden and the `am` command named (F60's fallback), and the web builds no link from such an address. Stricter: a password in an operator's variable would otherwise reach every unauthenticated caller of `/ad/v1/meta` and every `debate_doctor` result. Smaller: two conditions in a validator that exists |
| F79 | The overflow menu's "Keyboard shortcuts" (design 32 section 7.5) and the room keys of design 34 section 10.1 (the `?` dialog, `j`/`k`/`l`/`c`/`e`/`p`/`i`, a settings switch): built nowhere, named by no plan row, not in NEW-278 (the J.8 builder's note; J.8 TRUTH-6; I-049) | Not built: the item and the room keys leave the design (32 section 7.5, 33 section 7.14, 34 sections 10.1 and 10.3; corrected 2026-11-24). The room's keyboard path is Tab, Shift+Tab and Enter, with Ctrl/Cmd+Enter to send, which the browser tests' keyboard walk steps through. Smaller: no key handlers, dialog, switch or catalogue keys, and no shortcut is lost that exists. A product choice, so as in section C the owner may flip it: reopening it is a plan row |
| F80 | "A count on a segment shows unseen activity" at 390 (design 32 section 7.5): not built; the ledger's tabs carry their totals (the J.8 builder's note) | The sentence left design 32 section 7.5 on 2026-11-24. The panel's tabs carry their totals, and the stream's "Jump to live (n new)" is the room's one unseen count. Smaller: no per-tab seen state. A product choice: the owner may flip it |
| F81 | The room at 390: design 32 section 7.5 asks for a four-segment control (Stream, Claims, Evidence, People) and "a sticky bottom bar that opens a sheet"; rows 6.3 and J.4 built a two-way switch (the stream, or the ledger panel with its own tabs) and the full composer, and since `05c2722` a ledger tab has the screen to itself and a room has no bottom tab bar (the J.8 builder's note; the captures ROOM-3; I-045) | As built: the two-way switch with the ledger's tabs stays (they carry Claims, Evidence, Questions, People and Memory, more than the four segments, in one control), and the composer stays the full form, drawn with the stream only. Design 32's 390 paragraph was corrected on 2026-11-24. Smaller: no second control and no sheet to build. Nothing is hidden that a reader cannot reach. A product choice: the owner may flip it, and the one-line composer that opens a sheet is then a plan row |
| F82 | The app bar inside a room: design 30 section 6.3 replaces it with the room bar (the back arrow and the language switch stay), and design 31 rule 8 puts the language switch in the app bar on every page; the build keeps the app bar above the room bar (the captures ROOM-7; I-047) | As built: the app bar stays inside a room; design 30 line 199 was corrected on 2026-11-24. The bottom tab bar is not drawn in a room (design 30 line 200, `05c2722`). Smaller: no room bar to rebuild, and the language switch, the LIVE counter and the account menu stay where every other page has them. A product choice: the owner may flip it |
| F83 | Design 40 section 9 and finding I18N-12's fix row disagree with plan row 10.5 on three points: the guide's path (`AD/docs/usage/user_guide.md` in the design, `docs/user_guide.md` in the row), the mirror test (`tests/test_docs_mirrors.py`, comparing headings, fenced code and links, in the design; `tests/test_doc_mirrors.py`, headings only, in the row's ask), and `AD/docs/resource_citations_zh.md` (deleted in the design, kept by the row's rules); the fix row also names the Feishu guide as the third mirror, where the plan row and D4 name the user guide (the mirrors lane's note; NEW-434) | As built (`ff86af5`, `422e18a`): the guide is `docs/user_guide.md` with `docs/user_guide_zh.md`, beside the other user guides, and the fix row's "Feishu guide" is read as the user guide of the plan row and D4. The test is `tests/test_doc_mirrors.py`, and it has the reach the design asked for: for each pair the headings, the fenced code line for line (a comment and a diagram's labels may be translated) and every relative link of the mirror (NEW-459). `docs/resource_citations_zh.md` is kept, and rule 4 names it as the one older Chinese document that no pair holds: three documents link to it and `tests/citations/test_debate.py` reads it, so deleting it breaks three links and a test to make a rule tidy. Smaller: no file moves and no link changes, and the design's check was met in the test that exists, not in a second file. Security is not touched by either option; the stricter reading is the test's reach, where a mirror whose commands or links drift now fails the gate. Design 40 section 9 corrected 2026-11-24 (the table's three rows, the bullet on `resource_citations_zh.md`, the rule as adopted and the Check line) |
| F84 | The row 10.5 ask's build list places "the stop and the result screen with its sections" before "publishing to memory, and the follow-up", while the convention it quotes ends each video on the completed result; a host's Stop ends a debate as a partial record with no verdict (the videos lane's note; NEW-444) | As built (`f5f2f69`; both videos recorded again in `f59c6a0`): the main debate runs to its verdict, is published and followed up, and the Stop is the last step, on the follow-up (`scripts/record_demo_walk.py:338-353`). Smaller: no second script and no re-record. No weaker: the viewer sees the result screen with its sections (step 5 of the demo README), the publish and the follow-up (steps 6 and 7), and then a stop; a video that stopped the main debate would have shown no verdict, and the result is what the demo exists to show. The demo README says what each video ends on. A product choice: as section C says, the owner may flip it, and a video that stops the main debate is then a re-record with another script |


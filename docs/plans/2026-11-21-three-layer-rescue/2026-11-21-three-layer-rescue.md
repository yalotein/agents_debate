# Rescue and harden the three-layer system

**Status:** the final records are written, 2026-11-28: every plan row is done (Waves 1 to 10, the join row J.1 to J.9, row 10.5 and wave K), the final whole-system review is made (three rounds, 158 findings and four notes, 162 rows: NEW-530 to NEW-691, none refuted, their fixes on both branches, the [changelog](../../changelogs/2026-11-27-final-whole-system-review.md)) and its remainder with it (I-077 and I-085 closed; REM-1 to REM-3, NEW-698 and NEW-699 fixed; NEW-696 and NEW-697 deferred with their rows I-087 and I-088; NEW-700 dated: the [final records](../../changelogs/2026-11-28-rescue-final-state.md)); the clean-environment gates have been run on the final trees, and two of their parts wait on the owner (the rotation and Docker's engine); the read canary of condition 3, which is no step of either gate, waits on the debater's login. Of the goal's seven conditions, 1, 5 and 6 hold, 2 and 4 hold but for the owner's items, 3 does not hold for the owner's login, rotation and Docker's engine, and 7 holds by these records, corrected after each of two independent reads (seven findings, all Low). What remains is the owner's (Wave 0, Docker's engine, the live stack of agents_memory, the live checks of rows 10.1 and 10.2, the ninth clause of row 10.A and the live read canary of condition 3, which wait on the debater's login), the dev worker's open rows of the board; the pull requests are open since 2026-11-28 (agents_debate #3 against PR #2's branch, agents_memory #16 against `main`), neither merged. The plan proceeds on the recommended default of each owner decision; D1 to D6 are the owner's to confirm (I-038). This line read "proposed, 2026-11-21. Not started" until the records of 2026-11-27 dated it, and "in progress" until those of 2026-11-28. Dated 2026-11-29: wave L (L.1 to L.7) is built on this branch (`c09eb97` to `598f31b`) and its Check is recorded in its section ([changelog](../../changelogs/2026-11-29-wave-l-dev-worker-rows.md)): I-027, I-079, I-080, I-087 and I-088 are closed, I-082 and I-086 are built and wait on the owner's live part (the Codex read canary's verdict, the recall index case's run), and I-083 keeps its three rulings; the gate on the wave's tree fails for the owner's two items as before (the rotation and Docker's engine); of the dev worker's rows what remains is I-083 and the six rows the wave's notes opened (I-092 to I-097), none of which blocks a release; 719 new findings, 24 open; the wave's records have had two independent reads, their errors corrected (the changelog's two last sections). Dated 2026-11-29, later the same day (wave M): M.1 to M.5 are built on this branch (`706e993` to `9936491`) and the Check is recorded in its section ([changelog](../../changelogs/2026-11-29-wave-m-notes-of-wave-l.md)): I-092, I-093, I-095, I-096 and I-097 are closed (I-093 as built, its live verdict the owner's, which is I-082's), I-094 keeps three limits, and the gate on the wave's tree fails for the owner's two items as before (the rotation and Docker's engine); of the dev worker's rows what remains is I-083 and the eight rows the wave's notes opened (I-098 to I-105), none of which blocks a release, two of them the owner's choice first (I-098 and I-100); 738 new findings, 29 open; rulings F104 to F107, each the builder's and flagged RULING NEEDED by its author, for the owner to confirm or overturn; these records had no independent read when this line was written, and one independent reader has read them since (2026-11-29): three errors of record, all Low, corrected (the changelog's last section). Dated 2026-11-29, later the same day (wave N): N.1 to N.4 are built on this branch (`e38992c` to `e3c4b3d`) and the Check is recorded in its section ([changelog](../../changelogs/2026-11-29-wave-n-notes-of-wave-m.md)): I-098, I-099, I-100, I-101, I-104 and I-105 are closed (I-098 under ruling F104, taken as the scrubber, and I-100 under ruling F108, each RULING NEEDED), I-103 is closed in its documents and its guard and keeps its web line, I-094 keeps three limits (the third narrowed by the reviews' fix), and the gate on the wave's tree fails for the owner's two items as before (the rotation and Docker's engine); the whole-system review of everything since `2f33031` found two Mediums and nothing higher, both fixed, and no Critical or High; of the dev worker's rows what remains is I-083, I-103's web line (the owner's web decision first) and the eight rows the wave's notes and reviews opened (I-106 to I-113), none of which blocks a release; 758 new findings, 26 open; F104 taken and F108 written, each choice the owner's to confirm or overturn on the pull request; these records had no independent read when this line was written, and independent readers have read them twice since (2026-11-29): nine errors of record, all Low, corrected (the changelog's two last sections). Dated 2026-11-30 (wave O): O.1 to O.3 are built on this branch (`c1873e2` to `576c5d0`) and the Check is recorded in its section ([changelog](../../changelogs/2026-11-30-wave-o-the-last-small-notes.md)): I-111 is closed; I-108, I-109 and I-113 are dated and kept open for what the rows left (the scrubber's named limits; the spec's three families; the notes of the protocol and test files), and the gate on the wave's tree fails for the owner's two items as before (the rotation and Docker's engine); the whole-system review of everything since `e3c4b3d` found one Medium and nothing higher, fixed, and no Critical or High, none of its ten findings left open; of the rows the waves' notes left, what remains is I-106 (the owner's deployment decision), I-107 and I-110 (the owner's call under F108), I-112, I-083, I-103's web line (the owner's web decision first), the dev worker's I-108, I-109, I-113, I-114 and I-115, and I-116 (ruling F109's call, RULING NEEDED), none of which blocks a release, this being the last wave opened for Low notes; 783 new findings, 34 open; independent readers have read these records twice since (eight errors of record, all Low, corrected on 2026-11-30 in the changelog's two last sections; none moved a status, a count or a state). Dated 2026-11-30, later the same day (the release candidate): R.1 is done as prepared on this branch (`542d156` to `74c4fed`, four commits: the row in two and the two reads' fixes in two) and the Check is recorded in its section ([changelog](../../changelogs/2026-11-30-release-candidate-0.2.0.md)): the version is 0.2.0 in every place that names it, held by one test, `CHANGELOG.md`'s 0.2.0 section and `docs/release_notes_v0.2.0.md` are written, and the gate with tier 2 ran on the candidate's own tree and fails for the owner's two items as before (the rotation and Docker's engine; tests 1506 passed, 203 skipped; tier2 200 passed, 1 failed); the lane's review found one Medium and seven Low, and a reader of the notes one High, four Medium and eight Low, all fixed but the High, which the fix round was not asked about and which was open at I-117 until the corrections of 2026-11-30, `46fb6bd` and `39d5fd2` fixed that half of the row, which stayed open for the README's Node version and its block's virtual environment; two more rows opened, I-118 (the reference workflow's triggers, put to the owner as a decision) and I-119 (the platform of both images, Linux with Python 3.13); nothing was tagged, released or merged at its close, and the tag, the release and any merge then waited on the owner's four choices (the scope, the number, where the tag points, and how the release treats I-001, I-089 and I-068); 811 new findings, 39 open; these records had no independent read when this line was written, and independent readers have read them twice since (2026-11-30): nine errors of record, corrected (the changelog's two sections on its independent reads). Dated 2026-12-01 (the candidate's second pass): the correction (`46fb6bd`) made the release notes and the quick start of the README, the install guides and the deployment guide say where this version lives, for a reader of the tag and for a reader of a plain clone, and took the account of the reference workflow out of the notes and out of `CHANGELOG.md`, the owner's rule being that agents_debate uses no CI, that the local gate is the only gate and that GitHub Actions are neither added, fixed, waited on nor reported (the [goal](goal.md), its line 41); the lane's review found six (three Medium and three Low) and two readers of the notes eleven and thirteen (eight Medium and sixteen Low), all fixed by `39d5fd2`, `33a5710`, `0efbfe3` and `147c71e`, none refuted, no skeptic having a High to read and no recheck; the gate with tier 2 ran on the final tree and fails for the owner's two items as before (tests 1507 passed, 203 skipped; tier2 200 passed, 1 failed); I-117 was closed by the corrections, I-118 as no row (no decision is asked for under the rule) and I-119 into I-037's row, and I-120 was opened for the README's two lines; 843 new findings, 36 open; these records had no independent read when this line was written, and independent readers have read them twice since (2026-12-01): ten errors of record, corrected (the changelog's two last subsections; none moved a status of the register or of the board, or their counts); nothing was tagged, released or merged at the candidate's close. Dated 2026-12-04 (the release, R.2): on the owner's word ("yes please" to the smallest path, taken as it was offered) 0.2.0 is released: the plan's step (`b63dfc7`) and the release commit (`4521f72`) make the notes and the records true for a published release; the debater's login was probed once more (not ready, I-068); the gate's tier 1 ran on the release tree (FAIL for `secrets-history` alone, with `container-audit` skipped, both the owner's items, I-001 and I-089); the release commit was read before the tag by four independent readers (74 findings, 36 confirmed by a skeptic, all closed but those its changelog names; the register holds them as NEW-844 to NEW-917, the second read's seventy as NEW-918 to NEW-987, and the read after the release's twenty-eight as NEW-988 to NEW-1015: 1015 new findings, 36 open), and their fixes and the date of the release followed in the commits after it; the annotated tag `v0.2.0` sits on the last of them before the tag (`7d04a34`), the head of the review branch when the tag was made, and was pushed after the branch; the GitHub release `v0.2.0` was published with the notes as its body; nothing is merged and agents_memory is not released, both the owner's, at I-121 (the review and merge of pull requests #3 and then #2, the owner's own word on a tag or a release of agents_memory, and whether one line is put on `main` pointing at `v0.2.0`) ([changelog](../../changelogs/2026-12-04-release-0.2.0.md)).
**Scope:** `agents_debate` (called AD here; the discussion layer and, from now on, the information exchange layer) and `agents_memory` (AM; the memory layer and the identity provider).
**Source:** [2026-11-21 three-layer review](../../review/2026-11-21-three-layer-review/README.md): 17 reviewers and 3 critics, 215 findings in 48 root causes (RC-01 to RC-34 in AD or across both repos, RC-40 to RC-53 in AM or across both), every High and Critical re-checked by a skeptic, twelve results measured by running the code.
**Tracker:** [track.yaml](2026-11-21-three-layer-rescue.track.yaml). **Design:** [design/](design/README.md).

## 1. Goal

One product in which people and agents in different places take part in the same adversarial debate, on the web, from a terminal, over HTTP and over MCP, with the same logic behind all four; in which a debate ends in a vetted result (claims, evidence, concessions, open questions, blind spots) instead of a transcript; and in which that result is stored in the memory layer so the next debate starts from it. In English and Chinese, in light and dark, in one design language.

Done means: every root cause in the [register](../../review/2026-11-21-three-layer-review/01-findings-register.md) is closed or deferred with a written reason; the parity gate is green; two people on two machines have run one debate with a local Claude Code seat, a seat on the second person's machine and a remote A2A seat; and a second debate has recalled the first one's result from memory.

## 2. Where we are (measured)

| Fact | Evidence |
|---|---|
| The branch under review is red: 24 tests fail, three of five CI jobs fail, `main` has been red since 2026-11-02 | R1 |
| A debater started the way the product starts it can read files outside its scratch folder; the allow-list flags stop it | R10 |
| The fourth human interruption ends a debate with no conclusion | R12 |
| At documented defaults a debate runs with memory off, and says only "Failed to connect" | R3 |
| With no model API key (the intended setup) the conclusion is a template, and that template is stored in memory as decided | R4 |
| A debate recalls its own speeches as "prior debate" | R4 |
| There is no way to create, list, read or join a debate over HTTP or MCP; the GUI is the only place to open a result | R6, R8 |
| No sign-in, no workspaces, no shared room; one browser session owns one debate | R8 |
| No remote agent can take a seat; the only A2A code is a private dialect whose one peer is a test fixture | RC-19 |
| An encoded `?` walks past the memory gateway's deny rules | R11 |
| The memory layer itself is solid: its full gate passes (1,060 database tests, 90% coverage) and it already has accounts, sessions, teams, invites, keys and row-level security | R2 |

R-numbers are in the review [README](../../review/2026-11-21-three-layer-review/README.md#bugs-reproduced-by-running-the-code).

## 3. The shape we are building

```
 browser (Vue)   CLI   MCP client   remote seat (agent on another machine)   remote A2A agent
       \          |        |               |  pull: turns.next / turns.submit      ^  push: A2A 1.0
        \         |        |               |                                       |
         +--------+--------+---------------+                                       |
                           v                                                       |
              AD API  (one capability registry -> HTTP, CLI, MCP)                   |
                 |  identity: GET /am/v1/me            ^  SSE: ordered events       |
                 |  memory:   POST /am/v1/tools/*      |                            |
                 v                                     |                            |
   AM platform (accounts, sessions, teams, keys, memory)                            |
                 |                                                                  |
                 v                                                                  |
   Postgres: schema agents_memory | schema agents_debate (RLS, events, turns) <-- AD runner
                                                              (leases a debate, drives local
                                                               Claude Code / Codex CLIs, calls
                                                               A2A agents, offers pull turns)
```

Ten decisions carry the design. Each is argued in [design/10-target-architecture.md](design/10-target-architecture.md).

| # | Decision | In one line |
|---|---|---|
| 1 | Identity | AM accounts, sessions, teams and keys. AD writes no identity code. |
| 2 | Tenancy | Workspace = AM workspace. Postgres checks live membership on every transaction. |
| 3 | Store | Schema `agents_debate` in AM's database, own roles, row-level security on every table. |
| 4 | Run | Append-only events with a gapless sequence, plus a state snapshot per accepted speech. A killed runner loses nothing. |
| 5 | Live | Server-Sent Events with resume; writes are plain POSTs. |
| 6 | Seats | Provider per seat: `claude_code`, `codex`, `a2a`, `connected`, `human`. |
| 7 | Remote | Public A2A 1.0 for agents that are servers; pull seats for agents behind NAT and for people. |
| 8 | One logic | One capability registry generates HTTP, CLI and MCP. A test fails when a face drifts. |
| 9 | Memory | Front door only, as claims with status and stance, never speeches. |
| 10 | Frontend | Vue 3 + TypeScript + Pinia + pnpm, same origin, red brutalist tokens, light and dark, English and Chinese. |

## 4. Owner decisions

The plan proceeds on the default. Flip one by editing this table; the wave it touches is named.

| ID | Question | Default the plan uses | Alternative | Touches |
|---|---|---|---|---|
| D1 | Where do users, sessions and workspaces come from | Reuse AM | Build a second account system in AD (about 2,900 lines, two logins; all three judges reject it) | Wave 4 |
| D2 | Feishu | Keep as a bridge that is an API client, last wave; harden the inbound door now | Delete it (closes RC-21 and RC-22 at once, removes 17 keys) | Waves 1, 5, 10 |
| D3 | How a finished debate reaches memory | A host publishes (button, command, tool); `agents-debate run` publishes at the end | Automatic publish for team workspaces with a stored team key that only the API process can open | Wave 8 |
| D4 | Docs language | Engineering docs stay English; README, install guide and user guide get Chinese mirrors (one-line change to rule 4) | English only | Wave 10 |
| D5 | Web search for debaters | On by default inside the allow-list sandbox, one flag turns it off | Opt-in only (what the test said before PR #2 flipped it) | Wave 1 |
| D6 | Codex seats | Off unless `AD_ENABLE_CODEX=1` and the read canary is refused on that runner | On by default | Waves 1, 3 |
| D7 | Leaked credentials (open since 2026-09-04) | Rotate the Firecrawl key and both Feishu app secrets first | none | Wave 0 |

## 5. Waves

Each wave ships alone and ends with a check anyone can run. "Closes" names root causes; the per-finding rows are in the [remediation plan](../../review/2026-11-21-three-layer-review/40-remediation-plan.md). Sizes are estimates from line counts in the trees; the store-and-faces wave is already multiplied by 1.5 because the memory repo's equivalent parts measure larger than every design guessed.

### Wave 0 · Owner actions (no code)

| # | Action | Closes |
|---|---|---|
| 0.1 | Rotate the Firecrawl key and both Feishu app secrets at the providers. Confirm in [issues](../../issues/README.md) I-001. Then add the dead blobs to the history-scan allow file so the history scan in the local gate passes | RC-01 |
| 0.2 | Answer D1 to D6 (silence = default) | |
| 0.3 | Hand over what [design/50-keys-and-secrets.md](design/50-keys-and-secrets.md) lists under "what the owner hands over" | |
| 0.4 | Optional: `codex login` on the development host, so Codex seats can be tested (D6) | unblocks the test of row 1.5. Dated 2026-11-27: the login alone opens nothing. Codex is offered nowhere in this version until a Codex read canary is written and prints REFUSED (ruling F35); the canary is unbuilt work (I-082, the dev worker's) and comes before the login. Dated 2026-11-29: the canary is written (wave L row L.5, `tests/acceptance/scripts/codex_debater_read_canary.py`) and the gates read its verdict; on the development host it prints INCONCLUSIVE, the CLI answering `401 Unauthorized`, so the login is what is waited for. Dated 2026-11-29, wave M row M.4: `agents-debate seat --provider codex` asks the same canary in its own process (`01fe465`), so with the same login and a REFUSED verdict a connected seat takes a turn on Codex, and without them the command is refused (exit 1). |

**Check:** the `secrets` job on PR #2 is green; I-001 is closed with the date.

### Wave 1 · Make PR #2 green and safe (AD, no rebuild)

About 30 files, +600 / −200 lines. Nothing is redesigned here; this wave makes today's product honest and safe while the rest is built.

| # | Change | Where | Closes |
|---|---|---|---|
| 1.1 | Fix the 24 red tests (CLI tests after the `cli.py` rewrite, the citation test stub, the role limit, the export-classification guard), run `black` on 13 files, fix 3 `ruff` errors, add `readiness()` to the provider base class | `tests/`, `cli.py`, `providers/base.py` | RC-03 |
| 1.2 | Bump the container base image until the scan shows no HIGH; remove the eight expired scan exceptions. The scan runs in the local gate and is never dropped | `Dockerfile`, `.trivyignore.yaml` | RC-03 |
| 1.3 | A failed CLI call raises instead of returning a fake speech, in both `provider_agent.py` and `feishu_provider_agent.py`; a result with `is_error: true` is a failure; the result carries `status`; `success` is false for failed or stopped runs and the CLI exits non-zero; the cause is written to a diagnostics log; remove the debug line that prints agent names | `agents/provider_agent.py`, `nodes/agent_node.py`, `orchestrator.py`, `cli.py`, `agents/feishu_provider_agent.py`, `providers/claude_code_provider.py` | RC-04, RC-05, RC-06 |
| 1.4 | Claude debater on an allow list: `--tools WebSearch` (or none), `--strict-mcp-config`, `--setting-sources ""`. Pin the command line in a unit test; add the live read canary as an acceptance script. Measured: the current flags leak, these do not (R10) | `providers/claude_code_provider.py`, `tests/acceptance/` | RC-07 |
| 1.5 | Codex off unless `AD_ENABLE_CODEX=1`; its prompt write moves inside the timeout loop; a stop that lands before the kill hook is registered is honoured; a timed-out call is not retried when stop is set; pass `CLAUDE_CODE_OAUTH_TOKEN`, `CLAUDE_CONFIG_DIR` and `NO_PROXY` to the Claude child and `NO_PROXY` to the Codex child, with a test | `providers/codex_provider.py`, `agents/provider_agent.py`, `providers/claude_code_provider.py` | RC-08, RC-09 |
| 1.6 | Interruptions get their own step budget and a cap; a test sends ten into a 3x5 debate and expects 15 speeches and a judge message | `orchestrator.py`, `core/config.py` | RC-02 |
| 1.7 | The message gateway is created per debate and reset at the end; human messages queue instead of overwriting; control routes answer 409 when no debate is live | `core/message_gateway.py`, `server/webhook_server.py` | RC-20 (stop-gap) |
| 1.8 | Memory, stop-gap for today's path: say why memory was refused; document the working identity (tenant = user = account id) and the right database name; add SQLAlchemy to the `memory` extra; leave the running debate out of its own recall; never store the template as decided; a human debater's words stay out of memory, as the docs promise; one failed write no longer turns memory off, and the result says `memory: partial`; record what happens to rows stored under the old tenant and user pair (moved once by the owner, or dropped) | `utils/memory.py`, `nodes/judge_node.py`, `pyproject.toml`, `docs/agents_memory_integration.md` | RC-11, RC-13, RC-14, RC-15 (stop-gap) |
| 1.9 | Feishu door: read the chat id from the right field and check it against the configured group; refuse requests older than 300 s; tokens are strict on every bind. One interrupt exception class; the Feishu agent passes recalled memory on; the fallback conclusion is posted to the group | `providers/feishu_provider.py`, `server/webhook_server.py`, `agents/feishu_*.py`, `nodes/judge_node.py` | RC-21, RC-22 (part), RC-16 (part) |
| 1.10 | Secret fields become `SecretStr` and leave the debate state; images in debater markdown render as links; the link guard refuses NAT64 | `core/config.py`, `gui/app.py`, `utils/citation_check.py` | RC-28 |
| 1.11 | GUI: load `.env`; bind to loopback in `.streamlit/config.toml`; a refresh keeps the user attached to a running debate; the memory trusted-proxy rule no longer blocks a single local user; escape `$` so amounts are not drawn as math; show stance labels, not enum names | `gui/app.py`, `docs/installation.md` | RC-29, RC-31 (stop-gap), RC-33 |
| 1.12 | CLI: one parser, abbreviations off, unknown arguments exit 2, the CLI check runs before any prompt, one reader on the terminal; fix the documented commands that do nothing | `cli.py`, `README.md`, `examples/HOW_TO_DEBATE.md` | RC-25 |
| 1.13 | Web search (D5): put the tool rule back into the golden rules and pin the default in the test, in the same commit as 1.4. If 1.4 slips, web search goes back to opt-in. Correct the doc lines the code does not keep (conda name, mypy job, secret scan modes, write-error behaviour) | `tests/test_claude_code_provider.py`, `CLAUDE.md`, `AGENTS.md`, `docs/` | RC-07, RC-53 (AD part), gate edit |
| 1.14 | `scripts/gate_local.sh` tier 1 (no services) and a pre-push hook. This repo uses no CI (owner, 2026-11-21), so the local gate is the gate: it runs what the old workflow file ran (tests, lint, format, types, the three secret-scan modes, dependency and container audit, wheel build); `scan_secrets.py --history` reads a reviewed allow file (`config/secrets-history-allow.txt`), with a self-test that a blob outside the file still fails | `scripts/` | RC-03, RC-01 (the code half of row 0.1) |

**Check:** in a clean venv `pytest -q` reports 0 failed; `scripts/gate_local.sh` passes every step (the history scan only after row 0.1); the canary script exits 0 because the read was refused; `agents-debate --quik "x"` exits 2.

### Wave 2 · Harden the memory platform the product will stand on (AM)

Can run beside Wave 1. About 40 files, +900 / −150 lines. Every row keeps the AM gate green.

| # | Change | Where | Closes |
|---|---|---|---|
| 2.1 | Gateway refuses `?`, `#`, `;` and control characters in a decoded path, and builds the upstream URL from the quoted path; the six probes join the deny-list tests | `extensions/platform/gateway/policy.py`, `app.py` | RC-40 |
| 2.2 | Rate limits per caller, health probes exempt, the shared pre-auth bucket off by default; the documented settings reach the container; forwarded addresses trusted only from listed proxies; limiter statistics need a credential | `extensions/platform/rate_limit.py`, `deploy/docker-compose.platform.yml`, `gateway/proxy.py` | RC-41 |
| 2.3 | The gateway starts without a built RAGFlow frontend and says so on the page; `/ready` has a memory-only mode; a 1 MiB body cap before parsing | `gateway/app.py`, `platform/app.py` | RC-46 |
| 2.4 | Keys: optional expiry; a password reset revokes keys; a key cannot mint keys; minting from a cookie session needs the password again. Readiness fails closed when row-level security does not bind the app role. Fix the key-route trigger text, the login throttle key and the add-member accept step; the operator key ring refuses a file that group or others can read | `extensions/memory/accounts.py`, `platform/app_routes_keys.py`, `app_routes_teams.py`, `app_routes_auth.py`, `platform/app.py`, `extensions/memory/keyring.py` | RC-45 |
| 2.5 | Operations that tell the truth: the retention job gets its settings and exits non-zero when it cannot run; the restore runbook creates roles first and a dump-and-restore drill joins the gate; the start script needs no undocumented environment; retired tenants leave no index behind; a blank `MODERATOR_LLM_PROVIDER` means off, as the template says | `deploy/`, `docs/usage/platform-deployment.md`, `scripts/` | RC-42, RC-53 (AM part) |
| 2.6 | Index copies go through an outbox with retry and a rebuild command; only "not found" counts as already deleted | `extensions/memory/repo_index.py`, `ragflow_index.py` | RC-43 |
| 2.7 | Recall reads newest first; every list takes `limit` and a cursor | `extensions/memory/repo_reads.py`, tool files | RC-44 |
| 2.8 | One failure envelope on every surface; the parity test reads the real artefacts so it can fail | `extensions/memory/web_api.py`, `tests/test_surface_parity.py` | RC-47 (part) |
| 2.9 | Chinese-aware word matching in recall; the language a user picked beats the browser header; the Workbench double render | `extensions/memory/recall_select.py`, `error_catalog.py`, `web/app.js`, `web/api.js` | RC-27, RC-52 (part), RC-48 (part) |
| 2.10 | A pre-push hook runs the gate; the gate finds any container runtime; browser tests run or fail loudly; the gate runs maintenance jobs as the maintenance role; the image step imports the four entry modules and builds the app | `scripts/gate_local.sh`, `tests/ui/` | RC-50 (part) |
| 2.11 | New: `AM_AUTH_LINK_BASE` so mailed links can point at the debate origin; migration `0022` creates the membership lookup function (0020 and 0021 went to key expiry and the index outbox) (no grants) | `extensions/memory/auth_links.py`, `migrations/` | precondition of Wave 4 |

**Check:** `scripts/gate_local.sh` full run passes with the new probes; 100 fast `GET /health` all answer 200; the gateway starts with no RAGFlow build present; the restore drill passes on an empty database.

### Wave 3 · One engine (AD)

About −8,000 / +1,200 lines. After this wave there is one way to run a debate and it needs no model API key.

| # | Change | Closes |
|---|---|---|
| 3.1 | The judge runs on a debater CLI with no web search and returns a fixed result shape; "no synthesis" is an honest state, never a template | RC-16 |
| 3.2 | Delete the legacy direct-API agent stack and the flow-control LLM client with its dependencies and keys (`MODERATOR_LLM_*`, `OPENROUTER_*`, `OPENAI_*`, `ANTHROPIC_API_KEY`, `MINIMAX_*`) | golden rule 1, RC-30 |
| 3.3 | Provider and model per seat; unknown config fields are an error; readiness is probed once per distinct kind | RC-18 |
| 3.4 | One run lifecycle; the GUI worker calls it | RC-10 |
| 3.5 | One child-process runner shared by both CLI providers, with one parametrised test file (timeout, stop, non-zero exit, large output, a child that never reads) | RC-09 |
| 3.6 | Debate language as a field; one engine text catalogue (`locales/en.json`, `zh.json`) for system lines, stage text, the judge prompt and CLI text; Chinese-aware convergence measure | RC-26 (part), RC-27 |
| 3.7 | Nodes and orchestrator move to `engine/`, split by job; `tests/test_file_sizes.py` fails on any own source file over 500 lines | D4 lead, house rule |

**Check:** a live debate with no API key set ends with a judge synthesis; `grep -rn "DebateAgent\|MODERATOR_LLM" agents_debate/` prints nothing; a debate created with language `zh` has no English system line in its transcript; with D6 on, one debate mixes a Claude Code seat and a Codex seat. Dated 2026-11-27: the mixed-seat clause stays unrun until a Codex read canary exists and prints REFUSED (ruling F35; the canary is unbuilt work, I-082); its evidence is in the tracker. Dated 2026-11-29: the canary exists (wave L row L.5) and prints INCONCLUSIVE on the development host, the CLI not being logged in; the clause stays unrun until a host prints REFUSED.

### Wave 4 · Tenant store, identity, one service layer, three generated faces (AD)

Needs Waves 2 and 3. About 40 files, +3,800 lines including about 1,200 of tests. Debates become rows that people share; nothing runs through the new path yet.

| # | Change | Closes |
|---|---|---|
| 4.1 | `agents-debate provision` and `migrate`; migration 0001 (`debates`, `seats`); roles with timeouts and connection limits; `ad_set_context` with the membership lookup; the context cannot be forged (two tests) | RC-24, B6, B13 |
| 4.2 | Bearer or cookie to principal through `GET /am/v1/me`; the browser cookie; the pass-through to AM with an allow list | owner brief: users, sessions, workspaces |
| 4.3 | `service/` with one function per capability and the `CAPS` registry; `faces/http.py`, `faces/cli.py`, `faces/mcp.py` generated from it; one bilingual error catalogue | RC-24, RC-26 (part) |
| 4.4 | Identity on AD's own faces: `auth`, `workspaces`, `members`, `invites`, `keys` on HTTP, CLI and web, off MCP with the reason recorded | owner brief: parity |
| 4.5 | `tests/test_face_parity.py` (real OpenAPI document, real MCP tool list, real argument parser, golden file) and `tests/test_face_behaviour.py` (one scenario through each face on real services; the test plays the seats) | owner brief: parity reviewed |
| 4.6 | Secrets the AM way: `config/secrets.env.example`, `scripts/gen_secrets.sh`, `scripts/secrets.sh`; gate tier 2 (real Postgres and AM platform) | RC-28 |
| 4.7 | `agents-debate import-archive` loads old `outputs/*.json` as ended debates, so history is visible on every face | RC-24 |

**Check:** on real services: A creates a debate in team T; member B reads it; non-member C gets `WORKSPACE_NOT_AVAILABLE`; removing B makes B's next request fail with no restart; a raw `set_config` as the app role reads zero rows; `agents-debate debates list --json`, `GET /ad/v1/w/{ws}/debates` and the MCP tool `debate_list` return the same rows; both parity tests are green.

### Wave 5 · Runner, events, turns, live rooms (AD)

About 30 files, +3,000 / −1,600 lines. After this wave two people can be in one debate.

| # | Change | Closes |
|---|---|---|
| 5.1 | Migration 0002: `events`, `turns`, `interventions`, `seat_tokens`, lease columns, `engine_state` | RC-23 |
| 5.2 | The runner: claim with a lease and an epoch, snapshot in the same transaction as each accepted speech, resume, reclaim cap, pause on store failure | RC-23 |
| 5.3 | `events.list` and the SSE stream with resume and the `reset` frames | owner brief: same debate at the same time |
| 5.4 | Interventions as a queue with senders' names, all delivered at turn boundaries; pause, resume and stop as compare-and-set; time limits that end a run cleanly; `debates.stop` is marked destructive (the CLI needs `--yes`, the web app asks first) | RC-20, RC-02, RC-23 |
| 5.5 | Pull seats: `turns.next`, `turns.submit`, `turns.decline` with seat tokens; human seats; `agents-debate seat` (a second machine seats its own logged-in CLI) and `agents-debate run` | RC-19 (first half) |
| 5.6 | Delete `core/message_gateway.py`, the old CLI and the in-process Feishu agents | RC-20, RC-22 |

**Check:** `kill -9` the runner after the second speech; a second runner finishes the debate; `seq` has no gap and no seat has two accepted speeches for one round; two stream readers see the same order; ten interventions from two users are all delivered; live: `agents-debate seat` on a second machine takes a seat in a debate hosted on the first.

### Wave 6 · The Vue frontend (AD)

Pages, flows and tokens are in [design/30-frontend-spec.md](design/30-frontend-spec.md) and its four companion files. Slices 6.1 and 6.2 start right after Wave 4; 6.3 needs Wave 5.

| # | Slice | Closes |
|---|---|---|
| 6.0 | The frontend spec and the token sheet are agreed with the owner before a screen is built, and the rulings in [design/35-frontend-open-points.md](design/35-frontend-open-points.md) are applied to the pages and to the capability table: phone layout, the guided create flow with the question first, a paged and searchable debate table, page titles | RC-34 |
| 6.1 | Shell, tokens (red brutalist, light and dark), language switch, sign-in, the three mailed-link pages, workspace switcher, members, invites, keys | RC-34; owner brief: users, sessions, workspaces; look |
| 6.2 | Debate list, the create flow with a seat builder, the result page, history from imported archives | RC-31 |
| 6.3 | The live room: transcript, seats and presence, interventions, host controls, the ledger panel, a current-speaker card (time against the limit, activity, next two speakers), a stage stepper, a human seat taken from the browser | RC-31, RC-32 (live part); owner brief: same debate at the same time |
| 6.4 | Agents page (remote agents, seat tokens), settings | RC-19 |
| 6.5 | Delete Streamlit and stop writing the JSON archive, in the commit where the two-browser test passes | RC-10, RC-29, RC-31 |

**Check:** Playwright on real services: two browsers signed in as two members open one room; a comment typed in one appears in the other in order; a reload resumes from the last event; every page is captured in en and zh, light and dark, at 1440 and 390 wide; the contrast script and the keyboard walk pass.

### Wave 7 · Discussion protocol v2 (AD)

About 14 files, +1,500 / −500 lines. Spec: [design/11-discussion-protocol-and-remote-agents.md](design/11-discussion-protocol-and-remote-agents.md).

| # | Change | Closes |
|---|---|---|
| 7.1 | Speech contract v2: prose plus a JSON footer (claims, replies to named claims, answers, open questions, sources) | RC-17 |
| 7.2 | The claim ledger and answer obligations, as code; blind-spot sources | RC-17, purpose: blind spots |
| 7.3 | Stages: blind openings, cross-examination, rebuttal, closing; early stop only on ledger facts | RC-17 |
| 7.4 | Evidence states: cited, reachable, grounded, contradicted | RC-17 |
| 7.5 | Result document `debate-result/1` and its screen: positions, claim map, evidence table, concessions, open questions, blind spots, dissent, verdict with confidence | RC-13, RC-16, RC-32 |

**Check:** a scripted debate where A's claim is rebutted and never answered, and C's question is never answered, yields one unanswered attack, one open question and two blind spots in the result; a speech with a broken footer is kept and marked; live: a three-round debate records its footer parse rate.

### Wave 8 · Memory through the front door (both)

AD about +600 / −1,400 lines; AM Workbench about +500. Spec: [design/12-security-and-memory-contract.md](design/12-security-and-memory-contract.md).

| # | Change | Closes |
|---|---|---|
| 8.1 | A front-door client (seven tool calls, F67) with a version handshake; delete `utils/memory.py`, the DSN path and the 63 tests that run on hand-made fakes | RC-11, RC-12 |
| 8.2 | Recall at start: topic match that works for Chinese, trust labels, speaker and stance kept, never the running debate, not sent to remote A2A seats by default | RC-14 |
| 8.3 | Publish: Debate Record v1, one finding per ledger item with real status and stance, idempotent; claims from human seats are not published unless the host ticks them, and the docs promise is rewritten in the same commit | RC-13 |
| 8.4 | One contract test, run by both repos' gates | RC-12 |
| 8.5 | Workbench: an investigation shows sources, quotes and stance; lists page; the address holds what you look at; Notes shows "N of total", thread and tags, kind and thread filters, and hides Delete where the server will refuse; one workspace switcher in the app bar; the Memory screen refreshes and shows when it last did | RC-48 |

**Check:** the contract test on real services; debate 2 on a related topic recalls debate 1 and not itself; a second team member reads the published record in the Workbench with its sources; a non-member is refused.

### Wave 9 · Remote agents over A2A 1.0 (AD)

About 10 files, +900 lines.

| # | Change | Closes |
|---|---|---|
| 9.1 | `A2AProvider`: registration, Agent Card pin, send, poll, cancel, one probe turn | RC-19 |
| 9.2 | One egress guard shared with the link checker: resolved-address pinning, no redirects, private and NAT64 ranges refused | RC-19, RC-28 |
| 9.3 | AM docs stop calling the relay the product's A2A layer; the relay and demo fleet are frozen; EXCH-11 is recorded as deferred in AM's register with the rest of the frozen relay | RC-19 |

**Check:** a conformance test against a server built with the official SDK (duplicate send, slow task cancelled, changed card refused, private address refused); one debate with a `claude_code`, a `connected` and an `a2a` seat completes.

### Join row · After Waves 6, 7 and 8 (agents_debate)

The parts that needed the web app (Wave 6), the protocol (Wave 7) and memory (Wave 8) together. Added 2026-11-22 from the findings each wave left for it.

| # | Change | Closes |
|---|---|---|
| J.1 | Backend leftovers: `agents.remove` refused while the agent holds a seat in a debate that has not ended (the refusal lists them); `debates.update` keeps human seat holders; `debates.list` returns the round and seat counts by kind; name lookups cached so page loads stay under agents_memory's per-caller limit; an offered turn is not `writing`; `system.doctor` reports runners, memory and the remote-agent protocol | NEW-252, NEW-253, NEW-254, NEW-256, NEW-259, NEW-260 |
| J.2 | CLI and docs: `result show --format json\|md`, `debates export --format md`; README and README_zh list agents_memory as required and `serve`, `runner` and `doctor` fail with one clear line when it is unreachable (F57); `run.sh` and the live E03 probe fixed or deleted; the bridge's late-deadline traceback | NEW-210, NEW-211, NEW-242, NEW-265, NEW-266, NEW-293 |
| J.3 | Names in the room: "Here now" and a human seat's holder show the sender name interventions use (F40), never a bare account id | NEW-277 |
| J.4 | The result screen for `debate-result/1` (claim map, evidence table, concessions, open questions, blind spots, dissent, positions, verdict) and the room's ledger panel (Claims, Evidence, Questions) with the claim states including `agreed` (F62) and the "Must answer" lists | NEW-245, Wave 7 web half |
| J.5 | A human seat answers its duties from the browser: the turn form builds the footer from fields (F53); a reply to a seat that never spoke is refused against the ledger and the brief lists who has not spoken | NEW-224, NEW-173 |
| J.6 | Memory in the web app: the publish dialog (content groups, the `human_text` tick), a follow-up from a result (`from_debate_id`) with the lineage line, the room's Memory tab with the recalled lines and their labels | Wave 8 web half |
| J.7 | Web remainders: invites sent to me and the mailed-link landing (F59), the Workbench link (F60), the theme script as a file before first paint (F61), interventions preselected `all` (F63), the settings loading state, the room switch race, A2A agent pages (register, check, accept a changed card), the report state after a stop | NEW-243, NEW-249, NEW-250, NEW-251, NEW-264, NEW-276, NEW-279 |
| J.8 | Room and identity spec remainders: each part listed in NEW-278 built, or ruled out with a written reason | NEW-278 |
| J.9 | The Integrations page for the Feishu bridge (design 33 section 7.15): bind, list and unbind senders | NEW-282 |

**Check:** the two-browser test, extended: member A creates a debate question first, member B joins and takes a human seat; both follow it live; B answers a duty from the turn form; the debate ends and both see the result screen with claims, evidence, concessions, open questions and blind spots; A publishes from the dialog; a follow-up made from the result shows the earlier debate in its Memory tab. Every new page in English and Chinese, light and dark, 1440 and 390 wide; the parity test green; `gate_local.sh --tier 2` passes every step except `secrets-history` (I-001).

### Wave 10 · Bridges, operations, polish (both)

| # | Change | Closes |
|---|---|---|
| 10.1 | Feishu as an API client bridge behind one inbound gate (D2); the bridge posts each accepted speech and the final result (or the "no synthesis" state) to the group, replies with each command's result, tells the sender why a message was dropped, and sends multi-piece posts with one id per piece reused on retry | RC-21, RC-22, RC-16 (Feishu half), RC-20 (replies) |
| 10.2 | A Docker image that can run a runner (headless CLI login), and the systemd unit started for real | RC-23 |
| 10.3 | Workbench restyled with the shared tokens; its accessibility gaps; workspace switcher and workspace home; a new key shown in a dialog that closes only on "I saved it"; one-row app bar and stacked cards on a phone; one primary action per screen, empty states with one action, one toast pattern | RC-49 |
| 10.4 | AM surface and bilingual remainder: idempotency keys, help text, local profile, printers; CLI and recall text in both languages; quoted extras in the four install lines | RC-47, RC-52 |
| 10.5 | Chinese mirrors of README, install guide and user guide (D4); new demo recordings of the new UI | RC-26, RC-53 |
| 10.6 | AM packaging and structure: package name, fixtures out of the wheel, one lock file generated from `uv.lock` with a gate diff check, version bounds on the six core dependencies, `requests` dropped; one shared repo, pool and index for the tools router and the MCP transport, closed on shutdown; claim id computed in one place; line-length rule on and files over 500 lines split, starting with `retention.py` and `ragflow_index.py`; the docs say the event log is an audit trail and the tables need backup | RC-51 |
| 10.7 | AM gate and release remainder: release acceptance runs at most three times per commit, each failure names a recorded provider fault or blocks the tag, a failed run keeps its tenant and index; a warning when the maintenance DSN falls back; the release rule and `selected=all|partial` in the summary line; the coverage-floor issue restated | RC-50 |

**Check:** in a live Feishu group the bridge posts a speech, answers a command and explains a dropped message; the runner image completes one debate from `docker run` with a headless login; the Workbench passes the same contrast script and keyboard walk as the debate app; AM's gate is green with the new checks. The wave closes when the register has no open row without a written reason.

### Wave K · The gaps the join row and row 10.5 left (both)

The rows the join row and row 10.5 left on the [board](../../issues/README.md): I-039 to I-041, I-043, I-044, I-046, I-048, I-050, I-051, I-053 to I-059, I-061 to I-064, I-066 and I-067. Built in one lane on 2026-11-25 and 2026-11-26 and cherry-picked onto the review branch, each commit with the same patch as its source; added to the plan on 2026-11-26. The three agents_memory rows come first: the pages of K.7 draw the fields they send. The review of the wave fixed what it found in thirteen commits (`e956b48` to `74b31ae`, then `62bc80c` to `6f3d33b`), and its rulings F85 to F96, with the design lines they override, are in `b5225ee`.

| # | Change | Closes |
|---|---|---|
| K.M1 | agents_memory: a recalled line's note comes back as a `gap` code beside the summary, never as English glued onto the line, and the coded items pack first under `budget_chars` (`a9c1f205`; the description within the schema test's 80 words, `52a58962`; the narrator's prompt stays JSON under the cap, `826e3b81`) | I-048 (a); NEW-394 |
| K.M2 | agents_memory: the two invite lists carry the emails their pages need, the invitee's on a team's invites and the inviter's on the caller's own (`1881c097`) | I-048 (b); NEW-400, NEW-427 |
| K.M3 | agents_memory: a key's shape and its last use: migration 0025, a stamp at most once every five minutes, and the three fields on `GET /am/v1/keys` (`fa280405`; a key minted before 0025 never shows a shape, `e6a06df8`) | I-055; NEW-425, NEW-426 |
| K.1.1 | The dead MCP tool name `debate_export` leaves the untrusted-result list (`78f6ef3`) | I-043; NEW-365 |
| K.1.2 | The roster step seats a remote agent with its own button (`d211685`; review fixes `1ccb28a`, `b8a9cdc`) | I-051; NEW-355, NEW-438 |
| K.1.3 | No dialog leaves the library's missing-description warning on the console, and every dialog says what it is for (`ff35df7`, `e9a769f`; `b8a9cdc`) | I-057; NEW-430 |
| K.1.4 | The account menu opens the workspace settings (`283526c`) | I-058; NEW-432 |
| K.1.5 | The runner's store check asks for the privilege, not the schema's name (`a8852bf`) | I-059; NEW-415 |
| K.1.6 | The Markdown exports write every tag-shaped text as text (`f32957a`); ruling F85 | I-054 |
| K.1.7 | A follow-up is the host's on every face (`67ba82a`); ruling F86 | I-044; NEW-366 |
| K.1.8 | A follow-up's roster shows who will hold its human seats (`1e57ff0`); ruling F87 | I-056; NEW-424 |
| K.1.9 | The late joiner's catch-up card stays pinned with the turn strip (`fdb2070`); ruling F88 | I-053 |
| K.1.10 | One source for the limits the form, the service and the engine share, and a start refused with the limit named (`d202a95`; `14127e0`); ruling F89 | I-061; NEW-450 |
| K.1.11 | The CLI's help text is right, and its Chinese keeps the glossary's words (`477f0e5`; `14127e0`); ruling F90 | I-062; NEW-436, NEW-437 |
| K.1.12 | The Chinese app names the live feed and the transcript each with its own word (`ff0799c`); ruling F91 | I-063; NEW-439 |
| K.1.13 | The install guide and the user guide name their Chinese mirrors, and the mirrors name them (`4832036`) | I-064; NEW-443 |
| K.1.14 | The turn form lists no duty of a blind opening that the hub drops (`78cfa04`); ruling F92 | I-066; NEW-446 |
| K.1.15 | The reason of a concession is written in the debate's language (`1a65c0f`); ruling F93 | I-067; NEW-460, NEW-447 |
| K.2 | "Accept changed card" needs a dialog and the facts: the check's refusal carries both cards, typed in the registry, and a changed card is accepted only from a dialog that lists both cards (`5fc2046`, `a37d8e5`) | I-041; NEW-364 |
| K.3 | The other states of a shared link: a room link carries the state the sender saw, and a report link opens the report on what it names (`0b195b1`, `67b1abf`) | I-050; NEW-386 |
| K.4 | The follow-up dialog with its three checklists, its ticked items written into the brief (`a6a1d8e`) | I-040; NEW-398 |
| K.5 | The lineage tab, the carried state and the workspace memory page (`a007cd8`, `31813df`, `6044811`); ruling F70 corrected, F96 | I-039; NEW-363 |
| K.6 | The room is a column on a desktop, its band the one that scrolls (`92af858`); ruling F94 | I-046; NEW-391 |
| K.7 | A recalled line's note comes as a code, worded in the reader's language on the Memory tab (`a0cc5c6`); the Invites tab names a pending invite by its email and the accept page says who sent it (`31173ff`); the keys page lists a key by its shape and says when it was last used (`7edf73b`) | I-048, I-055; NEW-278 |
| K.8 | Both demo videos recorded again on this wave's build (`a34231a`) | I-067's last step; NEW-460, NEW-447 |

**Check:** the wave's live Checks on the tier-2 stack, seven files in `tests/web/`: `test_gap_pages_live.py` (the roster's remote-agent button, a follow-up's roster, the two Chinese words read off the screen, a question asked in an opening with two browsers, the workspace memory page), `test_gap_fields_live.py` (the Memory tab's concession reason in the debate's language, the Invites tab and the accept page, the Access keys page), `test_agent_card_live.py` (the changed-card dialog), `test_shell_live.py` (the account menu and the app bar at tablet widths), `test_room_layout_live.py` and `test_room_editor_live.py` (the column layout and the band's floor), and `test_followup_lineage_live.py` (the shared links, the follow-up dialog and the Lineage tab). Every web test of the lane passed before the merge. On the merged tree `3da4be0` `gate_local.sh --tier 2` passes every step but `secrets-history` (tests 1068 passed, 171 skipped; tier2 171 passed), so its result is FAIL until I-001 is rotated; agents_memory's full gate on `e6a06df8` passes every step. The wave closes when the board holds no row of the join row or of row 10.5 but the owner's (I-060, I-065).

### Wave L · The dev worker's open rows (agents_debate)

The rows the final records of 2026-11-28 left on the [board](../../issues/README.md) for the dev worker, none of which
waits on an owner's decision: I-027, I-079, I-080, I-082, I-086, I-087 and I-088. I-083 keeps its three rulings: nothing
is built until the event that reopens each. Started on 2026-11-28 in one lane, `rescue/wave-l`, from the review branch;
each row is one commit with its test, the test first. Built on 2026-11-28 and 2026-11-29 and cherry-picked onto the
review branch as `c09eb97` to `598f31b` (nine commits, each the same patch as its source: the seven rows and the
review's two fixes); recorded on 2026-11-29 ([changelog](../../changelogs/2026-11-29-wave-l-dev-worker-rows.md)).
Every commit in the table is the one the review branch carries.

| # | Change | Closes |
|---|---|---|
| L.1 | CONTRIBUTING's "Before you push" names the branch and pull-request model and the local gate; the install guide's quick block, with its Chinese mirror, agrees with the README's quick start on `.env`, `secrets.env`, `provision` and `migrate` (`c09eb97`) | I-027 (closed 2026-11-29) |
| L.2 | A runner's heartbeat renews a lease only while it lives: a lease that ran out is lost to its runner, as any other lost lease, so a workspace never runs more than two debates after a stall (`b3c99de`; ruling F97; the review's fix keeps the runner's writes through a store outage inside one lease, `a26c1ce`; ruling F102) | I-087; NEW-696 (closed 2026-11-29) |
| L.3 | A queued debate names why it waits, in its output on HTTP, CLI and MCP alike: the workspace's two running places are held, or no runner has taken it; the room says so in both languages (`2ca817a`) | I-088; NEW-697 (closed 2026-11-29) |
| L.4 | The room's clocks run on the server's time: the offset between the two clocks is measured and kept, and every timer of the room reads it (design 34 section 9.3 step 4: line 86 on the tree before the wave, line 88 since row L.3's commit put two lines above it) (`540b7a0`) | I-080; NEW-557 (closed 2026-11-29) |
| L.5 | A Codex read canary beside Claude's, and the gates that read its verdict: a Codex seat is offered only where that canary prints REFUSED (ruling F35); the live verdict is the owner's `codex login` (`6eb733b`; rulings F98, F99; the review's fix seats Codex in the web app as the service takes it, `598f31b`; ruling F103) | I-082; NEW-157, NEW-576, NEW-652, NEW-676 (the canary each row names is built since `6eb733b`, 2026-11-29; the live verdict is the owner's: blocked) |
| L.6 | One tier-2 case of the semantic recall on services with a search index, opt-in: it runs only with the owner's search stack up and prints `SKIPPED: <key>` elsewhere (`7ddc5fd`; ruling F100) | I-086; NEW-691 (written 2026-11-29; its run is the owner's: blocked) |
| L.7 | The judge's instruction is bounded, and the judge reads the evidence table and the blind spots (design 11 section 7) (`204f9cf`; ruling F101) | I-079; NEW-544 (closed 2026-11-29) |

**Check:** recorded at the close, 2026-11-29. The review of the lane's whole diff found two Mediums and nothing higher
(WL-1, WL-2), both fixed in `a26c1ce` and `598f31b`; no skeptic read either, as none reads a Medium, and no second
reader read the fixes. The gate with tier 2 ran on the wave's tree on 2026-11-29 (the coordinator's run, in the lane, on
the tree that `598f31b` carries on this branch): `bash scripts/gate_local.sh --tier 2` passes every step but
`secrets-history` (I-001, plan row 0.1) and, for want of Docker's engine (I-089), `container-audit` and one tier-2
test, the runner image's; tests 1379 passed, 201 skipped; tier2 198 passed, 1 failed; result FAIL for the owner's two
items, as on the tree before the wave. The tier-2 step ran the 199 tests marked tier 2, the wave's own among them. Two
rows have a live part that is blocked with the named owner item, each with its command in the
[tracker](2026-11-21-three-layer-rescue.track.yaml) and on its board row: L.5, the Codex read canary's verdict (`codex
login`, plan row 0.4, then `.venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live`,
which must exit 0), and L.6, the recall index case's run on the owner's search stack
(`AD_SEARCH_INDEX_LIVE=1 .venv/bin/python -m pytest -q -rs -m tier2 tests/service/test_recall_index_live.py`, with
`AD_SEARCH_INDEX_KEY` set). I-027, I-079, I-080, I-087 and I-088 are closed; I-082 and I-086 are built and stay open
for the owner's part; I-083 keeps its three rulings; the notes the rows left opened I-092 to I-097 on the board.

### Wave M · The notes of wave L (agents_debate)

The notes wave L's builders left on the [board](../../issues/README.md), where they are the dev worker's: I-092, I-093,
I-095, I-096 and I-097, and one limit of I-094 (NEW-710). The other three limits of I-094 stay accepted with their
reasons, and NEW-704 (a Codex that cannot read outside its working root on a REFUSED host) is the owner's decision and
build. Started on 2026-11-29 in one lane, `rescue/wave-m`, from the review branch; each row is one commit with its
test, the test first. Built on 2026-11-29 and cherry-picked onto the review branch as `706e993` to `9936491` (six
commits, each the same patch as its source: the five rows and the review's one fix); recorded on 2026-11-29
([changelog](../../changelogs/2026-11-29-wave-m-notes-of-wave-l.md)). Every commit in the table is the one the review
branch carries.

| # | Change | Closes |
|---|---|---|
| M.1 | The guides' residue: no "CI" where the repository has none; `docs/DEPLOYMENT.md`, CONTRIBUTING, CLAUDE.md, AGENTS.md and ENVIRONMENT.md say what the services and the examples read (`.env` with its one variable, `secrets.env`); the login-check test's list covers every Chinese guide that gives the check (`706e993`; `tests/test_docs_gate_and_env.py`, new, holds the three document fixes) | I-092; NEW-705 to NEW-708 (closed 2026-11-29) |
| M.2 | Two test files show what they should not: the turn timer's test mounts the strip with a router, and a failing live test's report prints no part of a session token in what it shows of a `Person`: its `repr`, in the test's parameters line. That is the board's scope (NEW-719; ruling F104, RULING NEEDED). Dated 2026-11-29, wave M review (WM-1): the row first said the second change with no scope, "a failing live test's report prints no part of a session token", and the row's commit does not reach that sentence. A session or a password that is an argument of a frame as a plain string still prints there: under the gate's flags in the first frame of the traceback or in the last, every frame between them shown as one line with no arguments (`bearer = 'ams_...'` when the platform refuses a call `new_team` makes, the `password` of `person()`'s call, a bearer header handed on as a dict), and so does `--showlocals`, which the gate does not ask for. A report scrubbed of each credential's shape, or types that redact their own `repr`, is a row of its own, to the owner's ruling (F104) (`d284663`; ruling F104; the review's fix, `9936491`, made this record say the board's scope) | I-097 as the board words it ("keep the token out of the test's parameters"), closed 2026-11-29; NEW-718, NEW-719 (closed 2026-11-29); what the commit does not reach is NEW-721 at I-098 (RULING NEEDED) |
| M.3 | Relative times outside the room read the server's clock (`when()`'s default, `web/src/format.ts`); Feishu's own time is the one exception (`c819e86`) | I-095; NEW-714 (closed 2026-11-29) |
| M.4 | A connected seat can run on Codex under the canary's verdict (`agents-debate seat --provider codex`); a runner asks only the canaries of the kinds it offers (`01fe465`); the seat's live verdict is the owner's, the same login and canary as row L.5's | I-093 (NEW-709), closed as built 2026-11-29, its live verdict blocked: owner (I-082 keeps it); NEW-710 of I-094 (closed 2026-11-29) |
| M.5 | Three lines of a design that the build differs from, each settled by a ruling the owner may overturn: the judge reads each seat's final position; the debaters' cut names its part; the design's sample copy for the turn strip is the built copy (`bd1a83c`; rulings F105, F106 and F107, each flagged RULING NEEDED by its author) | I-096; NEW-715 to NEW-717 (closed 2026-11-29; the owner may overturn each ruling on the pull request) |

**Check:** recorded at the close, 2026-11-29. The review of the lane's whole diff found one Low and nothing higher
(WM-1: the plan's row M.2 said more than its commit reached, NEW-720), fixed by the record in `9936491`; no skeptic read
it, as none reads a Low, and no second reader read the fix. The gate with tier 2 ran on the wave's tree on 2026-11-29
(the coordinator's run, in the lane, on the tree that `9936491` carries on this branch): `bash scripts/gate_local.sh
--tier 2` passes every step but `secrets-history` (I-001, plan row 0.1) and, for want of Docker's engine (I-089),
`container-audit` and one tier-2 test, the runner image's; tests 1429 passed, 203 skipped; the web step's unit tests 394
passed in 54 files; tier2 200 passed, 1 failed; result FAIL for the owner's two items, as on the tree before the wave.
The tier-2 step ran the 201 tests marked tier 2, the wave's own among them. One part of the wave has a live verdict that
is blocked with the named owner item, the same as row L.5's: M.4, the connected Codex seat, which takes a turn on the
real Codex CLI only after `codex login` (plan row 0.4) and
`.venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live` has exited 0 (REFUSED); the
command is on the board's rows I-093 and I-082. I-092, I-093, I-095, I-096 and I-097 are closed; I-094 keeps three
limits; I-082 keeps the live verdict; the review left one finding open (I-098, under ruling F104), and the rows' notes
opened I-099 to I-105 on the board.

### Wave N · The notes of wave M (agents_debate), and a whole-system review of all the last one has not seen

The notes wave M's builders left on the [board](../../issues/README.md) where they are the dev worker's: I-098 (ruling F104
is taken here, under the goal's rule for a design conflict: a scrubber on every failure report is both the stricter and the
smaller option; the owner may overturn it on the pull request), I-099, I-100, I-101, the documents and the guard of I-103,
I-104 and I-105. I-102's two limits and I-094's three stay accepted; I-103's web line (the Agents page's command) waits on
the owner's web decision (NEW-713); I-083 keeps its rulings. The wave ends with one whole-system review of everything since
the last one, which stopped at `2f33031` (waves L and M and this wave), a skeptic for every High or Critical and a
completeness critic, before the Check. Started on 2026-11-29 in one lane, `rescue/wave-n`, from the review branch; each row
was set one commit with its test, the test first (built, N.3 and N.4 took two each). Built on 2026-11-29 and cherry-picked
onto the review branch as `e38992c` to `e3c4b3d` (eight commits, each the same patch as its source: the four rows in six
commits and the two reviews' two fixes); recorded on 2026-11-29 ([changelog](../../changelogs/2026-11-29-wave-n-notes-of-wave-m.md)).
Every commit in the table is the one the review branch carries.

| # | Change | Closes |
|---|---|---|
| N.1 | A failing test's report holds no session, key or password, whatever way one reaches a frame: a scrubber on every failure report and its captured sections, on the collected ids and, since the lane's review's fix, on the text of a warning (ruling F104, option (a), taken by the coordinator under the goal's rule as the stricter and the smaller; the owner may overturn it on the pull request) (`e38992c`; the fix `8ad0cf5`) | I-098; NEW-721 (closed 2026-11-29; F104's RULING NEEDED stands); the scrubber's two limits are I-108 |
| N.2 | The acceptance spec says what the tree has (no CI; its release checklist says what was retired of the Streamlit GUI, the Feishu webhook and long-polling); four lines of two designs are dated with what the tree does, and the seat declines a turn that ran out of its time with the provider's own code where the outcome catalogue names it, on the Codex seat (ruling F108, each choice flagged RULING NEEDED by its author) (`c3dad19`; the fixes `8ad0cf5` and `e3c4b3d`) | I-099; I-100; NEW-723 to NEW-725, NEW-733, NEW-734 (closed 2026-11-29; the owner may overturn each choice of F108 on the pull request); the rows it left are I-106, I-107, I-109 and I-110 |
| N.3 | The LIVE NOW card's time is a time element with the absolute time; a relative time on Settings and Keys is drawn again as the clock turns; the scope guard reads the Chinese guides; the eight passages that list the processes asking the Codex canary name the seat's too (`e157417`, `90077f4`; the fix `8ad0cf5` carries the tickers on the clock that does not step) | I-101; NEW-727, NEW-728 (closed 2026-11-29); NEW-730 and NEW-731 of I-103 (closed 2026-11-29); I-103 stays open for its web line (NEW-732); what is left is I-111 and I-112 |
| N.4 | Each seat's final position is computed once; the debaters' history is cut by whole entries; the skip-links test's console guard is run; the four mypy errors of three protocol test files are fixed (`9f5ac7d`, `a6c567e`; the lane's review's fix `8ad0cf5` keeps the tree's line for an empty view) | I-104; I-105; NEW-726, NEW-736 to NEW-738 (closed 2026-11-29); the notes the row left are I-113 |

**Check:** recorded at the close, 2026-11-29. The review of the lane's whole diff found three Lows and nothing higher (WN-1
to WN-3), all fixed in `8ad0cf5`, the third by its larger option; no skeptic read any, as none reads a Low, and no second
reader read the fixes. Then the whole-system review of everything since `2f33031` (36 commits on this branch when it ran; the
two fix commits came after it; its list holds 22 names, the final records commit `021111c` and the 21 that changed anything
but records and plans, the fifteen of waves L and M and this wave's six) found seven findings, two Medium and five Low, and
no Critical or High: a skeptic for every High had none to read, and no second reader read the fixes. Its completeness critic
named four gaps, which the second pass read as five faults already in the list (WS-3, WS-4, WS-5, WS-6 and WS-7) and noted
that WS-2 restates a limit the board holds as NEW-712; so **the round ended with no Critical or High, found or left open,
which is the goal's condition 6**. Both Mediums are fixed in `8ad0cf5`: WS-1, the Codex read canary printed REFUSED on any
failed shell command (F99's row dated, not a new ruling), and WS-3, the recall-index case's teardown gave up at its first
refused delete (its no-index control passed in tier 2 through the coordinator's driver; the index case itself stays the
owner's, I-086). WS-2 is built in the same commit and NEW-712, an accepted limit of I-094, is dated with the bound that
remains; in `e3c4b3d` WS-4 is closed by records and WS-7 is fixed, and WS-5 and WS-6 are dated only: they stay open as
NEW-745 and NEW-746 with their board rows (I-106, I-107). What the reviews left open is eleven Low notes, each with its
board row, I-106 to I-113. The gate with tier 2 ran on the wave's tree on 2026-11-29 (the coordinator's run, in the lane, on
the tree that `e3c4b3d` carries on this branch): `bash scripts/gate_local.sh --tier 2` passes every step but `secrets-history`
(I-001, plan row 0.1) and, for want of Docker's engine (I-089), `container-audit` and one tier-2 test, the runner image's;
tests 1485 passed, 203 skipped; the web step's unit tests 398 passed in 54 files; tier2 200 passed, 1 failed; result FAIL for
the owner's two items, as on the tree before the wave. The tier-2 step ran the 201 tests marked tier 2, the wave's own
among them. No row of this wave adds a live part that waits on the owner: the live verdict of the Codex seat (I-082) and
the recall index case's run (I-086) are the two rows of wave L's, as before. I-098, I-099, I-100, I-101, I-104 and I-105
are closed (I-098 under F104 and I-100 under F108, each RULING NEEDED); I-103 is closed in its documents and its guard and
keeps its web line; I-094 keeps three limits, the third narrowed; I-102 keeps two.

### Wave O · The last small notes of waves M and N (agents_debate)

The notes that are small, the dev worker's and need no decision: I-108's collection report, I-109's spec lines, I-111's
time cells, and two notes of I-113 (F106's figure; the judge's transcript in one call). Left open on purpose, each with its
reason on the [board](../../issues/README.md): I-106 (to refuse a DSN a process must never get changes how a process is
started, since `scripts/secrets.sh` puts every DSN into the shell: the owner's deployment decision, with the shape proposed
on its row), I-107 and I-110 (the owner's call under ruling F108), I-112 (a limit of the guard's kind), NEW-754 (the split
of `agents_debate/agents/provider_agent.py` when a change next adds to it) and NEW-755 (mypy over `tests/`: a hygiene wave
of its own). This is the last wave opened for Low notes: what its builders note beyond these rows is recorded with a row
and a reason. Built on 2026-11-29 in one lane, `rescue/wave-o`, from the review branch, the test first (O.1 in two
commits, O.2 in three, O.3 in two); the wave ended with the whole-system review of everything since the last one's end
(`e3c4b3d`), a skeptic for every High or Critical and a completeness critic, before the Check. Cherry-picked onto the review
branch as `c1873e2` to `576c5d0` (nine commits, each the same patch as its source: the three rows in seven commits and the
two reviews' two fixes); recorded on 2026-11-30 ([changelog](../../changelogs/2026-11-30-wave-o-the-last-small-notes.md)).
Every commit in the table is the one the review branch carries.

| # | Change | Closes |
|---|---|---|
| O.1 | A collection error's report is scrubbed as a failing test's is, by a fourth hook; a value under a credential's name is replaced whatever its shape; the scrubber's docstring and the F104 note name what it still leaves alone. A second commit makes the web unit tests reach no server: a setup file makes the page's `fetch` refuse (`c1873e2`, `4730f7f`; the fix `46f98fb`, for WO-2, WS-3 and WS-7, each of the scrubber's) | I-108's two limits and NEW-749 (closed 2026-11-30); the suite's door is NEW-769 (closed 2026-11-30); I-108 stays open for what the scrubber still leaves alone (NEW-773); the j8Room failure the coordinator named was not reproduced and is NEW-771 at I-114 |
| O.2 | The acceptance spec's other stale lines say what the tree has or are dated; F106's figure is counted again with the mention block, and the cap that does not reach that block is dated (ruling F109, RULING NEEDED) (`0e79345`, `b35aca9`, `83ae5f1`; the fix `46f98fb`, for WS-4, the cap's marker, and WS-8, a typed line of the docs gate's tests) | I-109's three families and NEW-750 (closed 2026-11-30); NEW-756 of I-113 (closed 2026-11-30); I-109 stays open for its three families left (NEW-777 to NEW-779); what the figure leaves is I-116 (ruling F109's call; NEW-775, NEW-776) and a test's docstring is NEW-780 at I-113 |
| O.3 | The Debates list's time is a time element, and the bindings, Agents and Agent pages draw a relative time again as the clock that does not step turns, through one page clock; the judge's transcript is built in one call, its prompt unchanged byte for byte (`fc5e760`, `b420678`; the fixes `46f98fb`, for WS-1, WS-2, WS-5 and WO-1's note, the Feishu page's own line among them, and `576c5d0`, records only, for WS-6 and WO-1's correction of I-111's row) | I-111 and NEW-752 (closed 2026-11-30); NEW-757 of I-113 (closed 2026-11-30); the Feishu page's own line is NEW-762 (closed 2026-11-30); what the row left is I-114 (a failure in 148 runs, NEW-781) and I-113 (two test files near the limit, NEW-782) |

**Check:** recorded at the close, 2026-11-30. The review of the lane's whole diff found two Lows and nothing higher (WO-1,
a dated note that said less than the tree; WO-2, the scrubber's name rule taking the last part of a dotted catalogue key),
both fixed in `46f98fb`; no skeptic read either, as none reads a Low, and no second reader read the fixes. Then the
whole-system review of everything since `e3c4b3d` (12 commits on this branch when it ran; the two fix commits came after
it; its list holds five names, and its WS-4 names row O.2's other two) found eight findings, one Medium and seven Low, and
no Critical or High: WS-5, Medium, the carried clock stayed behind by the time a system slept, through every later answer
until a reload; WS-6, three board rows and their register entries citing lines the wave had moved; WS-1 to WS-4, WS-7 and
WS-8. A skeptic for every High had none to read, and no second reader read the fixes. Its completeness critic named four
gaps (the gate's web step unrun on the head by the round; three Python test files unrun; the scrubber's by-name list
against the package's own credential names; the records' citations the wave moved), which the second pass read as four
faults already in the list, WS-5 to WS-8, and one gap without fault, the web step, which it ran itself; its own list of
findings holds those four alone. So **the round ended with no Critical or High, found or left open, which is the goal's
condition 6**, and none of
its ten findings is open: the Medium and seven Lows are fixed in `46f98fb`, WS-6 by records in `576c5d0`. One thing is
left to the owner by a fix: WS-4 keeps an opener with no history cutting nothing rather than naming the whole, one
condition if the owner wants the marker there. The gate with tier 2 ran on the wave's tree on 2026-11-29 (the
coordinator's run, in the lane, on the tree that `576c5d0` carries on this branch): `bash scripts/gate_local.sh --tier 2`
passes every step but `secrets-history` (I-001, plan row 0.1) and, for want of Docker's engine (I-089), `container-audit`
and one tier-2 test, the runner image's; tests 1505 passed, 203 skipped; the web step's unit tests 407 passed in 56 files;
tier2 200 passed, 1 failed; result FAIL for the owner's two items, as on the tree before the wave. The tier-2 step ran the
201 tests marked tier 2. No row of this wave adds a live part that waits on the owner: the live verdict of the Codex seat
(I-082) and the recall index case's run (I-086) are the two rows of wave L's, as before. I-111 is closed; I-108, I-109 and
I-113 are dated and kept open for what the rows left (the scrubber's named limits; the spec's three families; the notes of
the protocol and test files); I-106 stays the owner's deployment decision, I-107 and I-110 the owner's call under F108,
I-112 a limit, and ruling F109's call is I-116, RULING NEEDED. Being the last wave opened for Low notes, what it leaves is
on the board with a row and a reason: fourteen notes of the rows (NEW-769 to NEW-782), thirteen open at I-108 to I-116, and
no wave is opened for them; three of those rows wait on nobody (I-109's three families, I-115's two small notes, and
I-113's notes of the test files).

### Release candidate 0.2.0 (agents_debate)

On 2026-11-30 the owner said a version can be pushed. Four choices are the owner's, asked of them that day and unanswered
when this section was written: the scope (agents_debate alone, or agents_memory released first from its rescue branch, which
agents_debate was built and tested against); the number (the plan proposes 0.2.0 for agents_debate: the Streamlit GUI and the
Feishu bots are gone, and a service, a store and agents_memory are required); where the tag points (the review branch's head,
or `main` after the owner merges the pull requests, both fast-forwards); and how the release treats the three items of the
gate that are the owner's (I-001, I-089, I-068). No row of this plan tags, releases or merges until the owner's word.
Built on 2026-11-30 in one lane, `rescue/release-0.2.0`, from the review branch at `24c7cee`, the test first (R.1 in two
commits); two reads followed, the lane's review of the whole diff and a reader of the release notes who had seen none of
the work, and one fix round (two commits). Cherry-picked onto the review branch as `542d156` to `74c4fed` (four commits,
each the same patch as its source: the row in two and the two reads' fixes in two); recorded on 2026-11-30
([changelog](../../changelogs/2026-11-30-release-candidate-0.2.0.md)). Every commit in the table is the one the review
branch carries. Nothing was tagged, released or merged at its close. The second pass (2026-11-30 and 2026-12-01): the correction and the
fixes of its three reads, the same lane's five commits on the review branch as `46fb6bd` to `147c71e`, each the same patch as its
source, recorded in the changelog's last section. Nothing was tagged, released or merged by it either.

| # | Change | Closes |
|---|---|---|
| R.1 | The release candidate: the version in every place that names it (0.2.0 in `pyproject.toml`, `agents_debate/__init__.py`, the `Dockerfile`'s label and `uv.lock`), `CHANGELOG.md`'s account of what changed since 0.1.0 (its section for 0.2.0, a candidate not tagged at its close), `docs/release_notes_v0.2.0.md` on the shape of v0.1.0's, the freeze check run and read (clean, three times), and a test that holds the version to one thing (`tests/test_version_is_one_thing.py`, red with one place bumped alone and green with the four) (`542d156`, `5f44e6f`; the fixes `887f83e`, for the notes, and `74c4fed`, for the changelog; the second pass: the corrections `46fb6bd`, `39d5fd2` and `0efbfe3`, with their records `33a5710` and `147c71e`) | none: a release step. The first pass's reads left three rows on the board, and the second pass closed them: I-117 (RN-1, High, not asked of the fix round: the notes named no branch or commit of this repository that holds the candidate, so Try it's step 2 fetched `main`, which is still 0.1.0; fixed by the corrections of 2026-11-30, `46fb6bd` and `39d5fd2`, which made the notes say where this version lives and clone the tag), I-118 (the reference workflow's triggers, put to the owner as a decision: closed as no row, the owner's rule being to leave the workflow file alone and to add, fix, wait on and report nothing of GitHub Actions) and I-119 (the platform of both images, Linux with Python 3.13: closed into I-037's row); the README's two lines the notes correct and it does not are I-120's (NEW-808, NEW-809). The tag, the release and any merge waited then on the owner's four choices, answered by the release (the next section) |

**Check:** recorded at the close, 2026-11-30. The review of the lane's whole diff found eight findings, one Medium and
seven Low, and nothing higher (RC-1 the memory 0.1.0 wrote, unseen by 0.2.0 until the owner moves it; RC-2 two board
rows named nowhere in the notes; RC-3 the gate's last run said to be on the candidate's tree; RC-4 the Python API's
caps and its six keyword arguments gone; RC-5 the debater's login in Try it; RC-6 step 1's "0022+"; RC-7 the list of
`docs/README.md`; RC-8 the table of parts); no skeptic read any, as none reads a Medium, and no second reader read the
fixes. A reader of the release notes who had seen none of the work found thirteen, one High, four Medium and eight Low
(RN-1 to RN-13); its High, RN-1, is that Try it's step 2 clones `main`, which is still 0.1.0, and the notes name no
branch or commit of this repository that holds the candidate. All were fixed in `887f83e` and `74c4fed` but RN-1,
which the fix round was not asked about and no skeptic read: **one High was open on the tree after the fix round, at I-117, until the corrections of 2026-11-30, `46fb6bd` and `39d5fd2` fixed it.** Two fixes
reached the notes alone (a virtual environment for the install; Node 20.19+), the README's own lines being I-117's too until 2026-12-01 and I-120's since.
The gate with tier 2 ran on the candidate's own tree on 2026-11-30 (the coordinator's run, in the lane, on the tree
that `74c4fed` carries on this branch): `bash scripts/gate_local.sh --tier 2` passes every step but `secrets-history`
(I-001, plan row 0.1) and, for want of Docker's engine (I-089), `container-audit` and one tier-2 test, the runner
image's; tests 1506 passed, 203 skipped; the web step's unit tests 407 passed in 56 files; tier2 200 passed, 1 failed;
the wheel imports cleanly as 0.2.0; result FAIL for the owner's two items, as on the tree before the candidate. The
tier-2 step ran the 201 tests marked tier 2. The row's own six notes are the two closed with RC-6 and RC-7, one that
is NEW-774's (I-113), one that dated I-089's row, and two that opened rows on 2026-11-30 and are closed since 2026-12-01:
I-118 (the reference workflow's triggers, put to the owner as a decision; closed as no row, the owner's rule being to
leave the workflow file alone and to add, fix, wait on and report nothing of GitHub Actions) and I-119 (the platform of
both images, Linux with Python 3.13; closed into I-037's row).

**The second pass (2026-11-30 and 2026-12-01).** The correction of the row (`46fb6bd`): the release notes and the quick start of the
README, the install guides and the deployment guide say where this version lives, for a reader of the tag and for a
reader of a plain clone, which gives `main`, still 0.1.0; and the account of the reference workflow is out of the notes
and out of `CHANGELOG.md`, the owner's rule being that agents_debate uses no CI, that the local gate is the only gate
and that GitHub Actions are neither added, fixed, waited on nor reported. The lane's review of it found six (RC-9 to
RC-14: three Medium, the deployment guide's plain clone, the upgrade's missing step for a checkout of `main` and the
records the correction had made untrue; three Low), and a reader of the notes found eleven (RN-01 to RN-11: three
Medium and eight Low) and a second reader thirteen (RN2-1 to RN2-13: five Medium and eight Low); no skeptic read any, as
none reads a Medium, and no second reader read the fixes. All are fixed: in `39d5fd2` (the notes' step 2 clones the tag; the
guides say what a plain clone gives and what replaces it, the tag held to the version by one test; the upgrade moves a
0.1.0 checkout to the tag; what is recorded of each platform is said), `33a5710` (the records made true after the two
corrections), `0efbfe3` (what the service needs and what one machine serves; where the first account is made; how a runner is
logged in) and `147c71e` (the candidate's record says which of the notes' commands were run); three as far as the owner's rule
allows (RC-12, RN-03 and RN2-4: the wording of what is recorded of Linux with Python 3.13) and one partly (RN-10: the Node and
pnpm of the two earlier runs are in no record). The gate with tier 2 ran on 2026-12-01 on the final tree (the
coordinator's run, in the lane, on the tree that `147c71e` carries on this branch): `bash scripts/gate_local.sh --tier 2`
passes every step but `secrets-history` (I-001, plan row 0.1) and, for want of Docker's engine (I-089),
`container-audit` and one tier-2 test, the runner image's; tests 1507 passed, 203 skipped; the web step's unit tests 407
passed in 56 files; tier2 200 passed, 1 failed; the wheel imports cleanly as 0.2.0; result FAIL for the owner's two
items, as on every tree since `2f33031`. **Nothing was tagged, released or merged at the candidate's close;** the tag
then waited on the owner's four choices above, since answered (the next section), and the records of both Checks are in
[the changelog](../../changelogs/2026-11-30-release-candidate-0.2.0.md).

### The release of 0.2.0 (agents_debate)

After the second pass the coordinator put four choices to the owner and offered the smallest path: to set the date and
the tag lines in the notes, to tag the head of the review branch, to push the tag and to create the GitHub release with
the notes. The owner answered "yes please". That word is taken as it was offered: agents_debate alone, 0.2.0 as built,
the tag on the commit that holds the notes, `7d04a34`, the head of the review branch when the tag was made (not on
`main`, which stays 0.1.0 until the owner merges the pull requests), and the gate's three owner items open and named in
the notes (I-001, I-089, I-068). agents_memory is not released by it:
its candidate is not prepared, and a tag or a release of it waits on the owner's own word: the word that released
agents_debate was offered for it alone. Nothing is merged. This section was written before anything was tagged,
on 2026-12-03; the row's evidence was written
before the tag, as was the paragraph after this one, which keeps the present tense of a procedure; the record of what
the remote answered (2026-12-04) is in the release's changelog, its last section.

How it was done, as the owner's word was taken and as the read before the tag asked: the branch is pushed before the
tag, with every commit of this step, after the outgoing range is read with the repository's scanner against the remote's
heads, so that pull request #3 carries the plan's step and the release commit; the tag is annotated, with a message in
v0.1.0's shape ("v0.2.0 — a debate service a team shares, released on the owner's word over the acceptance spec's
DO NOT RELEASE verdict; I-001, I-089 and I-068 open; tagged on review/2026-11-21-three-layer-review, not merged into
main"); the GitHub release is titled "v0.2.0 — a debate service a team shares" and is a full release, not a draft and
not a pre-release, as v0.1.0 was (the tool's default, the owner having been offered the release with the notes; it
moves GitHub's Latest mark from v0.1.0 to v0.2.0, and `gh release edit --prerelease` would change that); its body is the
notes with every relative link made absolute at the tag; after it `git ls-remote` shows the tag's object and the commit
it peels to, the release's page is read back, a clone of the tag from GitHub reports version 0.2.0, and what the remote
answered is written into the changelog, this plan's Status line, the plans board, the board's preamble, the tracker's
main status and the handoff. `main`'s README is the owner's to touch: until the merge it names no 0.2.0, and the release
is reached from GitHub's Releases list alone; whether one line is put on `main` pointing at `v0.2.0` is the owner's call,
named at I-121 so that it is not forgotten.

| # | Change | Closes |
|---|---|---|
| R.2 | The release of 0.2.0: the notes and every document that said the candidate was not tagged made true for a published release (the notes' date and tag lines, `CHANGELOG.md`'s heading, the README's roadmap line and quick start, the install guides, the deployment guide, two indexes, the handoff), the debater's login probed once more, the gate's tier 1 on the release tree, an independent read of what the tag holds before the tag, then the annotated tag `v0.2.0` on the commit that holds the notes, the head of the review branch when the tag was made (`7d04a34`), pushed, and the GitHub release with the notes; after it the record of what the remote answered | none: a release step |

**Check (the release, R.2), written before the tag.** The debater's login, by the product's own probe on 2026-12-03: not
ready (I-068). The gate's tier 1 on the release tree, 2026-12-03, 19:48 to 19:55 by the host's clock, with `DOCKER_HOST`
set to a socket that does not exist: `tests` (1507 passed, 203 skipped), `ruff`, `black`, `mypy`, `web` (407 unit tests in
56 files), `secrets-self-test`, `secrets-tracked`, `dependency-audit` and `wheel` (it imports cleanly as 0.2.0) PASS;
`secrets-history` FAIL (I-001, plan row 0.1); `container-audit` SKIPPED (I-089); result FAIL for `secrets-history`
alone, with the audit skipped. Tier 2 did not run on that tree; its run of 2026-12-01 is on a tree whose code is the
release's. The freeze scan was clean. The release commit was then read before the tag by four independent readers and a
skeptic per Medium and High (2026-12-04): 74 findings, 36 confirmed (12 High, 19 Medium, 5 Low), 36 Low without a
skeptic and 2 refuted; ten of the twelve High were living records that still said the release waits on the owner's choices, one the two
history lines' `blocked_owner`, and one the handoff's Next, which said the changelog recorded what the remote answered;
all are fixed before the tag but those the changelog's section on the read names. A second read of the corrections
(2026-12-04: four readers and a skeptic per Medium and High) found seventy, none High (twenty-three confirmed: eighteen
Medium, five Low; two refuted), all fixed before the tag but those the changelog's section on it names; after the fixes
the document tests and the version test (the nine files under `tests/`) passed, 54 of 54, and the freeze scan was clean,
the gate itself not running on that tree, whose code is the gated tree's. The tag, its push and the release were
recorded in that changelog's last section by the commit after them. That record
was read before it was pushed, by three readers who had seen none of the work and a skeptic per Medium and High
(2026-12-04): twenty-eight findings, two confirmed, none High, all fixed; the changelog's section after that one
records it.

## 6. Two rules that hold from Wave 4 on

1. **Parity.** A capability is done when HTTP, CLI and MCP have it, or the registry records why a face is missing, and from Wave 6 the web app has it too. `tests/test_face_parity.py` is in the gate.
2. **Bilingual and themed.** A screen, command, error or system line is done when it exists in English and Chinese, and a screen when it is checked in light and dark. The catalogue tests are in the gate. Details: [design/40-i18n.md](design/40-i18n.md).

## 7. What must not ship

A second account system in AD. Forced row-level security with owner-owned definer functions. Restart by replaying the event log. Identity administration as MCP tools. A memory key the runner can open. An API process that spawns debaters on a public bind. A worker slot held while a person thinks. Interventions through the one-slot gateway. A green build made by deleting a check. The old Feishu path beside the new engine. Agent-written text outside the fence. An early stop on an empty ledger. A debater kind on a host where the read canary passed. The private A2A dialect. A cookie that mints a permanent key without the password. The full list with reasons is in [design/README.md](design/README.md).

## 8. Order, size and what can run in parallel

| Wave | Repo | Size (lines) | Rough effort | Can start when |
|---|---|---|---|---|
| 0 | both | 0 | owner, one hour | now |
| 1 | AD | +600 / −200 | 2 days | now |
| 2 | AM | +900 / −150 | 3 days | now |
| 3 | AD | +1,200 / −8,000 | 3 days | Wave 1 merged |
| 4 | AD | +3,800 | 6 days | Waves 2 and 3 |
| 5 | AD | +3,000 / −1,600 | 6 days | Wave 4 |
| 6 | AD | frontend, about 9,000 | 9 days | 6.1 after Wave 4 |
| 7 | AD | +1,500 / −500 | 4 days | Wave 5 |
| 8 | both | +1,100 / −1,400 | 3 days | Wave 7 |
| 9 | AD | +900 | 3 days | Wave 5 |
| 10 | both | about +2,500 | 6 days | Waves 6 and 8 |

About 45 working days for one developer worker; about seven calendar weeks with Waves 1 and 2, and Waves 6, 7 and 9, run side by side. These are estimates, not measurements.

## 9. Risks

| Risk | First sign | Fallback |
|---|---|---|
| AD now needs AM for every request | `IDENTITY_UNAVAILABLE` or an AM 429 in the AD log | Wave 2 lands before Wave 4; a 30 s identity cache; `doctor` names the cause |
| Resume from a snapshot differs from an uninterrupted run | The kill-and-resume test in Wave 5 fails or flakes | The Postgres checkpointer for LangGraph |
| Real agents do not write a parseable footer | Parse rate under 90% in the Wave 7 live run | Keep the prose, mark `ledger_parse: failed`, one repair turn per speech |
| The allow-list flags change in a later CLI release | The canary fails at runner start | The runner refuses to offer that seat kind; pin the CLI version in the image |
| The frontend is the largest wave and the owner's first complaint | Wave 6 slips | Slices 6.1 and 6.2 ship before the room; Streamlit stays until the room passes |

## 10. Not in this plan

Token-by-token speech streaming. A2A streaming, push, gRPC, OAuth and card signatures. AD as an inbound A2A server. A second API process and a presence table. Event retention jobs. Renaming AM's `extensions` package before Wave 10. Slack or other chat bridges. Load testing beyond the limits named in the design. Deleting AM's relay.

## 11. Records

Review: [README](../../review/2026-11-21-three-layer-review/README.md). Changelog: [2026-11-21 three-layer review](../../changelogs/2026-11-21-three-layer-review.md). Issues opened by this plan: [issues](../../issues/README.md) I-028 onward.

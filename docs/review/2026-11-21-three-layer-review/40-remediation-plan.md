# 40 · Remediation plan

This file orders the 48 root causes by the wave that first touches them. The full plan, with the target design, the owner decisions and a runnable check per wave, is the [rescue plan](../../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md). The fix for each single finding, with file and size, is in [41-fix-list.md](41-fix-list.md).

**Start at Wave 0, row one.** Waves 0 to 2 change no design: they make what exists safe and honest. Waves 3 to 9 build the product the purpose statement asks for. Wave 10 is bridges and polish.

A root cause with rows in more than one wave gets a stop-gap first and its real fix later; it is listed under its first wave.

## Wave 0 · Owner actions (no code)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-01 | Critical | Leaked credentials are still in git history and rotation was never confirmed | 2 | 0.1, 1.14 |

| Row | Change | Closes |
| --- | --- | --- |
| 0.1 | Rotate the Firecrawl key and both Feishu app secrets at the providers. Confirm in [issues](../../issues/README.md) I-001. Then add the dead blobs to the history-scan allow file so the history scan in the local gate passes | RC-01 |
| 0.2 | Answer D1 to D6 (silence = default) |  |
| 0.3 | Hand over what [design/50-keys-and-secrets.md](../../plans/2026-11-21-three-layer-rescue/design/50-keys-and-secrets.md) lists under "what the owner hands over" |  |
| 0.4 | Optional: `codex login` on the development host, so Codex seats can be tested (D6) | unblocks the test of row 1.5. Dated 2026-11-27: the login alone opens nothing. Codex is offered nowhere in this version until a Codex read canary is written and prints REFUSED (ruling F35); the canary is unbuilt work (I-082, the dev worker's) and comes before the login. Dated 2026-11-29: the canary is written (wave L row L.5, `tests/acceptance/scripts/codex_debater_read_canary.py`) and the gates read its verdict; on the development host it prints INCONCLUSIVE, the CLI answering `401 Unauthorized`, so the login is what is waited for. Dated 2026-11-29, wave M row M.4: `agents-debate seat --provider codex` asks the same canary in its own process (`01fe465`), so with the same login and a REFUSED verdict a connected seat takes a turn on Codex, and without them the command is refused (exit 1). |

## Wave 1 · Make PR #2 green and safe (AD, no rebuild)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-02 | Critical | The fourth human interruption crashes a debate (graph step budget counts speeches only) | 2 | 1.6, 5.4 |
| RC-07 | Critical | The Claude debater sandbox is a block list of seven tools; the operator's own tools and settings load | 4 | 1.4, 1.13 |
| RC-03 | High | The branch under review is red: 24 failing tests, lint and format errors, expired scan exceptions | 6 | 1.1, 1.2, 1.14 |
| RC-04 | High | A failed CLI call is returned as a normal speech, so the circuit breaker never trips | 2 | 1.3 |
| RC-05 | High | A failed or stopped debate reports success | 1 | 1.3 |
| RC-08 | High | The Codex debater has a shell and can read the whole disk | 2 | 1.5 |
| RC-11 | High | The debate's default memory identity is refused by agents_memory 0.3, so memory is silently off | 9 | 1.8, 8.1 |
| RC-13 | High | What a debate stores is wrong: speech fragments as findings, a template as decided, every citation uncertain | 7 | 1.8, 7.5, 8.3 |
| RC-14 | High | Recall ignores the topic, returns the running debate to itself, and drops who said what | 3 | 1.8, 8.2 |
| RC-16 | High | Without a model API key (the intended setup) there is no synthesis, and the conclusion never reaches Feishu | 4 | 1.9, 3.1, 7.5, 10.1 |
| RC-20 | High | One process-wide, one-slot message gateway: human messages are lost, a stop sticks forever, control routes steer nothing | 13 | 1.7, 5.4, 5.6, 10.1 |
| RC-21 | High | The Feishu inbound door: any chat member can stop or steer, requests never expire, tokens are off on loopback | 6 | 1.9, 10.1 |
| RC-22 | High | The Feishu agent stack is a drifted copy: wrong interrupt class, dropped memory, fixed bot names, two dispatchers | 9 | 1.9, 5.6, 10.1 |
| RC-29 | High | GUI setup traps: .env is never loaded, and the install guide binds the unauthenticated GUI to every interface | 2 | 1.11, 6.5 |
| RC-31 | High | The GUI is a one-person, one-tab tool: one browser session owns the debate, a refresh detaches it, and a human debater must sit at the server's terminal | 3 | 1.11, 6.2, 6.3, 6.5 |
| RC-06 | Medium | Failure causes are thrown away; one debug line prints agent names | 2 | 1.3 |
| RC-09 | Medium | Child-process handling: Codex can block forever on stdin; a stop can be missed for a whole speech | 3 | 1.5, 3.5 |
| RC-15 | Medium | One failed memory call turns memory off for the rest of the debate and the run still reports success | 2 | 1.8 |
| RC-25 | Medium | CLI traps: typos exit 0 and run nothing, two readers on one terminal, documented commands that do nothing | 6 | 1.12 |
| RC-28 | Medium | Secrets sit in config and state as plain strings; debater markdown can load remote images; NAT64 passes the link guard | 3 | 1.10, 4.6, 9.2 |
| RC-33 | Medium | GUI rendering bugs: dollar amounts are drawn as math, raw enum names reach the screen | 2 | 1.11 |
| RC-53 | Medium | Settings and documents promise things the code does not keep: the memory loader turns the debate judge on with another product's key; the local secret scan is not the CI scan | 2 | 1.13, 2.5, 10.5 |

| Row | Change | Closes |
| --- | --- | --- |
| 1.1 | Fix the 24 red tests (CLI tests after the `cli.py` rewrite, the citation test stub, the role limit, the export-classification guard), run `black` on 13 files, fix 3 `ruff` errors, add `readiness()` to the provider base class | RC-03 |
| 1.2 | Bump the container base image until the scan shows no HIGH; remove the eight expired scan exceptions. The scan runs in the local gate and is never dropped | RC-03 |
| 1.3 | A failed CLI call raises instead of returning a fake speech, in both `provider_agent.py` and `feishu_provider_agent.py`; a result with `is_error: true` is a failure; the result carries `status`; `success` is false for failed or stopped runs and the CLI exits non-zero; the cause is written to a diagnostics log; remove the debug line that prints agent names | RC-04, RC-05, RC-06 |
| 1.4 | Claude debater on an allow list: `--tools WebSearch` (or none), `--strict-mcp-config`, `--setting-sources ""`. Pin the command line in a unit test; add the live read canary as an acceptance script. Measured: the current flags leak, these do not (R10) | RC-07 |
| 1.5 | Codex off unless `AD_ENABLE_CODEX=1`; its prompt write moves inside the timeout loop; a stop that lands before the kill hook is registered is honoured; a timed-out call is not retried when stop is set; pass `CLAUDE_CODE_OAUTH_TOKEN`, `CLAUDE_CONFIG_DIR` and `NO_PROXY` to the Claude child and `NO_PROXY` to the Codex child, with a test | RC-08, RC-09 |
| 1.6 | Interruptions get their own step budget and a cap; a test sends ten into a 3x5 debate and expects 15 speeches and a judge message | RC-02 |
| 1.7 | The message gateway is created per debate and reset at the end; human messages queue instead of overwriting; control routes answer 409 when no debate is live | RC-20 (stop-gap) |
| 1.8 | Memory, stop-gap for today's path: say why memory was refused; document the working identity (tenant = user = account id) and the right database name; add SQLAlchemy to the `memory` extra; leave the running debate out of its own recall; never store the template as decided; a human debater's words stay out of memory, as the docs promise; one failed write no longer turns memory off, and the result says `memory: partial`; record what happens to rows stored under the old tenant and user pair (moved once by the owner, or dropped) | RC-11, RC-13, RC-14, RC-15 (stop-gap) |
| 1.9 | Feishu door: read the chat id from the right field and check it against the configured group; refuse requests older than 300 s; tokens are strict on every bind. One interrupt exception class; the Feishu agent passes recalled memory on; the fallback conclusion is posted to the group | RC-21, RC-22 (part), RC-16 (part) |
| 1.10 | Secret fields become `SecretStr` and leave the debate state; images in debater markdown render as links; the link guard refuses NAT64 | RC-28 |
| 1.11 | GUI: load `.env`; bind to loopback in `.streamlit/config.toml`; a refresh keeps the user attached to a running debate; the memory trusted-proxy rule no longer blocks a single local user; escape `$` so amounts are not drawn as math; show stance labels, not enum names | RC-29, RC-31 (stop-gap), RC-33 |
| 1.12 | CLI: one parser, abbreviations off, unknown arguments exit 2, the CLI check runs before any prompt, one reader on the terminal; fix the documented commands that do nothing | RC-25 |
| 1.13 | Web search (D5): put the tool rule back into the golden rules and pin the default in the test, in the same commit as 1.4. If 1.4 slips, web search goes back to opt-in. Correct the doc lines the code does not keep (conda name, mypy job, secret scan modes, write-error behaviour) | RC-07, RC-53 (AD part), gate edit |
| 1.14 | `scripts/gate_local.sh` tier 1 (no services) and a pre-push hook. This repo uses no CI (owner, 2026-11-21), so the local gate is the gate: it runs what the old workflow file ran (tests, lint, format, types, the three secret-scan modes, dependency and container audit, wheel build); `scan_secrets.py --history` reads a reviewed allow file (`config/secrets-history-allow.txt`), with a self-test that a blob outside the file still fails | RC-03, RC-01 (the code half of row 0.1) |

## Wave 2 · Harden the memory platform the product will stand on (AM)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-40 | High | An encoded ? or # walks past six gateway deny rules | 1 | 2.1 |
| RC-41 | High | Rate limits count places, not callers: one shared pre-auth bucket, health probes included, settings that never reach the container | 5 | 2.2 |
| RC-42 | High | Operations that report success while failing: retention in Docker, restore on a fresh host, the start script, tenant residue | 4 | 2.5 |
| RC-43 | High | The search index drifts from the store: failed copies are never retried, any error on delete counts as done | 2 | 2.6 |
| RC-44 | High | Recall reads the oldest rows and lists have no limit | 3 | 2.7 |
| RC-47 | High | Surface contract gaps: four error shapes, a parity test that cannot fail, missing idempotency keys, a local profile that is a different product | 10 | 2.8, 10.4 |
| RC-27 | Medium | Text matching assumes spaces between words, so it fails silently on Chinese | 3 | 2.9, 3.6 |
| RC-45 | Medium | Key and account rules: keys never expire and can mint keys, a reset revokes nothing, RLS health is not checked at run time | 6 | 2.4 |
| RC-46 | Medium | The gateway and the Workbench need a built RAGFlow to start; an unauthenticated route reads a body of any size | 2 | 2.3 |
| RC-48 | Medium | The Workbench cannot show what agents learned: no evidence view, a raw 20-row list, nothing in the address, a double render | 4 | 2.9, 8.5 |
| RC-50 | Medium | Gate and release discipline: nothing enforces the gate, browser tests skip silently, the release check is retried until green | 9 | 2.10, 10.7 |
| RC-52 | Medium | Bilingual gaps in the memory layer: browser header beats the user's choice, CLI partly Chinese, English fragments in recall | 5 | 2.9, 10.4 |

| Row | Change | Closes |
| --- | --- | --- |
| 2.1 | Gateway refuses `?`, `#`, `;` and control characters in a decoded path, and builds the upstream URL from the quoted path; the six probes join the deny-list tests | RC-40 |
| 2.2 | Rate limits per caller, health probes exempt, the shared pre-auth bucket off by default; the documented settings reach the container; forwarded addresses trusted only from listed proxies; limiter statistics need a credential | RC-41 |
| 2.3 | The gateway starts without a built RAGFlow frontend and says so on the page; `/ready` has a memory-only mode; a 1 MiB body cap before parsing | RC-46 |
| 2.4 | Keys: optional expiry; a password reset revokes keys; a key cannot mint keys; minting from a cookie session needs the password again. Readiness fails closed when row-level security does not bind the app role. Fix the key-route trigger text, the login throttle key and the add-member accept step; the operator key ring refuses a file that group or others can read | RC-45 |
| 2.5 | Operations that tell the truth: the retention job gets its settings and exits non-zero when it cannot run; the restore runbook creates roles first and a dump-and-restore drill joins the gate; the start script needs no undocumented environment; retired tenants leave no index behind; a blank `MODERATOR_LLM_PROVIDER` means off, as the template says | RC-42, RC-53 (AM part) |
| 2.6 | Index copies go through an outbox with retry and a rebuild command; only "not found" counts as already deleted | RC-43 |
| 2.7 | Recall reads newest first; every list takes `limit` and a cursor | RC-44 |
| 2.8 | One failure envelope on every surface; the parity test reads the real artefacts so it can fail | RC-47 (part) |
| 2.9 | Chinese-aware word matching in recall; the language a user picked beats the browser header; the Workbench double render | RC-27, RC-52 (part), RC-48 (part) |
| 2.10 | A pre-push hook runs the gate; the gate finds any container runtime; browser tests run or fail loudly; the gate runs maintenance jobs as the maintenance role; the image step imports the four entry modules and builds the app | RC-50 (part) |
| 2.11 | New: `AM_AUTH_LINK_BASE` so mailed links can point at the debate origin; migration `0022` creates the membership lookup function (0020 and 0021 went to key expiry and the index outbox) (no grants) | precondition of Wave 4 |

## Wave 3 · One engine (AD)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-10 | High | The GUI runs its own copy of the run loop and skips the lifecycle the tests prove | 2 | 3.4, 6.5 |
| RC-18 | High | One agent product per debate, not per debater; per-agent settings are dropped | 3 | 3.3 |
| RC-26 | Medium | Only the GUI labels are bilingual: no debate language, hardcoded mixed-language system text, CLI and Feishu English or Chinese only | 10 | 3.6, 4.3, 10.5 |
| RC-30 | Medium | Dependencies: two unused core packages and one imported package that is not declared | 1 | 3.2 |

| Row | Change | Closes |
| --- | --- | --- |
| 3.1 | The judge runs on a debater CLI with no web search and returns a fixed result shape; "no synthesis" is an honest state, never a template | RC-16 |
| 3.2 | Delete the legacy direct-API agent stack and the flow-control LLM client with its dependencies and keys (`MODERATOR_LLM_*`, `OPENROUTER_*`, `OPENAI_*`, `ANTHROPIC_API_KEY`, `MINIMAX_*`) | golden rule 1, RC-30 |
| 3.3 | Provider and model per seat; unknown config fields are an error; readiness is probed once per distinct kind | RC-18 |
| 3.4 | One run lifecycle; the GUI worker calls it | RC-10 |
| 3.5 | One child-process runner shared by both CLI providers, with one parametrised test file (timeout, stop, non-zero exit, large output, a child that never reads) | RC-09 |
| 3.6 | Debate language as a field; one engine text catalogue (`locales/en.json`, `zh.json`) for system lines, stage text, the judge prompt and CLI text; Chinese-aware convergence measure | RC-26 (part), RC-27 |
| 3.7 | Nodes and orchestrator move to `engine/`, split by job; `tests/test_file_sizes.py` fails on any own source file over 500 lines | D4 lead, house rule |

## Wave 4 · Tenant store, identity, one service layer, three generated faces (AD)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-24 | Medium | No service layer: only the GUI can list or open a debate, no stable id, each surface builds its own config, no HTTP API and no MCP | 3 | 4.1, 4.3, 4.7 |

| Row | Change | Closes |
| --- | --- | --- |
| 4.1 | `agents-debate provision` and `migrate`; migration 0001 (`debates`, `seats`); roles with timeouts and connection limits; `ad_set_context` with the membership lookup; the context cannot be forged (two tests) | RC-24, B6, B13 |
| 4.2 | Bearer or cookie to principal through `GET /am/v1/me`; the browser cookie; the pass-through to AM with an allow list | owner brief: users, sessions, workspaces |
| 4.3 | `service/` with one function per capability and the `CAPS` registry; `faces/http.py`, `faces/cli.py`, `faces/mcp.py` generated from it; one bilingual error catalogue | RC-24, RC-26 (part) |
| 4.4 | Identity on AD's own faces: `auth`, `workspaces`, `members`, `invites`, `keys` on HTTP, CLI and web, off MCP with the reason recorded | owner brief: parity |
| 4.5 | `tests/test_face_parity.py` (real OpenAPI document, real MCP tool list, real argument parser, golden file) and `tests/test_face_behaviour.py` (one scenario through each face on real services; the test plays the seats) | owner brief: parity reviewed |
| 4.6 | Secrets the AM way: `config/secrets.env.example`, `scripts/gen_secrets.sh`, `scripts/secrets.sh`; gate tier 2 (real Postgres and AM platform) | RC-28 |
| 4.7 | `agents-debate import-archive` loads old `outputs/*.json` as ended debates, so history is visible on every face | RC-24 |

## Wave 5 · Runner, events, turns, live rooms (AD)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-19 | High | There is no information exchange layer: no remote agent can join a debate, and the only A2A code is a private dialect with a test fixture as its peer | 7 | 5.5, 6.4, 9.1, 9.2, 9.3 |
| RC-23 | Medium | A debate lives in process memory: no restart, no time limit, archives land in site-packages, the Docker image cannot run one | 5 | 5.1, 5.2, 5.4, 10.2 |

| Row | Change | Closes |
| --- | --- | --- |
| 5.1 | Migration 0002: `events`, `turns`, `interventions`, `seat_tokens`, lease columns, `engine_state` | RC-23 |
| 5.2 | The runner: claim with a lease and an epoch, snapshot in the same transaction as each accepted speech, resume, reclaim cap, pause on store failure | RC-23 |
| 5.3 | `events.list` and the SSE stream with resume and the `reset` frames | owner brief: same debate at the same time |
| 5.4 | Interventions as a queue with senders' names, all delivered at turn boundaries; pause, resume and stop as compare-and-set; time limits that end a run cleanly; `debates.stop` is marked destructive (the CLI needs `--yes`, the web app asks first) | RC-20, RC-02, RC-23 |
| 5.5 | Pull seats: `turns.next`, `turns.submit`, `turns.decline` with seat tokens; human seats; `agents-debate seat` (a second machine seats its own logged-in CLI) and `agents-debate run` | RC-19 (first half) |
| 5.6 | Delete `core/message_gateway.py`, the old CLI and the in-process Feishu agents | RC-20, RC-22 |

## Wave 6 · The Vue frontend (AD)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-32 | Medium | The live and result pages show a transcript, not an argument: no claim links, no map of who answered whom, a paragraph as the result | 3 | 6.3, 7.5 |
| RC-34 | Medium | The GUI has no design system and no page design: emoji as icons, a sidebar that hides the setup on a phone, no themes | 5 | 6.0, 6.1 |

| Row | Change | Closes |
| --- | --- | --- |
| 6.0 | The frontend spec and the token sheet are agreed with the owner before a screen is built, and the rulings in [design/35-frontend-open-points.md](../../plans/2026-11-21-three-layer-rescue/design/35-frontend-open-points.md) are applied to the pages and to the capability table: phone layout, the guided create flow with the question first, a paged and searchable debate table, page titles | RC-34 |
| 6.1 | Shell, tokens (red brutalist, light and dark), language switch, sign-in, the three mailed-link pages, workspace switcher, members, invites, keys | RC-34; owner brief: users, sessions, workspaces; look |
| 6.2 | Debate list, the create flow with a seat builder, the result page, history from imported archives | RC-31 |
| 6.3 | The live room: transcript, seats and presence, interventions, host controls, the ledger panel, a current-speaker card (time against the limit, activity, next two speakers), a stage stepper, a human seat taken from the browser | RC-31, RC-32 (live part); owner brief: same debate at the same time |
| 6.4 | Agents page (remote agents, seat tokens), settings | RC-19 |
| 6.5 | Delete Streamlit and stop writing the JSON archive, in the commit where the two-browser test passes | RC-10, RC-29, RC-31 |

## Wave 7 · Discussion protocol v2 (AD)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-17 | Medium | Claims, rebuttals and concessions are not data; nothing forces an answer; evidence checks are weak | 4 | 7.1, 7.2, 7.3, 7.4 |

| Row | Change | Closes |
| --- | --- | --- |
| 7.1 | Speech contract v2: prose plus a JSON footer (claims, replies to named claims, answers, open questions, sources) | RC-17 |
| 7.2 | The claim ledger and answer obligations, as code; blind-spot sources | RC-17, purpose: blind spots |
| 7.3 | Stages: blind openings, cross-examination, rebuttal, closing; early stop only on ledger facts | RC-17 |
| 7.4 | Evidence states: cited, reachable, grounded, contradicted | RC-17 |
| 7.5 | Result document `debate-result/1` and its screen: positions, claim map, evidence table, concessions, open questions, blind spots, dissent, verdict with confidence | RC-13, RC-16, RC-32 |

## Wave 8 · Memory through the front door (both)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-12 | Medium | The debate reaches memory with a database login and a private import; no contract pins the two repos | 7 | 8.1, 8.4 |

| Row | Change | Closes |
| --- | --- | --- |
| 8.1 | A front-door client (seven tool calls, F67) with a version handshake; delete `utils/memory.py`, the DSN path and the 63 tests that run on hand-made fakes | RC-11, RC-12 |
| 8.2 | Recall at start: topic match that works for Chinese, trust labels, speaker and stance kept, never the running debate, not sent to remote A2A seats by default | RC-14 |
| 8.3 | Publish: Debate Record v1, one finding per ledger item with real status and stance, idempotent; claims from human seats are not published unless the host ticks them, and the docs promise is rewritten in the same commit | RC-13 |
| 8.4 | One contract test, run by both repos' gates | RC-12 |
| 8.5 | Workbench: an investigation shows sources, quotes and stance; lists page; the address holds what you look at; Notes shows "N of total", thread and tags, kind and thread filters, and hides Delete where the server will refuse; one workspace switcher in the app bar; the Memory screen refreshes and shows when it last did | RC-48 |

## Wave 9 · Remote agents over A2A 1.0 (AD)

No root cause starts here; this wave builds what later fixes stand on.

| Row | Change | Closes |
| --- | --- | --- |
| 9.1 | `A2AProvider`: registration, Agent Card pin, send, poll, cancel, one probe turn | RC-19 |
| 9.2 | One egress guard shared with the link checker: resolved-address pinning, no redirects, private and NAT64 ranges refused | RC-19, RC-28 |
| 9.3 | AM docs stop calling the relay the product's A2A layer; the relay and demo fleet are frozen; EXCH-11 is recorded as deferred in AM's register with the rest of the frozen relay | RC-19 |

## Wave 10 · Bridges, operations, polish (both)

| Root cause | Severity | What is wrong | Findings | Plan rows |
| --- | --- | --- | --- | --- |
| RC-49 | Medium | The Workbench look is far from the house design language and has accessibility gaps | 9 | 10.3 |
| RC-51 | Medium | Packaging and structure: a top-level package named extensions, test fixtures in the wheel, two drifting lock files, three pools per process | 7 | 10.6 |

| Row | Change | Closes |
| --- | --- | --- |
| 10.1 | Feishu as an API client bridge behind one inbound gate (D2); the bridge posts each accepted speech and the final result (or the "no synthesis" state) to the group, replies with each command's result, tells the sender why a message was dropped, and sends multi-piece posts with one id per piece reused on retry | RC-21, RC-22, RC-16 (Feishu half), RC-20 (replies) |
| 10.2 | A Docker image that can run a runner (headless CLI login), and the systemd unit started for real | RC-23 |
| 10.3 | Workbench restyled with the shared tokens; its accessibility gaps; workspace switcher and workspace home; a new key shown in a dialog that closes only on "I saved it"; one-row app bar and stacked cards on a phone; one primary action per screen, empty states with one action, one toast pattern | RC-49 |
| 10.4 | AM surface and bilingual remainder: idempotency keys, help text, local profile, printers; CLI and recall text in both languages; quoted extras in the four install lines | RC-47, RC-52 |
| 10.5 | Chinese mirrors of README, install guide and user guide (D4); new demo recordings of the new UI | RC-26, RC-53 |
| 10.6 | AM packaging and structure: package name, fixtures out of the wheel, one lock file generated from `uv.lock` with a gate diff check, version bounds on the six core dependencies, `requests` dropped; one shared repo, pool and index for the tools router and the MCP transport, closed on shutdown; claim id computed in one place; line-length rule on and files over 500 lines split, starting with `retention.py` and `ragflow_index.py`; the docs say the event log is an audit trail and the tables need backup | RC-51 |
| 10.7 | AM gate and release remainder: release acceptance runs at most three times per commit, each failure names a recorded provider fault or blocks the tag, a failed run keeps its tenant and index; a warning when the maintenance DSN falls back; the release rule and `selected=all | RC-50 |

## Not in scope yet

Leave these alone until the wave named. Each was proposed by a reviewer and is deliberately late or dropped.

- **More Streamlit work.** The GUI gets the Wave 1 safety fixes only. Do not split `gui/app.py`, move its strings or add pages; it is deleted in Wave 6.
- **A second identity system.** No accounts, sessions or tokens of AD's own. AD uses the memory platform's (decision D1).
- **A contract test for the direct database path.** That path is a dated stop-gap (Wave 1) and is removed in Wave 8.
- **Fixing the vocabulary-overlap early stop.** It is deleted in Wave 3; early stop comes back in Wave 7 on ledger facts.
- **A model API key for the judge.** The judge becomes a debater-CLI seat in Wave 3. No key surface is added.
- **Codex seats in shared rooms.** Off until its sandbox canary passes (decision D6).
- **The memory repo's private agent-to-agent relay.** Frozen; remote agents use A2A 1.0 from AD in Wave 9.
- **Renaming the memory package, one lock file, Workbench restyle.** Wave 10, after the seam is a published HTTP contract.
- **Chinese mirrors of engineering docs.** Only README, install guide and user guide are mirrored (decision D4).
- **Kubernetes, multi-region, billing, public sign-up.** Not asked for; not planned.

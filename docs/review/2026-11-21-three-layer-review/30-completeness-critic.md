# 30 · Completeness critic

Three critics read every reviewer result, every skeptic verdict and the coordinator's measurements. They do not rewrite the review. They list what it missed.

**consistency:** The reviewers agree on the facts. They do not agree on how bad the facts are, or on how to fix them. Seven defect clusters carry two severities for one defect, and two more are Medium in every copy although the coordinator measured them. Five Highs (MUI-01 to MUI-05) have no verdict although the totals say UNVERIFIED 0. Nine scores do not follow the confirmed findings. Twelve pairs of fixes cannot both be done. Three defects fell between roles; the biggest is that PR #2 turned debater web search on by default, rewrote the guard test and deleted the rule. The debate GUI audit (debate-ui-ux) was still running and is not in this check.

**coverage:** The review covers the engine, the memory store and the seam between them well, and most of that by running code. It does not yet cover the thing the owner complained about most: the debate GUI has no look or page-by-page audit (debate-ui-ux.json did not exist when I ran, so that audit was still running). The five High findings of the memory Workbench audit have no skeptic verdict. No deployment file of the debate repo was ever built or started, the Codex provider and live Feishu were never run, and no test put two people in one debate. I found two defects in those gaps: a browser refresh in the default GUI mode cuts the user off from a running debate, and the Claude child process never receives the headless login token a server needs.

**docs-vs-code:** Most document claims in both repos are true; I checked signatures, defaults, flags, routes and file links by running code and they match. The reviewers already filed about 40 doc lines. I found three more that matter: the memory repo's settings loader turns on the debate judge model with RAGFlow's chat key although both repos' docs say it is off; a human debater's words reach shared memory through the default judge although the docs promise they never do; and the documented local secret scan is not the CI scan. The two repos' documents do not agree on how debate reaches memory or on which keys are needed, and neither names an owner for A2A.

---

## Consistency

**Bottom line.** The reviewers agree on the facts. They do not agree on how bad the facts are, or on how to fix them. The debate GUI audit (`debate-ui-ux`) was still running, so it is not in this check.

### 1. The totals hide five unchecked Highs

The evidence file says `UNVERIFIED 0`. There are 78 High and Critical findings and 73 verdicts. The five missing ones are MUI-01 to MUI-05: `verdicts/memory-ui-ux.json` does not exist. MUI-01 and MUI-03 match the code. MUI-02 matches R7. Also, 12 of 44 CONFIRMED verdicts are static reads; two (DSEC-03, DISC-03) describe the Codex CLI, which the coordinator could not run.

### 2. Same defect, different severity

| Defect | Findings | Now | Should be |
|---|---|---|---|
| Default memory identity refused | ADV-01, DSEC-04, MEMA-01, MSEC-03, ARCH-01, USER-03 | all High | High. R3 ran it, so mark it executed. |
| Deny list sandbox | ADV-02, DSEC-02, DISC-02 | all High | High. Critical if one canary probe shows a debater can call a code-running MCP tool. |
| Step budget | DTR-01 Critical, DCQ-03 High | differ | One finding. Critical on the GUI path (no archive is written). High on the CLI path. |
| Template conclusion | USER-01 High, DISC-05 Medium | differ | High. R4 measured it. |
| Template stored as decided | ARCH-02, ADV-05, MEMA-06 | all Medium | One High. R4 saw it in the real store. |
| One agent product per debate | EXCH-02, ARCH-04, USER-02 | all Medium | One High. Two skeptics wrote 'High if the purpose needs different agents'. It does. |
| A2A is a test rig | ARCH-03 High, EXCH-03 and MIFC-01 Medium | differ | High, under ARCH-03. |
| Self-recall | MEMA-03 High, DTR-08 Medium | differ | High. Same line. R4 saw it twice. |
| One-slot human inbox | EXCH-04 High, ADV-09 Medium | differ | High. Same file and line. |
| Any chat can steer | ADV-04 High, DSEC-06 Medium | differ | High. |

Number drift: MCQ-01 says the 21st fast request is refused, R7 says the 30th (burst of 20, then refill). R1 names two history blobs; the skeptic found a third at `.mcp.json:7`.

### 3. The Critical line

- **DSEC-01 stands.** By shape, the `.mcp.json` and `docs/DEPLOYMENT.md` values look real. The four `docs/feishu_setup_guide.md` hits have 6 distinct characters in 36 and look like placeholders. Check before rotating. Values `<redacted>`.
- **DTR-01 stands for the GUI only.** The loss comes from the GUI error path (`gui/app.py:956`), not from the budget line.
- **USER-07 (High) meets the line as written.** Four documented commands start a GUI with no sign-in on every network interface. That is unauthenticated control. Raise it or change the rule text.

### 4. Scores that do not follow the findings

| Role | Score | Suggested | Why |
|---|---|---|---|
| debate-security | 5.4 | 3.5 | 1 confirmed Critical, 3 confirmed Highs |
| memory-code-quality | 6.3 | 5.2 | 3 of 3 Highs confirmed by execution |
| debate-testing-reliability | 4.8 | 3.8 | own Critical confirmed, branch and main red |
| debate-code-quality | 4.8 | 4.0 | 6 of 7 Highs confirmed |
| memory-security | 6.6 | 5.8 | executed gateway deny bypass |
| memory-testing-ops | 6.2 | 5.5 | 3 confirmed production Highs |
| information-exchange | 3.6 | 2.5 | the layer does not exist |
| i18n-bilingual | 5.2 | 6.0 | all 4 Highs downgraded |
| debate-interfaces | 3.6 | 4.2 | 3 of 5 Highs downgraded |

### 5. Fixes that cannot both be done

1. **Memory path.** Front door only, against keep the database login with tenant equal to user plus a contract test for it.
2. **Front end.** One Vue shell for both products, against split and extend Streamlit.
3. **Early stop.** Delete the word-overlap stop, against fix it for Chinese.
4. **Step budget.** One line with no cap, against a cap of 50 human comments.
5. **Recall.** 'Read only decided' plus 'stop saving the template as decided' returns nothing on the no-key path.
6. **Judge.** Never store judge text as verified, against the judge marks each claim, against run the judge on the debater CLI.
7. **Sandbox.** No MCP servers at all, against debater rules that say 'use search MCPs'.
8. **Codex.** Per-seat provider, against 'trusted topics only'.
9. **Exchange layer.** Debate repo owns it, against the memory repo's dialect and registry.
10. **Identity.** Two static tokens, against the memory layer's accounts and teams.
11. **Catalog format.** JSON files, against Python tables.
12. **Client home.** A published client package, against a thin client inside the debate repo.

Three 'next first' steps ask for a live memory check that R3 already ran.

### 6. Three defects that fell between roles

- **CRIT-CON-01 (High).** PR #2 turned debater web search on by default (`claude_code_provider.py:93`), rewrote the test that pinned opt-in, and deleted the tool-deny sentence from `CLAUDE.md` and `AGENTS.md`. R9 measured it. Nobody filed it.
- **CRIT-CON-02 (Medium).** The CI `secrets` job scans all history with no baseline (`ci.yml:131`). It stays red after rotation, so 'make the gate green first' cannot be done with the listed fixes.
- **CRIT-CON-03 (Medium).** A human debater seat reads the server's own terminal (`human_agent.py:115`). Remote people can only interrupt. With no terminal the seat stores a fake 'skipped' speech each turn (executed).

## Coverage against the owner's request and brief

**Bottom line.** The review is strong on the debate engine, the memory store and the seam between them, and most of that was run, not read. It is weak exactly where the owner's brief is loudest: the debate GUI, sessions, many people in one debate, and deployment. A plan built from the 16 reviews alone would skip those parts.

### 1. What was not reviewed, or only read

| Part of the request | State | Evidence |
|---|---|---|
| Debate GUI look, page by page | **Not reviewed** | `reviews/debate-ui-ux.json` did not exist when I ran: that audit was still running. No finding on theme, contrast, mobile or keyboard for `gui/app.py` (2,509 lines) |
| Memory Workbench look | Read, not verified | 11 of 14 findings static-read; **no verdict file**, so MUI-01..05 (five High) are unverified. 73 verdicts exist for 78 High and Critical findings |
| Users, sessions, workspaces | Mostly read | memory-security: 9 of 11 static-read. The debate repo has no user layer to test |
| Many people in one live debate | **Not run** | Nobody opened two browsers on one debate |
| Channel between remote agents | Read; fleet not run | A2A demo fleet never started; public A2A spec not compared |
| Deployment, debate repo | **Not run** | Image not built, compose not started, systemd unit never installed. `systemd` has 0 hits in all reviews |
| Deployment, memory repo | Partly | Gate ran green; image step skipped; compose read only |
| MCP | Memory: run. Debate: none exists | Filed as absence (debate-interfaces) |
| CLI, HTTP API | Run in both repos | Debate HTTP only in-process |
| Parity | Per repo only | No single matrix for the merged product |
| i18n | Half read | 7 of 12 static-read; no mail sent, no Feishu message seen |
| Secrets | Debate: history scanned. Memory: not scanned | memory-security says so |
| Code quality, structure | Covered | Debate 12 of 12 executed; layout proposals for both repos |
| Three layers | Memory strong, discussion strong, exchange thin | One role, mostly findings of absence |

### 2. Features a fix plan would skip

No finding and no proposal:

- AD `deploy/agents-debate.service.example` and its memory and home-folder limits.
- AD GUI screens Home, Configure, Live, Result, Feishu (waiting on the audit).
- AD demo videos `docs/assets/demo-video/*.mp4`: they show the UI that will be replaced.
- AM agent route `POST /am/v1/agent/messages` (`agent_graph.py`, `orchestrator.py`, `tracing.py`, `circuit_breaker.py`, about 1,200 lines).
- AM `annotations.py` server code (421 lines), `app_routes_datasets.py`, `seed_demo_data.py`, Docmind scripts.
- Licences and the vendored `ragflow/` tree.

Covered only by a "delete it" proposal, so the owner must say yes or no: `PersonaAgent`, `StructuredDebateAgent`, `core/persona.py`, `utils/research.py`, and 7 legacy direct-LLM examples.

Thin: AD `examples/` (39 scripts; imports all resolve, behaviour not checked), the Feishu long-poll client (688 lines, one finding), and the AD Docker image (known broken, no steps to make it real).

No gap: citation checker, export and archive, human agent, AM retention, invites and teams, RAGFlow index, the `am` CLI, AM MCP tools.

### 3. Keys and logins nobody named

- `CLAUDE_CODE_OAUTH_TOKEN` for a headless server login (and the code drops it today).
- GitHub admin rights: failing `secrets` check, branch protection, history rewrite.
- Feishu console and Firecrawl dashboard logins, to rotate what DSEC-01 found.
- `DOCMIND_ACCESS_KEY_ID` and `DOCMIND_ACCESS_KEY_SECRET`.
- RAGFlow stack passwords (`MYSQL_PASSWORD`, `MINIO_PASSWORD`, `REDIS_PASSWORD`, `ELASTIC_PASSWORD`, `RAGFLOW_SECRET_KEY`) and the RAGFlow service account.
- `AM_AGENT_API_KEY`, `AM_AGENT_BASE_URL`, `AGENTS_MEMORY_AGENT_MODEL`.
- `AM_PUBLIC_URL`, a DNS name and a TLS certificate.
- Read access to the reimbursement app source for the design tokens.

`memory-ui-ux.json` has no `keys_needed` list at all.

### 4. What could not be covered

Codex (not logged in). Live Feishu. The A2A fleet. Any Docker image or systemd unit. Live RAGFlow. Real mail. Two users at once, and load. The research stage and the judge LLM in a real debate (the two real debates used 2 debaters, 1 round, research off). Rotation of leaked credentials. Skeptic checks for 95 Medium and 20 Low findings.

### Missed findings

| Id | Severity | Where | What |
|---|---|---|---|
| CRIT-COV-01 | Medium | AD `gui/app.py:668` | In the default mode a browser refresh gets a new session id, and the running debate is bound to the old one. The user loses view, pause and stop; the debate keeps spending. A test pins this (`tests/test_gui_hardening.py:958`). user-journey lists the opposite as a strength. Fix: a per-run owner token, about 25 lines |
| CRIT-COV-02 | Medium | AD `agents_debate/providers/claude_code_provider.py:28` | The child environment allow list drops `CLAUDE_CODE_OAUTH_TOKEN`, `CLAUDE_CONFIG_DIR` and `NO_PROXY`. A server with a token login is told "not logged in". Executed: all three are filtered out. Fix: three names and a test, about 20 lines |

**First steps.** Wait for the debate GUI audit and add it. Run a skeptic on MUI-01..05. Decide the "delete" list with the owner. Add a deployment drill (build the image, start the unit) to the plan before any redesign work depends on it.

## Docs versus code (lens `docs-vs-code`)

I read the listed documents in both repos and checked each claim that names a command, a route, a file, a default or a guarantee. I grepped the reviews and the 15 verdict files first. The debate GUI audit (`debate-ui-ux.json`) arrived late; I read its 14 findings last and none overlaps.

**Most claims hold.** These were checked and are true: every public Python signature and config default in AD `docs/api.md:54-72` (compared with `inspect.signature` and the Pydantic fields), all CLI flags in AD `README.md:118`, the five uncommented defaults of AD `.env.example`, the citation limits (8 probes, 4 workers, 5 s default, 30 s cap), the webhook 413/415 limits, every file linked from both READMEs, the AM control-plane route table (`tool-surface-parity.md:59-67`), the AM deploy subcommands and the MCP mount path `/am/v1/mcp/`. Below is only what reviewers did not file.

### Three missed findings

| Id | Sev | Where | What is wrong |
|---|---|---|---|
| CRIT-DOC-01 | Medium | AM `scripts/secrets.sh:120`, AM `config/secrets.env.example:292`, AD `CLAUDE.md:30` | The memory repo's settings loader turns on the debate judge model with RAGFlow's chat key. Its own comment says a blank provider turns it off. It does not. The debate docs say this deployment has no such key on purpose. |
| CRIT-DOC-02 | Medium | AD `agents_debate/nodes/judge_node.py:70`, AD `docs/agents_memory_integration.md:3,21,22`, AD `README.md:78` | The docs promise that a human's words never reach shared memory. On the default judge path the first line of a human debater's last statement is saved to memory as a `verified` finding. |
| CRIT-DOC-03 | Low | AD `AGENTS.md:36`, AD `.github/workflows/ci.yml:129-131` | "`python3 scripts/scan_secrets.py` runs the same check CI does." It does not. The bare command exits 0. CI also runs `--history`, which exits 1. |

All three were run, not only read. For 01 I sourced a copy of the script in a scratch folder with a fake settings file holding a blank provider: it printed `provider=[openrouter]` and the key was the fake RAGFlow chat key. For 02 I ran `JudgeNode` with no LLM, a fake memory client and one human debater: the human line was in the text passed to `close_investigation`. For 03 I ran the three scan modes and kept only the exit codes.

### Stale claims (doc fix only)

- AD `docs/agents_memory_integration.md:98`: "Write error mid-debate: per-call warning, debate continues". The code turns memory off for the rest of the debate (`utils/memory.py:563-565`). The behaviour is filed (ADV-08, MEMA-09); the doc line is not.
- AD `docs/issues/README.md:29` and `docs/HANDOFF.md:22`: the mypy CI job is "deferred" and has "120 errors in 24 files". CI already runs `mypy agents_debate/` (`ci.yml:40`) and it reports 9 errors in 3 files. So the `test` job stays red on types even after the 24 tests are fixed.
- AD `CLAUDE.md:43`: `conda activate agents_debate`. The environment is named `agents-debate` (`environment.yml:1`).
- AD `CLAUDE.md:66`: the judge model needs `MODERATOR_LLM_PROVIDER` plus a key. A bare `OPENROUTER_API_KEY` also turns it on through the legacy path (`orchestrator.py:351`).
- AD `docs/installation.md:83`: `HOW_TO_DEBATE.md` "walks through CLI usage interactively". It only shows how to edit `quick_start.py`.
- AM `docs/HANDOFF.md:21`: the root tidy-up branch is "not pushed yet". HEAD `5677bdf` is the merge of that branch (PR #15).
- AM `docs/HANDOFF.md:34-44,63-71,86`: tags are "tagged locally" and three owner actions "remain". Lines 10-14 of the same file say they were pushed, published and waived, and `docs/issues/README.md:21` says RESOLVED.
- AM `docs/HANDOFF.md:196`: "the persisted `scripts/ci/gate_*.py` five". No such file exists in `scripts/ci/`.

### Do the two repos agree?

**How debate reaches memory: no.** AD says it imports the memory package in process and logs in to Postgres as `am_app` with tenant `agents_debate` and user `debate_system`; the access key is "reserved; unused" (`agents_memory_integration.md:33,47,52,85-86`). AM says agents come in through MCP, the `am` CLI or the HTTP API (`README.md:47`), that "the scope is derived from the verified key or session alone" (`team-shared-memory.md:288-289`), and that row-level security does not stop a compromised `am_app` process, since any `am_app` session can set its own context (`:198-199`). AM has no page about the debate client. AD also promises "retrieve anytime via the agents_memory web UI / MCP server / am CLI" (`:110`), which AM's own rules make impossible (filed as MEMA-08).

**Who owns A2A: nobody, in writing.** AD has zero mentions of A2A in code or docs. AM calls it "a demo and test protocol" (`overview.md:57`) whose working implementation is a file under `extensions/testing/`. No document in either repo says A2A carries debate traffic. The repos do not contradict each other; both are silent on the layer the owner asks for.

**Which keys are needed: no.** AD says debaters need no key and that no OpenRouter or OpenAI key exists on this deployment by design. AM derives `MODERATOR_LLM_*` for "the `agents_debate` tooling" from RAGFlow's chat key (`docs/usage/secrets.md:111-118`). AD says the `sk_am_` key is unused; AM says every agent proves who it is with that key (`agent-memory-only.md:13-14`). The database name also differs (`postgres` versus `agents_memory`, filed as USER-08).

### What the plan should take from this

1. Decide one rule for the judge model (keyless by design, or derived from the memory layer's key) and write it in both repos. Fix `secrets.sh` so blank means off.
2. Close the human-text leak in the judge before the memory identity bug (ADV-01) is fixed, because that fix turns the leak on.
3. Add an AM page about the debate client, and name the A2A owner in AD.

## Score reconciliation

| Role | Score given | Critic's score | Why |
| --- | --- | --- | --- |
| debate-security | 5.4 | 3.5 | One confirmed Critical and three confirmed Highs. 5.4 means 'works on the happy path'; the findings say not safe to depend on. |
| memory-code-quality | 6.3 | 5.2 | All three Highs confirmed by running code on documented paths. The passing gate (R2) keeps it above 5. |
| debate-testing-reliability | 4.8 | 3.8 | Own Critical confirmed; 24 failed tests; main red since 2026-11-02; the secrets job cannot pass. |
| debate-code-quality | 4.8 | 4.0 | Six of seven Highs confirmed by execution. Its own text says 'not yet safe to depend on'. |
| memory-security | 6.6 | 5.8 | Highest score in the review, with an executed gateway deny bypass and a confirmed broken seam identity. |
| memory-testing-ops | 6.2 | 5.5 | Three confirmed Highs in production operation: retention, restore, rate-limit settings. |
| information-exchange | 3.6 | 2.5 | Its own bottom line says the layer does not exist. Only parts exist (provider interface, relay). |
| i18n-bilingual | 5.2 | 6.0 | All four Highs were downgraded to Medium. Both screens have full key parity. |
| debate-interfaces | 3.6 | 4.2 | Three of five Highs downgraded. It should not sit below debate-code-quality, which has six confirmed Highs. |

## Severity the critic would change

| Findings | Now | Should be | Why |
| --- | --- | --- | --- |
| DISC-05 | Medium (downgraded) | High | Same defect as USER-01, which is High CONFIRMED. R4 measured it. No-key is the only mode by golden rule 1. |
| ARCH-02, ADV-05, MEMA-06 | Medium (all downgraded) | High, one merged finding | R4 saw the template under 'decided' and a speech under 'still_open' in the real store on the default path. The skeptics refuted the scenario text only. |
| EXCH-02, ARCH-04, USER-02 | Medium (all downgraded) | High, one merged finding | Two skeptics set the condition 'High if the purpose requires different agents'. The purpose says 'different user agents'. Scope it to CLI, GUI and config; the Python prebuilt_agents path can mix. |
| EXCH-03, MIFC-01 | Medium (downgraded) | Merge into ARCH-03 (High CONFIRMED) | Same defect: the only A2A server is a test rig. Keep the skeptic's correction that an agent with a key can use the relay. |
| DTR-08 | Medium | High, merged into MEMA-03 | Same line (memory.py:458). R4 saw self-recall in both real debates. |
| ADV-09 | Medium | High, merged into EXCH-04 | Same file and line (message_gateway.py:63). EXCH-04 is High CONFIRMED by execution. |
| DSEC-06 | Medium | High, merged into ADV-04 | Same defect: no chat or sender check on Feishu events. ADV-04 is High CONFIRMED by execution. |
| ARCH-06 | Medium | High, merged into DCQ-05 | Same defect: two InterruptException classes. DCQ-05 is High CONFIRMED by execution. |
| DCQ-03, DTR-01 | High and Critical | One finding: Critical on the GUI path, High on the CLI path | Same line. The data loss comes from the GUI error path (gui/app.py:956 returns no result, so no archive). The CLI path keeps an _aborted archive. |
| USER-07 | High | Critical, or change the rule text | Four documented commands start a GUI with no sign-in on every network interface. That is 'unauthenticated control' as the rule is written. |
| USER-04 | Medium (downgraded) | High in the plan | R8 measured the block. The skeptic says it is High once the GUI loads .env, which USER-05 (High) asks for. Ship both together. |
| MUI-01, MUI-02, MUI-03, MUI-04, MUI-05 | High, no verdict | UNVERIFIED until a skeptic runs | verdicts/memory-ui-ux.json does not exist. MUI-04 and MUI-05 read like missing features, which skeptics rated Medium elsewhere. |
| DSEC-03, DISC-03 | High CONFIRMED (static-read) | High, not executed | R4: Codex was not tested. The claim is about a third-party sandbox. The canary probe decides. |

## Conflicts between reviewers that the plan must settle

| Conflict | Roles | Choice needed |
| --- | --- | --- |
| Memory path. Front door only with an API key and no database login, against keep the database login, set tenant equal to user, and add a real-database contract test for that path. | adversarial, debate-security, memory-security, memory-interfaces, purpose-architect vs memory-fit, user-journey (and the interim steps of purpose-architect and memory-security) | Is the direct path a dated stopgap or skipped? Do not build a contract test for a path the plan deletes. Also choose the identity: personal scope (tenant equals user) or a key pinned to one team. |
| Where the memory client lives. A published agents-memory-client plus a package rename from 'extensions' to 'agents_memory', against a thin HTTP client inside agents_debate. | memory-code-quality vs adversarial, memory-fit | One client, one owner. The rename breaks the debate's current import, so order matters. |
| Front end. One Vue 3 shell for both products, against split and extend the Streamlit gui/app.py. | memory-ui-ux vs debate-code-quality, i18n-bilingual, user-journey, debate-security | Does Streamlit get safety fixes only (bind address, key input) or more work (split, i18n move, .env, single-user memory)? Wait for the debate GUI audit. |
| Text catalog format. locales/en.json and zh.json, against Python tables in agents_debate/i18n.py, against reuse of the 176 Workbench JSON keys. | debate-interfaces vs i18n-bilingual, debate-code-quality vs memory-ui-ux | One format that the CLI, Feishu text and the web shell can all read. |
| Early stop. Delete the vocabulary-overlap stop, against fix its tokenizer for Chinese in both repos. | discussion-protocol vs i18n-bilingual, debate-code-quality | Delete or fix. Not both. |
| Step budget. One line (10 x agents x rounds + 50) with no cap on human comments, against a cap of 50 interventions that refuses more. | debate-code-quality (DCQ-03) vs debate-testing-reliability (DTR-01) | Is there a cap on human interruptions, and what does the person see when it is hit? |
| Who may mark a finding decided. Never store judge text as verified, against the judge marks each claim decided, ruled out or open, against run the judge on the debater CLI. Golden rule 1 says auxiliary nodes degrade without a key: 'keep it that way'. | adversarial vs memory-fit vs user-journey, discussion-protocol, purpose-architect | Does the judge become a sandboxed CLI agent, and is its output a decision or a claim? |
| Recall filter. Read only the 'decided' axis of earlier debates, against stop saving the template as decided, against keep decided and still_open with speaker. The first two together return nothing on the no-key path. The shared-word topic filter also repeats the Chinese tokenizer bug (I18N-01, I18N-02). | memory-fit (MEMA-03) vs purpose-architect (ARCH-02) vs user-journey (USER-06) vs i18n-bilingual | Ship the outcome pass (MEMA-06) before 'decided only'. Pick a topic match that works for Chinese. |
| Exchange layer owner and wire. Owned by the debate repo after the owner picks a join protocol, against keep the memory repo's private /a2a/call dialect now and add the public A2A protocol later, against peers verbs in the memory repo's tool registry. | purpose-architect vs information-exchange vs memory-interfaces | Which repo owns the layer, and private dialect or public A2A first. |
| Sandbox against search tools. Allow list with no MCP servers, against debater rules that tell agents to use 'search MCPs' and a PR that turned web search on by default. | adversarial, debate-security, discussion-protocol vs the shipped prompts in PR #2 | WebSearch only, one pinned search MCP, or no search by default. |
| Codex. Add a per-seat provider so Claude and Codex can debate each other, against mark Codex 'trusted topics only' and disable it for Feishu. | information-exchange, purpose-architect, user-journey vs debate-security, discussion-protocol | Sandbox policy first, then per-seat provider. State the order in the plan. |
| Identity. Two static tokens for the control API, against the memory layer's accounts, sessions, keys and teams as the one base, against the GUI's proxy-header identity. | debate-security vs memory-ui-ux and the owner's brief vs the current GUI | One identity source for people and agents in a debate. |
| The debate rule says the judge runs with no LLM key by design. The memory repo's loader gives the debate a judge key from RAGFlow by default. Reviewers on the debate side plan around the keyless judge (USER-01, DISC-05, ARCH-02); nobody planned for the derived key. | discussion-protocol, user-journey, purpose-architect, memory-testing-ops | Owner picks one: (a) keyless judge is the rule and the memory loader stops exporting MODERATOR_LLM_*, or (b) the judge may use the memory layer's chat key and the debate docs say so. |

## Document claims the code does not keep

| Document | Claim | Code | Fix |
| --- | --- | --- | --- |
| <review-scratch>/coordinator-evidence.md (Verdict totals) | CONFIRMED 44, DOWNGRADED 29, REFUTED 0, UNVERIFIED 0 ... one skeptic per reviewer, all High and Critical | 193 findings hold 78 High and Critical; verdicts/ holds 73 verdicts in 15 files; verdicts/memory-ui-ux.json does not exist. | Write 'UNVERIFIED 5 (MUI-01 to MUI-05)' or run the missing skeptic. |
| agents_debate scripts/scan_secrets.py:438 | Rotate the credential at its provider, replace the literal with an environment reference, then re-run. | The history scan reads every blob from `git rev-list --objects --all` (line 173) and has no baseline, so a re-run still exits 1. | Say that history hits need a reviewed baseline entry or a history rewrite (see CRIT-CON-02). |
| agents_memory config/secrets.env.example:292-293 and scripts/secrets.sh:119 | An empty MODERATOR_LLM_PROVIDER switches the debate judge off (no model calls). | agents_memory scripts/secrets.sh:120-121 replaces an empty value with openrouter; docs/usage/secrets.md:111 says so. | Make blank mean off in the script, or change the two comments. See CRIT-DOC-01. |
| agents_debate docs/agents_memory_integration.md:3,21,22 and README.md:78 | HumanAgent and HITL text is not copied to shared memory. | agents_debate/nodes/judge_node.py:70-76 and :212 put a human debater's last first line into the conclusion that utils/memory.py:338-342 saves as verified. | Fix the code (CRIT-DOC-02); keep the doc. |
| agents_debate AGENTS.md:36 | `python3 scripts/scan_secrets.py` runs the same check CI does. | .github/workflows/ci.yml:129-131 also runs --self-test, --candidate and --history; --history exits 1. | List the three commands. See CRIT-DOC-03. |
| agents_debate docs/agents_memory_integration.md:98 | Write error mid-debate: per-call warning, debate continues (memory keeps working for later calls). | agents_debate/utils/memory.py:563-565 `_disable_after_failure` sets enabled False, so every later write and the conclusion are skipped. Behaviour filed as ADV-08 and MEMA-09. | Change the row to: one failed call turns memory off for the rest of the debate. Update again when ADV-08 is fixed. |
| agents_debate docs/issues/README.md:29 and docs/HANDOFF.md:22 | The mypy CI job is deferred; 120 errors in 24 files; adding the job before the cleanup would keep main red. | .github/workflows/ci.yml:40 already runs `mypy agents_debate/` in the test job. Executed: 9 errors in 3 files (cli.py 7, providers/__init__.py 1, utils/llm.py 1). | Update I-025 to 9 errors and say the job exists and is red. Fix the 9 errors with the test fixes. |
| agents_debate CLAUDE.md:43 | `conda activate agents_debate` | environment.yml:1 `name: agents-debate`; ENVIRONMENT.md:18 has the right name. | Change one word. |
| agents_debate CLAUDE.md:66 | Configure the flow-control LLM with MODERATOR_LLM_PROVIDER plus its key. | agents_debate/orchestrator.py:351 legacy branch: with no provider set, a bare OPENROUTER_API_KEY in the environment also builds the judge client (ENVIRONMENT.md:65 says this; CLAUDE.md does not). | Add the legacy path to CLAUDE.md, or remove the legacy branch. |
| agents_debate docs/installation.md:83 | HOW_TO_DEBATE.md walks through CLI usage interactively. | examples/HOW_TO_DEBATE.md only shows how to edit quick_start.py and a Python example; it has no agents-debate command. | Reword the line or add the CLI commands to the guide. |
| agents_memory docs/HANDOFF.md:21 | The repo root tidy-up is on branch chore/root-layout (not pushed yet). | git HEAD 5677bdf is `Merge pull request #15 from yalotein/chore/root-layout`. | Replace the line with the merge fact. |
| agents_memory docs/HANDOFF.md:34-44, 63-71, 86 | Tags are only tagged locally; owner actions remain: push tags, rotate or waive the RAGFlow key, publish the demo release; the git-history secrets issue is open. | The same file, lines 10-14, says tags were pushed, the release was published and the keys were waived; docs/issues/README.md:21 says RESOLVED 2026-11-21. | Delete the three owner actions and the open-issue bullet; change 'tagged locally' to 'tagged and pushed'. |
| agents_memory docs/HANDOFF.md:196 | Live gates: the persisted scripts/ci/gate_*.py five. | scripts/ci/ has no gate_*.py file; line 157 of the same doc says the gate was retired in 0.2.2. | Remove the pointer or name scripts/gate_local.sh and scripts/acceptance/run.sh. |

## What this review did not cover

- reviews/debate-ui-ux.json did not exist. The debate GUI audit was still running.
- No skeptic verdict exists for memory-ui-ux. I read MUI-01 and MUI-03 against the code only; MUI-04 and MUI-05 were not checked.
- No paid CLI was run, so the sandbox canary probe (can a debater call an operator MCP tool) is still open.
- No database was started. I trust R3 and R4 for the memory seam.
- I did not re-run the skeptic probes. I did not check the EXCH-02 claim that prebuilt_agents can mix Claude and Codex.
- Secrets in git history were classified by shape only (length and distinct characters). Whether they are still live can only be checked at the providers.
- I did not check agents_memory for defects between its own reviewers beyond the clusters named above.
- Debate GUI look and page-by-page audit: reviews/debate-ui-ux.json did not exist when this critic ran. The audit was still running. No finding on theme, contrast, mobile, keyboard or screen reader for gui/app.py.
- Skeptic verdicts for memory-ui-ux: there is no verdicts/memory-ui-ux.json. MUI-01 to MUI-05 (five High) are unverified. The coordinator total of 73 verdicts is 5 short of the 78 High and Critical findings.
- Medium and Low findings (95 and 20) were never checked by a skeptic, by design.
- Codex provider: never run. The codex CLI is not logged in on this host. Its command line, sandbox reach and timeout fix are unproven.
- Live Feishu: no webhook, long-poll or bot message was run against real Feishu. No credentials were available.
- A2A: the demo fleet was never started, tests/test_real_a2a.py was not run, and the public A2A spec was not compared (no network allowed).
- Deployment of agents_debate: the Docker image was not built, docker-compose.yml was not started, the systemd unit was never installed. The repo's own docs say the unit was never started under a real system manager.
- Deployment of agents_memory: the gate's image step was skipped by the coordinator; no reviewer started the compose stack. Restore, upgrade 0.2 to 0.3 and the retention job as am_maint were read, not run.
- Live RAGFlow: not run. The Workbench was reached only by pointing the gateway at a built dist. Script injection inside the vendored RAGFlow frontend was not checked.
- Multi-user behaviour: no test with two browsers, two accounts or two debates at once on the GUI. No load test.
- Real debates were small: 2 debaters, 1 round, model haiku, research off. The web research stage, the citation checker on live URLs, and the judge and early-stop LLM path were never run live.
- Real mail: no invite, magic-link or reset mail was sent in either language.
- Secrets: agents_memory git history was not scanned. Whether the leaked agents_debate credentials were rotated can only be checked at the providers.
- GitHub settings: CI results were read; branch protection and repository secrets were not inspected.
- Cost and speed: no measure of tokens or time per debate at the default size (3 agents, 5 rounds).
- Licences: AD LICENSE, AM LICENSE and NOTICE, and the vendored ragflow/ tree were not reviewed.
- This critic's own limits: I ran two pytest tests, one Python call of the environment filter and an import check of 39 example scripts. Everything else here is from reading the reviews and the code. I did not run claude, so the effect of the dropped login token on the real CLI is not proven here.
- AM docs/usage pages past their first sections: platform-deployment.md (744 lines), ragflow-tenants.md, ragflow-live-tests.md, acceptance.md, workspaces-and-annotations.md, the three upgrade guides, demo-media-runbook.md and the dated m7 record.
- AM docs/architecture/four-surface-parity.md body: it is marked a historical record, so I read only the header and did not check its 2026-09 line numbers.
- Chinese mirrors (README_zh.md in both repos) and the Feishu guides.
- Anything that needs a live service: no database, no servers, no containers, no paid model. Docker claims and `uv sync --locked` were not run.
- The LLM-judge branch of CRIT-DOC-02 was read, not run (it needs a model).
- Old plans, reviews and changelogs under docs/ in both repos were not checked for truth.
- An untracked folder docs/plans/2026-11-21-three-layer-rescue/ appeared in the AD tree at 17:18 during my run. I did not create it and did not read it.

## Keys no reviewer named

- `CLAUDE_CODE_OAUTH_TOKEN (from `claude setup-token`)`: Headless Claude login for a service account, container or shared debate server. Dropped by the child environment filter today (CRIT-COV-02).
- `GitHub repository admin rights and a gh login`: Fixing the failing 'secrets' check, setting branch protection, and the history rewrite that DSEC-01 needs.
- `Feishu developer console admin login; Firecrawl dashboard login`: Rotating the leaked app secrets and key (DSEC-01) and checking the event mode. Rotation cannot be done with the variables alone.
- `DOCMIND_ACCESS_KEY_ID, DOCMIND_ACCESS_KEY_SECRET`: Document parsing in agents_memory (scripts/test_docmind.py and the Docmind settings in config/secrets.env.example).
- `MYSQL_PASSWORD, MINIO_PASSWORD, REDIS_PASSWORD, ELASTIC_PASSWORD, RAGFLOW_SECRET_KEY, AM_RAGFLOW_SERVICE_EMAIL, AM_RAGFLOW_SERVICE_PASSWORD`: Starting the RAGFlow stack. The web gateway and the Workbench do not start without it (coordinator R7).
- `AM_AGENT_API_KEY, AM_AGENT_BASE_URL, AGENTS_MEMORY_AGENT_MODEL (with AGENTS_MEMORY_AGENT_MODE=llm)`: The model-backed mode of POST /am/v1/agent/messages, a feature with no finding in this review.
- `AM_PUBLIC_URL, a DNS name and a TLS certificate`: Letting people in different places reach one server; correct links in invite and magic-link mail; secure cookies.
- `Read access to the reimbursement app source`: Copying the reference design tokens (fonts, borders, shadows) instead of guessing them from screenshots.
- `RAGFLOW_LLM_API_KEY and OPENROUTER_CHAT_MODEL (agents_memory), as copied into MODERATOR_LLM_API_KEY and MODERATOR_LLM_MODEL by scripts/secrets.sh`: The debate moderator and judge model on any shell that sourced the memory repo's loader. No reviewer tied these two memory-layer settings to the debate judge.
- `OPENROUTER_API_KEY alone (agents_debate legacy path, orchestrator.py:351)`: The debate judge model without MODERATOR_LLM_PROVIDER. Needed to test the legacy branch, or to prove it is removed.

## Findings added by the critics

These rows are in the register under the ids below.

| ID | Severity | Where | Finding | Fix |
| --- | --- | --- | --- | --- |
| CRIT-CON-01 | High | `AD/agents_debate/providers/claude_code_provider.py:93` | PR #2 turned debater web search on by default, rewrote the test that pinned opt-in, and deleted the tool-deny sentence from the golden rules. The coordinator measured it (R9). No reviewer filed it: security reviewed the tree, testing called the changed tests stale. | Until the allow list sandbox lands, put the default back: `web_search: bool = False`, add "WebSearch" back to DEFAULT_DISALLOWED_TOOLS, make the CLI flag opt-in (`--web-search`), default DEBATE_WEB_RESEARCH to 0, default the GUI toggle to off, restore the opt-in test, and restore the deleted rule sentence in CLAUDE.md and AGENTS.md. If the owner wants search on by default, ship that in the same change as the allow list, never before it. (about 12 source lines, 1 test restored, 4 doc lines) |
| CRIT-CON-02 | Medium | `AD/.github/workflows/ci.yml:131` | The CI `secrets` job scans all git history with no baseline, so it cannot pass after the keys are rotated. Four reviewers say 'make the gate green first'; none of their fixes can do it. Security assumed testing owned the red job, testing assumed security did. | After rotation is recorded in I-001, add a reviewed baseline file of known history hits (`<blob id> <path>` rows) and make scan_history skip them; add one self-test that a blob outside the baseline still fails. The other choice is to rewrite history with git filter-repo and force-push; that is the owner's call and it breaks open clones and PR #2. Check the four docs/feishu_setup_guide.md hits first: by shape they look like placeholders. (about 12 lines in scripts/scan_secrets.py, 1 baseline file with 3 blob ids, 1 self-test) |
| CRIT-CON-03 | Medium | `AD/agents_debate/agents/human_agent.py:115` | A human debater seat reads the terminal of the server process. No GUI, API or Feishu user can hold a seat; they can only interrupt. With no terminal the seat records a fake 'skipped' speech every turn. Information-exchange listed it as a path, interfaces filed only the terminal clash, and both left it to the GUI audit. | HumanAgent takes its turn from the per-debate inbox that information-exchange proposes (message envelope with sender id and deadline). The terminal becomes one client of that inbox. Setup fails when a human seat is configured and no input channel is attached. (about 60 source lines and 2 tests (estimate; depends on the inbox design)) |
| CRIT-COV-01 | Medium | `AD/gui/app.py:668` | In the default GUI mode (no login proxy) a full browser refresh gives the user a new Streamlit session, and the running debate is bound to the old one. The user can no longer see, pause, stop or steer the debate, and it keeps running. user-journey lists the opposite as a strength ('A browser refresh does not lose a running debate'). | For runs with no proxy principal, prove ownership with an unguessable per-run owner token instead of the Streamlit session id: create `secrets.token_urlsafe(32)` in start_debate, store it in the runtime entry and in `st.query_params`, and accept it in owned_by_current_request with hmac.compare_digest. Keep the principal rule unchanged. Flip the assertion at tests/test_gui_hardening.py:958 and add one test for a wrong token. Long term this is replaced by real user sessions in the new design. (about 25 lines (gui/app.py about 15, tests about 10)) |
| CRIT-COV-02 | Medium | `AD/agents_debate/providers/claude_code_provider.py:28` | The allow list of environment variables for the Claude child process leaves out CLAUDE_CODE_OAUTH_TOKEN, CLAUDE_CONFIG_DIR and NO_PROXY. A server, container or systemd service that logs Claude in the headless way (a token in the environment, no browser) is reported as 'not logged in', and the same filtered environment is used for every speech. | Add "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR" and "NO_PROXY" to _CLAUDE_CHILD_ENV, and "NO_PROXY" to _CODEX_CHILD_ENV. Add one test like tests/test_codex_provider.py:41-46 that sets the names and reads them back. Document the token path in docs/DEPLOYMENT.md next to the systemd section. (about 20 lines (2 providers 4 lines, 1 test about 12, docs 4)) |
| CRIT-DOC-01 | Medium | `AM/scripts/secrets.sh:120` | The memory repo's settings loader turns on the debate judge model with RAGFlow's chat key. Its comment and the settings template say a blank provider turns it off; the code replaces a blank value with openrouter. The debate docs say this deployment has no such key on purpose. | In secrets.sh default the provider only when the variable is unset, so blank means off (`[ -z "${MODERATOR_LLM_PROVIDER+x}" ]`). Correct secrets.md:111. Add one blank-provider test in tests/test_secrets_derivation.py. Add one line to agents_debate CLAUDE.md and ENVIRONMENT.md: sourcing the memory repo's loader turns the judge model on. (about 3 script lines, 1 test of about 10 lines, 3 doc lines) |
| CRIT-DOC-02 | Medium | `AD/agents_debate/nodes/judge_node.py:70` | The docs promise that a human's words are never copied to shared memory. On the default no-key judge path, the first line (up to 140 characters) of a human debater's last statement is written to memory as a verified finding. | When building the text that goes to memory, replace the last-position line of agents with `agent_state.get("is_human")` by a fixed note such as '(human statement kept in the local archive only)'. For the LLM judge branch (judge_node.py:195) either drop human messages from the memory copy or change the docs to say a summary may include them. Add one test next to tests/test_memory_recall.py:175 that runs the judge with a human debater. (about 8 code lines and 1 test of about 20 lines) |
| CRIT-DOC-03 | Low | `AD/AGENTS.md:36` | AGENTS.md says the bare secret scan is the same check CI runs. CI runs three modes, and the history mode fails while the bare command passes. | Change AGENTS.md:36 to name the three commands CI runs, and say that `--history` is expected to fail until I-001 is closed. Mirror the line in CLAUDE.md and CONTRIBUTING.md, which do not mention the scan at all. (about 4 doc lines) |

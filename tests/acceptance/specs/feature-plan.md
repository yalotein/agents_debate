# Project acceptance plan

This file contains test requirements and acceptance criteria only. It contains no execution history, case statuses, deployment audit results, or credentials. The archived run reports are maintained outside the source repository.

## 1. Objective, scope, and non-negotiable verdict policy

The source requirements become three independent hard gates:

1. **Painless local deployment**: on a clean supported machine, a new user can follow only the public documentation to install, configure, run a first real debate, inspect the result, stop, and start again. The path must not depend on the author's cache, undocumented steps, private files, or source edits.
2. **Painless lightweight fully remote deployment**: the application, Claude Code debater processes, outputs, and optional memory connection all run remotely. The user's local machine needs only a browser or another explicitly supported client. Remote access must have TLS and access control; unauthenticated Streamlit and control endpoints must never be exposed directly.
3. **Real-machine evidence for every shipped feature**: every leaf feature exposed by README, README_zh, deployment/API documentation, CLI help, GUI pages, service routes, examples, or source must have reproducible evidence from the frozen release candidate.

Strict verdict rules:

- `PASS` means every action and assertion passed on the same frozen candidate and has resolvable evidence.
- `PARTIAL`, `FAIL`, `BLOCKED`, `NOT_RUN`, required `SKIP/XFAIL`, mock-only evidence, silent degradation, or evidence from an older revision fails the release gate. `PARTIAL` is used when linked evidence proves some scoped assertions but one or more case assertions, candidate-freshness requirements, or real-boundary requirements remain open.
- Unit tests, import success, a health check, a page opening, source presence, or a screenshot cannot replace real workflow acceptance.
- After a code, dependency, configuration, or documentation change, all affected cases must be rerun against the new candidate.
- A feature may be `OUT_OF_SCOPE` only after all public promises are consistently removed and the feature is explicitly moved to the roadmap. An advertised but unavailable feature remains blocking.
- No finite test plan can prove that software has no unknown bugs or will never receive a critical issue. This plan instead requires no known open release defect, current real evidence for every promise, honest published limitations, and reproducible evidence.


## 2. Product boundary

### 2.1 agents_debate scope

- Python package and public APIs: `agents_debate/`, `agents_debate.__main__`, and the console script.
- LangGraph debate engine, state, Moderator, Judge, Agent nodes, and termination conditions.
- Real provider CLI ProviderAgent calls, tool restrictions, process lifecycle, and recovery.
- CLI, Python API, the web app (the Vue app that `agents-debate serve` serves) and the Feishu bridge (`agents-debate bridge feishu`). Dated 2026-11-29 (wave N row N.2; I-099): this line named a Streamlit GUI, a Feishu webhook and Feishu long-polling, all deleted since: the GUI by plan row 6.5 (`d06dd2d`; section F below) and the webhook server with the long-polling client by plan row 5.6 (`2a6b2cb`).
- HITL interrupt, mention, pause, resume, stop, and ghost mode.
- Structured argument, round/evidence tags, URL/DOI extraction, and existence checks.
- JSON export, archives, refresh-time browsing, and error/abort export.
- No early stop (rescue row 3.6, decision B16); no model API key anywhere (the flow-control LLM was deleted in rescue row 3.2).
- Debate language (`en`/`zh`, left out: from the topic) for every system line, stage name and the judge's labels.
- The boundary integration with `agents_memory`.
- Source install, wheel/sdist, Docker/Compose claims, remote deployment, restart, upgrade, and restore.
- Configuration, logs, privacy, security, dependencies, licensing, secrets, the local gate (`scripts/gate_local.sh`), and GitHub Release artifacts. Dated 2026-11-29 (wave N row N.2; I-099): "CI" stood here; the repository has no CI (ruling F12).
- Every verifiable claim in README, README_zh, deployment/API/architecture docs, examples, changelog, and release notes.

### 2.2 agents_memory boundary

This acceptance treats `agents_memory` as a correct, complete external dependency with its own independent release process. It does not audit that repository's internals or deployment. It verifies only what `agents_debate` sends, receives, exposes, and does when the dependency fails:

- The debate product works without memory and never claims memory is enabled when it is not.
- A configured DSN without the sibling package produces a clear, actionable warning.
- The published `agents_memory` Python API can start an investigation, record findings/citations, close it, and recall across debates.
- Outbound tenant, user, investigation, topic, agent, stance, and citation fields are correct.
- Timeouts, unavailability, and malformed responses do not corrupt the debate or become false successes.
- GUI, CLI, and export accurately represent enabled, recalled, and degraded states.

Tests from the `agents_memory` repository do not count as `agents_debate` acceptance. Only a real boundary interaction counts.


## 4. Measurable deployment contracts

### 4.1 Painless local deployment

The primary support target is a clean **Linux x86_64 host with Python 3.13**. If public materials continue to imply macOS, Windows, another Python version, or Docker support, those platforms require real-machine acceptance; otherwise, remove the implication and state that they are unverified.

Acceptance contract:

- Start from a fresh clone or GitHub Release artifact without reusing the developer's venv, `.env`, Claude config, cache, or outputs.
- Every prerequisite has version, installation, and login checks.
- Provide one clear install path, one configuration template, one start command, and one health/preflight command.
- Core GUI, CLI, and Python API debates run without optional memory or Feishu credentials, and with no model API key.
- Missing Claude CLI, logged-out Claude, network failure, port conflict, unwritable output, and invalid configuration give actionable errors.
- A real two-agent minimum debate produces real speeches, a Judge conclusion, consensus, citation states, and a JSON archive.
- Completed archives survive application restart. In-flight recovery behaves exactly as documented and never simulates recovery.
- Install, start, stop, restart, and cleanup are repeatable without source edits or manual database surgery.

### 4.2 Lightweight fully remote deployment

Default topology:

```text
User browser
    | HTTPS + access control
    v
Remote reverse proxy or private-network ingress
    | loopback
    v
Streamlit + agents_debate + provider CLI sessions
    +-- persistent outputs
    +-- Anthropic/Claude Code network access
    +-- optional agents_memory public boundary
```

Acceptance contract:

- The user machine has no Python, Claude CLI, database, or agents_memory requirement; it uses a browser only.
- The host uses a non-root service identity, least-privilege file permissions, TLS, and authentication/private access. Control tokens never appear in URLs, logs, or frontend code.
- Streamlit and webhook bind to loopback by default. Public access is possible only through the tested ingress.
- Claude Code authentication survives service restart, has minimum permissions, and never enters the image, Git history, logs, or release artifacts.
- Initial platform budget is fixed before testing at **2 vCPU, 4 GiB RAM, and 20 GiB disk**, excluding agents_memory and long-term user data. Record cold start, first page, first speech, complete minimum debate time, idle/peak RSS, CPU, disk growth, and failure rate. If the target fails, publish the measured minimum instead of quietly widening “lightweight.”
- Test one and two concurrent debates. Higher concurrency is required only if publicly promised. Sessions, outputs, HITL, and provider processes must remain isolated.
- Verify service restart, host restart, near-full disk, and short upstream outages. No orphan Claude process or unbounded retry is allowed.
- A remote browser completes configure, start, live view, interrupt, pause/resume, stop, result, and archive workflows.

### 4.3 Docker decision

M0 must freeze one of these paths; the current contradiction is not allowed:

- **Path A (long-term recommendation)**: add provider CLI, safe credential mounting, correct environment variables, health/readiness, and persistent volumes. Docker/Compose then enters both local and remote acceptance, including a real containerized debate.
- **Path B (smaller release change)**: remove Docker-as-a-working-debate claims from deployment docs, examples, and release text. Keep an explicit GUI-shell/unsupported statement and use tested source/venv + systemd + reverse proxy for the remote path.

This plan defaults to Path B. Choosing Path A adds container authentication, image-layer, and real-debate hard gates.


## 6. Feature inventory and acceptance case families

The final denominator comes from M0's source/document inventory. These case families are the minimum and cannot be collapsed into one “works” result.

### A. Installation, packaging, and first use (I01-I12)

- I01 clean clone and README source install.
- I02 wheel/sdist build and install in a repo-external fresh venv; import every public module.
- I03 console script and `python -m agents_debate`: help, start, and error exits.
- I04 dependency boundaries for server, GUI, memory, and dev extras.
- I05 Python 3.13 floor and an actionable unsupported-version failure.
- I06 every `.env.example` variable matches code, docs, and deployment configuration.
- I07 core first run without optional credentials.
- I08 missing, logged-out, non-executable, and failed-version-probe behavior for README-defined CLI readiness; current authorized Codex CLI success. The README does not specify a minimum version, so no old-version compatibility promise is tested.
- I09 missing/read-only/full outputs, filename collision, and Unicode path.
- I10 repeat install/start and clean uninstall boundaries.
- I11 release/source archives do not need submodules, private paths, or untracked files.
- I12 copy-paste Quick Start succeeds in a clean environment; record elapsed time.

### B. Core debate state machine (E01-E18)

- E01/E02 real two-agent and four-agent debates.
- E03 opening, rebuttal, counter, additional, and closing progression.
- E04 fixed and shuffled order; per-round speaking counts.
- E05 mention priority without corrupting round accounting.
- E06 max-round termination.
- E07 retired: the overlap early stop was deleted (rescue row 3.6, B16).
- E08 retired with E07; a repetitive debate runs every round.
- E09 retired with E07.
- E10 retired: the flow-control provider was deleted (rescue row 3.2).
- E11 retired with E10.
- E12 Judge conclusion, disagreements, the round-vocabulary-overlap indicator (shown, never acted on), and sources.
- E13 no fabricated certainty when evidence is insufficient.
- E14 recursion limit scales with agents and rounds.
- E15 concurrent debate thread/message/conclusion/output isolation.
- E16 valid boundaries and readable validation for invalid config.
- E17 agent failure produces a partial transcript marked aborted/error.
- E18 graceful shutdown reaps every provider child process.

### C. Real Claude Code Provider (P01-P14)

- P01 authorized real CLI version/login preflight. For this pass, use Codex CLI per the owner's direction; do not invoke native Claude CLI. Record frozen-candidate preflight as a separate release gate.
- P02 independent real CLI session per agent with non-fixture output.
- P03 stance, role, topic, stage, history, and memory context in instructions.
- P04 real web research with verifiable URLs/DOIs.
- P05 denied Bash/Write/Edit/Task capabilities resist debate-text injection.
- P06 isolated scratch workspace and cleanup.
- P07 timeout kills the process group; no orphan/zombie process.
- P08 instant interrupt kill and ghost-output discard.
- P09 nonzero exit, no output, excessive output, invalid encoding, invalid contract.
- P10 circuit breaker closed/open/half-open/recovery.
- P11 bounded retry/backoff without duplicate speech submission.
- P12 stdout/stderr excludes credentials, internal prompts, and private data.
- P13 prompt injection cannot cross tool, file, or secret boundaries.
- P14 Codex is offered only where `AD_ENABLE_CODEX=1` is set and its read canary prints REFUSED on the host (rulings F35, F99), as the README advertises it. Dated 2026-11-29 (wave O row O.2; I-109): this said Codex "remains an explicit unsupported stub and is not advertised as working"; the Codex provider is written and offered on that condition (`agents_debate/providers/codex_provider.py`).

### D. HITL and message routing (H01-H16)

- H01 pause stops new speech at the next safe point.
- H02 resume without an injected message.
- H03 resume with a human argument in subsequent context.
- H04 stop terminates and creates an identifiable aborted archive.
- H05 interrupt during speech; measure kill latency and discard stale output.
- H06 interrupt while idle.
- H07 mentioning one agent schedules it next.
- H08 unknown/multiple/case/space/Chinese-name mentions.
- H09 Markdown, URL, code block, control character, and oversized human input.
- H10 ordering/idempotency of consecutive, concurrent, and duplicate commands.
- H11 pause-then-stop, stop-then-resume, and post-completion commands.
- H12 GUI controls.
- H13 retired: the legacy CLI's interactive command loop was deleted by plan row 5.6 (`2a6b2cb`); the CLI steers a debate with `agents-debate debates pause`, `resume`, `stop` and `say`. Dated 2026-11-29 (wave O row O.2; I-109).
- H14 positive and negative webhook control-token cases.
- H15 Feishu pause/resume/stop and mention.
- H16 browser sessions cannot control or attach to another debate.

### E. Structured argument, citation, and research (C01-C15)

- C01 speech conclusion/reason/round/evidence tag contract.
- C02 separate opening/rebuttal/counter/closing templates.
- C03 fenced YAML/JSON, multiple fences, surrounding prose, malicious nesting.
- C04 URL, DOI, title, snippet, and source-type extraction.
- C05 successful URL HEAD check.
- C06 ranged-GET fallback when HEAD is unsupported.
- C07 404, redirect loop, TLS error, timeout, slow stream, oversized response.
- C08 distinguish DOI format validation from actual resolution.
- C09 enforce the advertised per-debate probe cap.
- C10 disabling checks never displays “verified.”
- C11 green/yellow/red badges match the actual verification level.
- C12 SSRF boundary for private, loopback, and link-local URLs.
- C13 source deduplication, agent attribution, and complete export.
- C14 offline debate remains possible while research/check failure is explicit.
- C15 documentation distinguishes existence checks from factual verification.

### F. Real Streamlit GUI (W01-W22)

> Retired: these W cases were written for the Streamlit GUI, which plan row 6.5 removed. The Vue web app's browser checks are the tier-2 tests in `tests/web/` (two browsers on real services, every page in English and Chinese, light and dark, at 1440 and 390 wide).

- W01 Home, navigation, and initial state.
- W02 Configure 2-4 agents, name/stance/role, rounds, shuffle, termination.
- W03 duplicate name, empty/long topic, invalid agent count, refresh.
- W04 complete English/Chinese switch for fields, errors, and help.
- W05 Claude preflight and disabled start with an actionable reason.
- W06 real live stream, stage, speaker, round, and metrics.
- W07 pause/resume/stop/interrupt/mention workflow.
- W08 browser refresh behavior without confusing server cache with durable resume.
- W09 result conclusion, consensus, messages, resources, and status.
- W10 reopen completed/aborted/error archives.
- W11 corrupt, partial, and old-schema archive handling.
- W12 recalled memory and disabled/failure presentation.
- W13 Feishu configuration state with 0/1/2/4 bots.
- W14 two-browser session isolation.
- W15 two concurrent real debates in the GUI.
- W16 refresh/back/duplicate-tab behavior.
- W17 XSS/HTML/Markdown/link injection and sensitive-data rendering.
- W18 responsiveness and memory behavior during a slow debate.
- W19 main actions at 1280x720 and mobile-width layout.
- W20 no unexplained browser-console, network, or server-log errors.
- W21 demo video/screenshots match current UI and capability.
- W22 all docs state that GUI requires a source checkout.

### G. CLI, Python API, and examples (A01-A16)

- A01 retired: the legacy CLI's interactive mode (the wizard) was deleted by plan row 5.6 (`2a6b2cb`); a real debate from the CLI is `agents-debate run`. Dated 2026-11-29 (wave O row O.2; I-109).
- A02 retired: the legacy CLI's quick mode (`--quick`) was deleted by plan row 5.6 (`2a6b2cb`); `quick_debate()` (A08) and `examples/quick_start.py` (A09) stay. Dated 2026-11-29 (wave O row O.2; I-109).
- A03 retired: the legacy CLI's demo mode (`--demo`) was deleted by plan row 5.6 (`2a6b2cb`). Dated 2026-11-29 (wave O row O.2; I-109).
- A04 legal and illegal `--rounds` and `--seat` combinations on `agents-debate run`. Dated 2026-11-29 (wave O row O.2; I-109): this also named `--agents` and `--human`, flags of the legacy CLI deleted by plan row 5.6 (`2a6b2cb`); `run` takes a seat as `--seat NAME:STANCE:KIND[:AGENT_OR_MODEL]`, `human` being a kind.
- A05 EOF, Ctrl-C, SIGTERM, and non-TTY.
- A06 console script and module execution parity.
- A07 README Python example exactly as written.
- A08 `quick_debate()`.
- A09 `examples/quick_start.py`.
- A10 `examples/run_provider_debate.py`.
- A11 configuration errors never print secrets.
- A12 documented exception and return structures.
- A13 docs/api.md signatures/defaults match source.
- A14 every linked example receives an import/compile/smoke classification.
- A15 examples with cost/external effects have warnings and preflight/dry-run.
- A16 memory and Feishu semantics agree across CLI/examples. Dated 2026-11-29 (wave O row O.2; I-109): "flow LLM" also stood here; the flow-control LLM was deleted by plan row 3.2 (`ab4d1ad`; E10 above).

### H. Real Feishu tenant (F01-F20)

- F01 minimum real two-bot tenant; use the owner-selected configured bot count (three were tested).
- F02 webhook challenge.
- F03 correct verification/bot-specific token.
- F04 reject missing/wrong/cross-bot replayed token.
- F05 long-poll login, messages, pagination, reconnect.
- F06 one real debate over the owner-selected Feishu transport (long-poll for this deployment).
- F07 target-chat isolation.
- F08 normal, single/multiple bot, Chinese, and rich-text mentions.
- F09 event/message deduplication while preserving order.
- F10 no loop caused by the bot's own messages.
- F11 2-4 bot mapping without hard-coded wrong agent names.
- F12 text/card sending and oversized-message splitting.
- F13 bounded retry for 429, 5xx, network loss, expired token.
- F14 send failure is never recorded as success.
- F15 pause/resume/stop commands.
- F16 Feishu interrupt kills the active Codex CLI provider process used by the authorized deployment.
- F17 webhook root/health/status.
- F18 off-loopback control API requires authentication.
- F19 post-restart state/deduplication limitations are honest.
- F20 sanitize evidence and clean disposable local test artifacts; retain Feishu history; preserve persistent output archives unless the owner explicitly requests deletion.

### I. agents_memory interaction boundary (M01-M14)

- M01 no DSN: core debate unaffected; UI reports disabled.
- M02 DSN but no package: one clear warning, no false success.
- M03 invalid DSN/refusal/timeout: bounded failure and continued core debate.
- M04 start a real investigation through the public API.
- M05 each real speech writes a correct finding.
- M06 extracted sources write citation/provenance.
- M07 Judge completion closes the investigation with conclusion.
- M08 debate two recalls a random marker from debate one across investigations.
- M09 recalled context reaches the Claude instruction and has observable effect.
- M10 GUI shows only actual, same-tenant recalled items.
- M11 debate/thread/tenant isolation.
- M12 interrupted/partial memory write cannot appear fully successful.
- M13 recovery behavior matches the documented restart requirements.
- M14 docs describe only the verified boundary, not agents_memory internals as local features.

### J. Export, archive, and persistence (X01-X14)

- X01 automatic JSON export on normal completion; if automatic saving fails, Results warns and a successful manual retry export clears the stale warning.
- X02 partial export on stop, provider error, Ctrl-C, or service exit.
- X03 schema includes config, messages, stage/round, conclusion, consensus, resources, status.
- X04 citation verification and provenance survive export.
- X05 recalled-memory metadata follows the privacy contract.
- X06 Unicode, long topic, and safe filenames.
- X07 atomic write; partial JSON never appears as a valid archive.
- X08 concurrent filename collision resistance.
- X09 least-privilege archive permissions and no path escape.
- X10 completed archive survives refresh and process restart.
- X11 corrupt/unknown-version archive isolation.
- X12 observable retention/capacity growth and operations guidance.
- X13 back up outputs, restore on a clean instance, open results.
- X14 no API key, DSN password, Claude auth, or complete internal prompt in archives.

### K. Server, security, and privacy (S01-S24)

- S01 route-by-route auth matrix for webhook/status/control.
- S02 loopback/off-loopback binding and fail-closed behavior.
- S03 missing/wrong/rotated control token and log redaction.
- S04 Feishu token bound to bot ID.
- S05 request size, oversized fields, malformed JSON, unknown content type.
- S06 replay, duplicate event, concurrent controls.
- S07 citation SSRF, archive path traversal, Claude argv command injection.
- S08 prompt injection against deny list, scratch area, and host files.
- S09 XSS/HTML injection in Streamlit/export.
- S10 secret scan candidate tracked/untracked/ignored files.
- S11 secret scan full Git history and every public ref/tag.
- S12 secret scan wheel, sdist, source archive, and image/layers if shipped.
- S13 account-owner evidence that historical credentials are revoked/rotated.
- S14 blocking dependency/OS audit; each exception names CVE, impact, mitigation, expiry.
- S15 Python dependency inventory/SBOM and license catalog.
- S16 MPL-2.0 LICENSE, source obligations, notices, and package metadata.
- S17 non-root runtime and minimum file/credential permissions.
- S18 logs exclude secrets and private debate content.
- S19 provider children inherit only necessary environment variables.
- S20 public docs contain no private host/account/token/path or unsafe default.
- S21 DoS bounds for agents, rounds, input, concurrency, and citation probes.
- S22 trust boundaries from external data to prompt/log/archive.
- S23 a security failure never switches to a less secure configuration.
- S24 revoke and clean all temporary credentials/resources.

### L. Deployment, reliability, and operations (D01-D16)

- D01 clean Linux source/venv deployment through first real debate.
- D02 installed wheel/sdist engine/CLI/server; GUI only on the explicit source path.
- D03 deploy to the owner-selected existing remote host.
- D04 complete remote browser-only workflow.
- D05 TLS, access control/private ingress, loopback, non-root, firewall.
- D06 service/process restart: completed archive persists; in-flight limit matches docs.
- D07 host reboot starts service without false resume/duplicate debate.
- D08 Claude DNS/outage/429/5xx/auth failure and recovery.
- D09 controlled transient Feishu API failure and recovery against the real API.
- D10 agents_memory outage and recovery at this project's boundary.
- D11 near-full/read-only/write-failing outputs.
- D12 resource/isolation/completion for one and two concurrent real debates.
- D13 at least eight hours of operation with periodic real minimum debates; use 24 hours if claiming 24x7 readiness.
- D14 back up outputs/config/service definition and restore to a clean isolated application instance on the selected host.
- D15 upgrade from the previous public tag; rollback with readable archives.
- D16 rehearse stop, logs, health, capacity, and incident documentation exactly.


## 8. Defect and regression policy

- Each finding gets a stable ID, severity, user impact, reproduction, expected/actual result, evidence, root cause, fix commit, and regression set.
- P0/P1/P2 and any missing public promise block release. P3 may be deferred only when it does not affect correctness, security, deployment, or documentation truth and is explicitly disclosed.
- After a fix: run the minimal reproduction, module suite, affected cross-entry/deployment suites, and then the full frozen-candidate gates.
- Never rerun a flaky gate until it becomes green and discard the failure. Record first failure, frequency, and root cause; an unfixed release-gate flake is a FAIL.
- External rate limits/outages may explain `BLOCKED`, but do not create a PASS. Use a later window or a real alternate test tenant.
- Every temporary process, service, container, port, file, DB row, Feishu message/bot, and credential requires cleanup evidence.


## 9. Final release hard gates

> Dated 2026-11-29 (the lane's review of wave N, WN-2): this checklist and sections 1, 4.2, 6 (D, H and K) and F still name three things the tree no longer has, and a line that names one of them describes what was retired, not what a release is asked for. The Streamlit GUI is retired, removed by plan row 6.5 (`d06dd2d`; section F's note): "GUI source path" names no path to check, and the web app's evidence is the browser tests under `tests/web/`. The Feishu webhook server is retired, removed with Feishu long-polling by plan row 5.6 (`2a6b2cb`): "every advertised Feishu mode" is the one mode the tree has, the Feishu bridge (`agents-debate bridge feishu`, `docs/usage/feishu-bridge.md`), and the lines of section H that name a webhook challenge, a long-poll login or a webhook root are retired with it. "No unprotected public Streamlit/control/webhook" asks the same of what stands in their place: the web app that `agents-debate serve` serves, on loopback behind the ingress with TLS and access control (`docs/DEPLOYMENT.md`), the Feishu bridge, which listens on one route for Feishu's events and answers nothing that fails its signature or token check (`docs/usage/feishu-bridge.md`), and the runner, which opens no port.

The verdict may become `RELEASE_READY` only when all are true:

- [ ] Each of the three source requirements has frozen-candidate evidence.
- [ ] Every shipped leaf in the feature inventory and acceptance cases is PASS.
- [ ] Required cases have zero FAIL, BLOCKED, NOT_RUN, SKIP/XFAIL, or degraded substitute.
- [ ] Source install, wheel/sdist, GUI source path, and actual remote deployment pass on clean hosts.
- [ ] At least one complete local and one complete remote real provider-backed multi-agent debate pass.
- [ ] GUI, CLI, Python API, and every advertised Feishu mode have separate real evidence.
- [ ] HITL, citations, archive, and agents_memory interactions close end to end. Dated 2026-11-29 (wave O row O.2; I-109): "flow control" also stood here; the flow-control LLM was deleted by plan row 3.2 (`ab4d1ad`; E10 in section 6).
- [ ] Remote access has TLS and access control; no unprotected public Streamlit/control/webhook.
- [ ] Concurrency, upstream failure, restart, disk failure, backup/restore, upgrade/rollback, and soak gates meet thresholds frozen before execution.
- [ ] Candidate files/history/refs/wheel/sdist/image (if any) pass secret scan; historical credentials are revoked/rotated.
- [ ] Dependency vulnerabilities, SBOM, licenses, and supply-chain review have no blocker.
- [ ] README, README_zh, Quick Start, Deployment, API, Architecture, Examples, and Release Notes match actual behavior.
- [ ] The local gate is green on the target commit: `bash scripts/gate_local.sh`, which the pre-push hook (`scripts/hooks/pre-push`), when one is installed, runs before every push; dependency audit cannot silently pass as advisory. Dated 2026-11-29 (wave N row N.2; I-099): this said "GitHub CI is green on the target commit"; the repository has no CI, and ruling F12 reads a plan's CI job as the same step of the local gate.
- [ ] Evidence is sanitized; every link resolves; test results identify the candidate and scope accurately.
- [ ] Test resources are cleaned; release artifacts contain only explicitly selected tracked files.

If any item is unmet, the final report must say **DO NOT RELEASE**, list blockers, reproductions, and next actions, and must not weaken the gate to meet a date.


## 10. First execution sequence

1. Generate the complete source/document feature inventory and bilingual claim mapping.
2. Create `feature inventory and acceptance cases` with every result initialized to `NOT_RUN`.
3. Freeze Docker Path A/B and the remote topology; default to Path B.
4. In an isolated Python 3.13 environment, run the current tests, lint, build, and audit as a factual baseline before fixes.
5. Close installation, version, deployment-doc, environment-variable, and security P0/P1 blockers first.
6. Build authorized provider CLI CLI minimum-debate, browser, Feishu, and agents_memory boundary fixtures.
7. Execute each case family, fix defects, rerun affected gates, and write independent evidence.
8. Complete clean local deployment, then independent lightweight remote deployment.
9. Execute reliability, fault, security, history, and release-artifact audits.
10. Freeze a candidate SHA and rerun everything from clean environments. Create a GitHub Release only after every hard gate passes.

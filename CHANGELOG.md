# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Release-level history lives here; dated entries for individual changes live in [docs/changelogs/](docs/changelogs/README.md).

## [Unreleased]

Nothing since 0.2.0.

## [0.2.0] - 2026-12-04

Prepared as a candidate on 2026-11-30, read a second time to 2026-12-01, and released on the owner's
word on 2026-12-04: tagged `v0.2.0` on the branch `review/2026-11-21-three-layer-review`, on the commit that holds the release notes,
not yet merged into `main`: the merge of pull requests #3 and then #2, and any release of agents_memory, are the owner's
([I-121](docs/issues/README.md)), and the release is the owner's decision over the acceptance spec's `DO NOT RELEASE`
verdict, as its [notes](docs/release_notes_v0.2.0.md) say. The section holds everything since 0.1.0: the three-layer rescue (its [plan](docs/plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md)
and its [dated entries](docs/changelogs/README.md) from 2026-11-21 on, which hold each change
with its commit and its check) and what came before it on the same branch, the Codex provider
and the demo videos ([2026-11-14](docs/changelogs/2026-11-14-codex-and-ui.md),
[2026-11-16](docs/changelogs/2026-11-16-bilingual-demo.md)). What a person can do now and what
a 0.1.0 user must do are in [the release notes](docs/release_notes_v0.2.0.md).

### Added

- **A debate service with three generated faces.** Every capability is one function in one
  registry (`agents_debate/service/registry.py`, 51 capabilities): each is on the HTTP API
  under `/ad/v1`, 46 on the command line (`agents-debate`) and 22 are MCP tools
  (`agents-debate mcp serve`, over stdio and at `/ad/v1/mcp`), with one error catalogue in
  English and Chinese. A parity test holds the three faces to a golden file and a behaviour
  test plays one scenario through each. The in-process engine stays as the Python API.
- **Identity from agents_memory, and no account system of this package's own.** Every request
  asks agents_memory who the caller is, over its HTTP front door and with the caller's own
  credential (`agents_debate/identity.py`); membership is checked live on every transaction, so
  a removed member's next request is refused with no restart. Sign-in, workspaces, members,
  invites and access keys are capabilities on HTTP and the CLI; the web app signs in with a
  session cookie and through the links agents_memory mails. There is no standalone mode:
  `serve`, `runner` and `doctor` exit with a clear error when agents_memory or its database
  is unreachable.
- **A tenant store with row-level security.** Debates, speeches, turns, interventions,
  connected agents and their seat tokens, runners and results are rows of schema
  `agents_debate` in agents_memory's Postgres, behind row-level security that reads the caller
  from a context no caller can forge (`agents_debate/db.py`, `agents_debate/migrations/`:
  eight migrations, `0001` to `0009` with no `0004`, each with a rollback twin). `agents-debate provision`
  creates the roles (`ad_app`, `ad_runner`, `ad_migrate`) and the schema once;
  `agents-debate migrate` applies the migrations.
- **A runner that plays the agent CLIs.** `agents-debate runner` claims a queued debate with a
  lease, stores each accepted speech with a snapshot of the debate in one transaction, resumes a
  debate a dead runner left, and keeps at most two debates running for one workspace.
  `agents-debate serve --with-runner` hosts the API and a runner in one process, on loopback
  only; the API process alone never starts a debater.
- **Debaters that stay in their sandbox, and no model API key.** A debater's CLI starts in a
  scratch folder on an allow list of tools (`--tools WebSearch` when research is on,
  `--strict-mcp-config`, `--setting-sources ""`), so the operator's MCP servers, settings, hooks
  and permission rules stay out of it, and a read canary at start must be refused before the
  seat kind is offered. The judge is a seat on the debate's own CLI with web search off. One
  egress guard (`agents_debate/net/egress.py`) refuses loopback, private and reserved addresses
  for the link checker and the A2A client alike. Debate text, agent output and recalled memory
  are fenced as untrusted wherever they reach a prompt or a page, and
  `tests/test_no_model_api_surface.py` holds that the direct model API modules are gone and
  that no model API key name is in the product's code.
- **Four kinds of seat in one debate.** A `claude_code` seat the runner plays; a `connected`
  seat taken by an agent CLI on another machine or in another process, with a seat token that is
  shown once and stored hashed (`agents-debate seat`); a remote `a2a` seat over A2A's HTTP+JSON
  binding, its Agent Card fetched and pinned at registration and a changed card refused at start
  until an owner accepts it (`agents-debate agents register`); and a `human` seat a member takes
  in the browser or through the CLI (`agents-debate turns next`, `turns submit`), which replace the terminal human agent. Provider and model are chosen per seat.
- **Discussion protocol v2 and a result document.** A speech is prose and one fenced JSON
  footer (claims, replies to named claims, answers, open questions, sources); a broken footer is
  kept and marked, never fatal. The claim ledger holds the claims, replies, questions and blind
  spots of the debate and tells each seat what it must answer. Each cited source is reachable,
  grounded, contradicted or not checked. Every debate ends in a `debate-result/1` document: each
  seat's position, the claim map (agreed, contested, unanswered attacks, unexamined, conceded),
  the evidence table, open questions, blind spots, dissent, the method and the judge's synthesis
  with its confidence, or "no synthesis" with its reason. The same document on HTTP, the CLI
  (`agents-debate result show --format json|md`) and MCP, and the web app's report page.
- **A room people share.** Members follow a debate live over the event stream (server-sent
  events that resume after a reload from the last event received; `agents-debate debates watch`
  on the CLI), send a comment to the room or a question to one seat, which reaches that seat at
  its next turn boundary and never cuts a speech off, and steer it as the host: start, pause,
  resume and stop, the same on every face. Speeches, interventions and controls are stored as
  they happen, so a debate goes on when a browser closes or a runner dies.
- **Memory through agents_memory's front door.** agents_memory is reached only over its HTTP
  tool API, with the caller's own credential and a version handshake (`agents_debate/memory.py`,
  seven tools). At start a debate recalls up to three earlier debates by title, or by semantic
  search when the platform's index is healthy (waited for 1.5 s at most), never itself, fenced
  and labelled as unverified. A host publishes a finished debate once as a Debate Record with
  their own credential, and a second host gets the stored record. A follow-up (`from_debate_id`)
  recalls its parent first and carries the parent's open items; the report's Lineage tab shows
  the line of debates. Text a person wrote is published only when the host ticks `human_text`.
  One contract test (`tests/contract/test_memory_front_door.py`) runs in both repositories'
  gates against real services.
- **The web app** (`web/`: Vue 3, TypeScript, Vite, Pinia, vue-i18n, Tailwind and Reka UI, its
  API types generated from `/openapi.json`), served by `agents-debate serve` on the API's own
  origin: sign-in and the pages the mailed links open; workspaces, members, invites and access
  keys; the debate list, what is live now and the archive; a four-step create flow with the
  question and its decision brief first and a roster builder; the live room (the stream, the
  ledger's tabs, who is here, interventions, the host's controls, a human seat played from the
  browser and its turn form, a late joiner's catch-up card); the report with its transcript,
  lineage, publish and follow-up dialogs; the workspace's memory page; agents, remote agents and
  seat tokens; the Feishu Integrations page; settings. English and Chinese, light and dark,
  desktop and phone width.
- **The Feishu bridge, a client of the service.** `agents-debate bridge feishu --debate ID` is
  its own process: with a key a workspace owner issues it follows one debate through the event
  stream, posts each accepted speech and the result to the group, and answers each command with
  its result. The group's messages come back through one inbound route on the API (verification
  token and signature, an encrypt key required, a replay window, a body cap and deadlines). A
  workspace owner binds each Feishu sender to an agents_memory account (`agents-debate bridges
  bind`), so a message runs as that account and the API's own host check decides.
- **The Codex CLI provider, under the canary's verdict.** A `CodexProvider` with a read-only
  sandbox and a web search switch. A Codex seat is offered only where `AD_ENABLE_CODEX=1` is set
  and a Codex read canary prints REFUSED on the host: the runner, the service, the in-process
  engine and the connected seat each read that verdict and refuse the kind without it. No host
  has printed REFUSED yet ([I-082](docs/issues/README.md)), so no Codex seat runs anywhere today.
- **English and Chinese on every face.** The server's text catalogue
  (`agents_debate/locales/`, three files per language) and the web's (`web/src/locales/`, five
  per language) cover every screen, command, error and system line. The debate's own language
  follows its topic or `--language en|zh`, and `--lang` sets the terminal's. Both catalogues are
  held by tests.
- **A local gate in place of CI.** `bash scripts/gate_local.sh` runs the tier-1 suite, ruff,
  black, mypy, the web checks (frozen install, types, lint, unit tests, build, catalogue
  equality, API types), the secret scans, the dependency audit, the container audit and the
  wheel; `--tier 2` adds the tests that need a real Postgres, agents_memory and the built web
  app, on a throwaway stack. `scripts/hooks/pre-push` runs the gate's tier-1 steps before a push once installed; `--tier 2` is run by hand.
- **Two images from one `Dockerfile`.** `docker build -t agents-debate .` builds the API image
  (the API and the built web app, no agent CLI); `--target runner` builds the runner image
  (Alpine 3.24, the pinned native musl Claude Code CLI, a non-root user). `docker-compose.yml`
  runs the runner read-only, without capabilities and on its own network.
  `deploy/agents-debate.service.example` is the systemd unit, held by a test.
- **The rest of what is new since 0.1.0.** A shared decision brief for a debate (at most
  20,000 characters) and per-seat rules through the Python API (`AgentConfig.system_rules`);
  each speech's recorded search activity (disabled, observed, failed, or its source links),
  reported apart from citation status; `agents-debate import-archive`, which loads the JSON
  archives 0.1.0 wrote as ended debates; `agents-debate doctor`, which names the failing
  check's cause; two demo videos of the web app, one walk in English and one in Chinese with
  captions, about two minutes each, played by a scripted debater (`docs/assets/demo-video/`,
  recorded by `scripts/record_demo.sh`); `docs/user_guide.md` with its Chinese mirror;
  `scripts/live_proof.sh`, the acceptance proof of two browsers on one debate and of the three
  faces; and the three Chinese mirrors (`README_zh.md`, `docs/installation_zh.md`,
  `docs/user_guide_zh.md`) held to their sources by `tests/test_doc_mirrors.py`.

### Changed

- **One engine, no model API.** The direct model API stack, the flow-control model and every
  model key are deleted, with ten dependencies: debaters and the judge are agent CLIs. The judge
  runs on the debate's own CLI with web search off, reads each seat's final position, the
  evidence table and the blind spots, answers in a fixed synthesis shape, and is not asked for a
  verdict over a debate in which no speech was accepted.
- **Stages and termination.** Stages follow from the round count (blind opening,
  cross-examination, rebuttal, closing) and the first speaker rotates. A debate runs its rounds
  unless a person stops it or the claim ledger has settled; the vocabulary-overlap early stop is
  gone, and the adjacent-round vocabulary-overlap indicator stays in the result as what it is,
  not an agreement score.
- **Steering a debate.** In 0.1.0 a person typed to interrupt the current speaker or `@mention`ed
  an agent. Now a message waits for its seat's next turn boundary and rides inside that speech,
  so it costs the engine no step and cannot end a debate by exhaustion; the host's pause, resume
  and stop are compare-and-set controls with time and pause limits.
- **Settings and secrets.** The service and the runner read no `.env`: `scripts/gen_secrets.sh`
  makes `secrets.env` (mode 600) and `scripts/secrets.sh` exports it, building the three role
  connection strings from `AD_PG_ADDR`. The API takes `AD_DSN` and `AD_PLATFORM_URL`; the runner
  takes `AD_RUNNER_DSN` and the CLI's headless login. A repository `.env` is read by the two
  Python examples alone and names one variable, `DEBATE_DEBUG`. The configuration classes hold
  no secret field.
- **The quick start.** agents_memory comes first, because it is required and there is no
  standalone mode; then the clone, the install, the web build, `secrets.env`, `provision`,
  `migrate`, `serve --with-runner` and `doctor`. A 0.1.0 checkout is on `main`, which stays 0.1.0: in it `git fetch --tags && git checkout v0.2.0` moves it to the tag, published on 2026-12-04, then the install and the web build run again.
- **Docker.** The 0.1.0 image was a shell for the old GUI with no CLI for debaters. The two
  images above replace it, and `scripts/scan_container.sh` builds and scans both with Trivy.
- **The guides** were rewritten for this system: `README.md` and its mirror, the installation
  guide and its mirror, `docs/architecture.md`, `docs/api.md`, `docs/DEPLOYMENT.md`,
  `ENVIRONMENT.md`, `CONTRIBUTING.md`, `docs/agents_memory_integration.md`,
  `docs/usage/secrets.md`, the Feishu bridge guide, the live proof guide and the user guide.
- **Limits in one place.** The form, the service and the engine share them: at most 8 debaters
  and a 20,000-character brief, refused at Start before anything is queued; ten debates queued
  and two running for one workspace. The Python API's configuration caps what 0.1.0 took as it
  came: a round timeout of 600 seconds at most, a topic of 2,000 characters, 8 seats, and on a
  seat a name of 80 characters, a role of 3,000 and a model of 200; names are unique and none is
  `human`, `judge`, `moderator` or `system`. `DebateOrchestrator` takes `config` and
  `provider_type` alone: 0.1.0's `use_provider_agent`, `message_gateway`, `feishu_chat_id`,
  `feishu_bot_manager`, `bot_name_mapping` and `post_speech_delay` are gone.

### Removed

- The Streamlit GUI (`gui/`), its tests, its acceptance scripts and the `streamlit` dependency.
  The web app is the only GUI.
- The Feishu bots: the in-process Feishu agent stack, the webhook server and its control routes,
  and the long-polling client. A group follows one debate through the bridge, and a sender
  speaks as the account a workspace owner bound them to.
- The legacy CLI (`agents-debate legacy`: the command loop, the wizard, the quick and the demo
  modes) and `run.sh`. `agents-debate run` stands in.
- The terminal human agent, and the `@mention` syntax: a message is addressed when it is sent,
  to the room or to one seat.
- The agents that called a model API directly (`DebateAgent`, `PersonaAgent`), the model client
  (`utils/llm.py`) and the settings that fed them: `ai_provider`, `model` and `api_key` on
  `DebateConfig`, `temperature` and `is_human` on `AgentConfig`, and the `MemoryConfig` and
  `FlowControlConfig` classes. Unknown fields are an error, so a 0.1.0 configuration that names
  one of them is refused.
- Structured output (the optional YAML, TOML or JSON "conclusion-first" format) and the research
  report a debater could write before speaking (`enable_research`): both ran on the direct model
  API. A speech now carries its own JSON footer, every debate ends in the result document, and
  research is the debater CLI's own web search, on by default.
- The consensus and convergence termination conditions (`consensus_threshold`,
  `convergence_threshold`, `idle_rounds`, `enable_early_termination`) and speaker shuffling
  (`shuffle_speakers`, `shuffle_seed`). `TerminationConfig` keeps `max_rounds` and gains
  `early_stop`.
- The example scripts of those paths (34 files under `examples/`: the Feishu debates and
  long-polling probes, the mention, persona and structured-output demos, and the runs and checks
  of the old paths). `examples/quick_start.py` and `examples/run_provider_debate.py` remain.
- The guides of those paths: `docs/feishu_setup_guide.md`, `docs/FEISHU_MENTION_GUIDE.md`,
  `FEISHU_PERMISSIONS.md` and `LONGPOLL_STATUS.md`, with their screenshots.
- The memory database login: `AGENTS_MEMORY_DSN`, `utils/memory.py`, and the sibling
  `agents_memory` package installed beside this one. Memory is reached over HTTP only. The
  findings 0.1.0 wrote under tenant `agents_debate` are not read by 0.2.0: they stay in
  agents_memory's database unseen until the owner moves them once, with the statement in
  [the integration guide](docs/agents_memory_integration.md#rows-written-by-the-removed-direct-path),
  or leaves or drops them.
- The JSON archive writes of the old GUI (`outputs/debate_*.json`). The Python API returns its
  result and writes no file; `agents-debate import-archive` loads the old files.
- The vocabulary-overlap early stop.
- CI as the gate: this repository has no CI. The owner ruled on 2026-11-21 that the repository
  uses none; the workflow file under `.github/workflows/` is kept for reference, and the local
  gate (`scripts/gate_local.sh`, whose tier-1 steps the pre-push hook runs before a push once
  it is installed) is the gate.

### Fixed

- The three-layer review of 2026-11-21 reproduced twelve results of 0.1.0's tree by running
  code, and the plan that followed closed 47 of its 48 root causes with a commit and a check
  ([the register](docs/review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)).
  Among the results a user of 0.1.0 could meet: a debater started with the product's flags read
  a file outside its scratch folder; the fourth human interruption ended a debate with no
  conclusion; one process-wide message gateway lost messages and kept a stop for ever; memory
  stored the template conclusion as decided and a debate recalled itself; a failed CLI call
  became a speech instead of a failure.
- After the plan's waves, each wave and each later one was reviewed, and three whole-system
  reviews read everything again; each finding was fixed or has its row on
  [the board](docs/issues/README.md). By the register at the release: 1015 findings
  recorded since the review, 36 open, each with its row. The forty-eighth root cause, the credentials
  in git history, is closed on its code half and waits on the owner's rotation ([I-001](docs/issues/README.md)).

### Known limitations

- **The gate answers FAIL, for two items that are the owner's.** Its last recorded run with tier 2 is of 2026-12-01, on the tree of
  this version after the corrections of 2026-11-30 and 2026-12-01 to the release notes, the README and this file
  (documents, and one test) and after their records. `secrets-history` fails until the leaked keys are rotated (I-001),
  and the container audit is skipped with one tier-2 test failing while Docker's engine does not answer on the host that
  ran it (I-089). Every other step passed there: 1507 tests passed and 203 skipped in tier 1, 200 passed in tier 2, and
  the wheel imports cleanly as 0.2.0. The gate's tier 1 ran once more on 2026-12-03, on the tree of the release, and
  answered the same for its steps (1507 passed and 203 skipped in tier 1; the wheel imports cleanly as 0.2.0). The runs before it, of 2026-11-30 on this version's own commits before the
  corrections (1506 passed) and of 2026-11-29 on the tree `576c5d0` carries, answered the same; which tree each run is on
  is said in [the release notes](docs/release_notes_v0.2.0.md#known-open-items).
- **The local Claude Code seat of the live proof is not proven** (I-068): on the host that ran
  the proof a debater's CLI could not log in, and a scripted stand-in played that seat. Eight of
  the proof's nine clauses hold. The proof's last run is of 2026-11-26, with the script of
  `726ba45`; none is on this version's tree, and the live read canary has not printed REFUSED
  on it (its run of 2026-11-28 named no tree and answered INCONCLUSIVE).
- **Codex seats run nowhere** until a host's read canary prints REFUSED (I-082); by the
  provider's own account an ordinary logged-in host is expected to print LEAKED.
- **This version runs only against agents_memory's rescue branch**, the branch of its
  [pull request #16](https://github.com/yalotein/agents_memory/pull/16), which is open and not
  merged: no released version of agents_memory carries the changes this version needs. Both
  rest on the handoff's record: GitHub and the releases of agents_memory were not read here.
- **Not run:** the live Feishu group check (I-033), the headless run of the runner image and a
  real Linux systemd start (I-037), `agents-debate seat` from a second machine (I-060), a real
  remote agent behind the A2A seat (I-071), agents_memory's Workbench browser suite (I-090) and
  the recall case on a platform with a search index (I-086).
- **Python 3.13 and Linux: no run of the local gate is recorded for this tree, and no green run of the suite
  on that platform anywhere.** The recorded runs of the local gate on this version's trees, three with tier 2 and one of tier 1 alone, were all on macOS
  with CPython 3.14.7; this repository has no CI. Both images run Python 3.13 on Alpine (`python:3.13-alpine`): the
  runner image's one test last passed in the local gate of 2026-11-27, on the tree before this version's, and was not
  run on this version's tree (I-089); no test or script starts the API image, which is built and scanned only; and
  the headless run of the runner image, a real Linux systemd start and a run of the local gate on that platform are
  the owner's (I-037). Until a run of the local gate on Linux, or on Python 3.13, is recorded, take this version as shown on macOS with CPython 3.14 alone.
- The board's other open rows, each with its reason, are listed in
  [the release notes](docs/release_notes_v0.2.0.md#known-open-items).

## [0.1.0] - 2026-09-01

First release of the multi-agent debate platform. (Corrected 2026-10-05: the
`v0.1.0` git tag was created after the fact, not on this date. The section
below describes the tree at the 2026-09-26 hardening merge; two of its claims
were wrong and are struck through in the corrections that follow. Tag cut
2026-10-05 on the post-review tree: it also carries the 2026-10-04/05 review
fixes and the memory-recall + code-verified-citation features originally
earmarked for v0.2, so the tag is materially richer than this section.)

### Added

- **Multi-agent debate engine** — LangGraph state machine with moderator flow control, staged debate (opening → rebuttal → counter → closing), and multiple termination conditions (max rounds, consensus, convergence).
- **ProviderAgent architecture** — debate participants are full agent backends driven through the Claude Code CLI, with real browsing/citing ability; no LLM API keys required for debaters.
- **Streamlit web GUI** (`gui/app.py`) — topic setup with agent count and round controls, live debate streaming, pause/resume/stop, bilingual (EN/中文) interface.
- **Human-in-the-loop** — type mid-debate to interrupt the current speaker; `@mention` a specific agent to make it respond next.
- **Feishu group debates** — 2–4 bots per debate via webhook or long-polling; complete setup guide included.
- **agents_memory integration** — optional shared memory: each debate persists as an investigation (findings + claim provenance) via the official `MemoryRepo` API; agents receive earlier-argument context; auto-enabled by `AGENTS_MEMORY_DSN` and fail-safe when absent.
- **Research reports** — agents optionally generate a research report before speaking.
- **Structured output** — optional YAML/TOML/JSON "conclusion-first" debate format.
- **Exports** — every debate saved as JSON under `outputs/`.
- ~~**Docker deployment** — `Dockerfile` + `docker-compose.yml`.~~
  Corrected 2026-10-05: Docker is **not supported** in v0.1 — the image has no
  Claude Code CLI, so debates cannot run in it. The files ship as a GUI shell
  only; tracked in [docs/issues](docs/issues/README.md) (I-015).

### Fixed

- Rewrote the agents_memory client: the previous hand-written SQL targeted a nonexistent schema and never persisted anything. Now wraps the official `MemoryRepo` API with graceful degradation.
- Six latent `NameError`-class bugs found by static analysis (missing imports in termination/structured-output/Feishu paths, duplicated `__init__` disabling a deprecation warning, stale variables in the moderator router).

### Known limitations

- Only the `claude` CLI provider is implemented; Codex support is a stub.
- ~~Cross-debate memory recall is available via the API/CLI; GUI surfacing is
  planned for v0.2.~~ Corrected 2026-10-05 (M2): recall was not wired at that
  point. Re-corrected 2026-10-12: M5.1 (`3eb19e1`) wired recall end to end
  before the tag was cut — provider agents consume recalled findings, the GUI
  shows a memory-recall expander, acceptance in `tests/test_memory_recall.py`
  — so the `v0.1.0` tag ships cross-debate memory recall. The sibling-package
  requirement below still applies.
- Memory persistence requires the sibling `agents_memory` package installed
  alongside (see docs/agents_memory_integration.md); setting
  `AGENTS_MEMORY_DSN` alone is not enough.
- "Citations" are requested in prompts and format-checked by regex; no code
  fetches a link to verify it exists (see docs/resource_citations.md).

[Unreleased]: https://github.com/yalotein/agents_debate/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/yalotein/agents_debate/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/yalotein/agents_debate/releases/tag/v0.1.0

<div align="center">

# agents_debate

**Watch multiple AI agents argue and rebut — with you in the room.**

[![License: MPL-2.0](https://img.shields.io/badge/License-MPL--2.0-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/)
[![Built on LangGraph](https://img.shields.io/badge/Engine-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Claude Code](https://img.shields.io/badge/Agents-Claude%20Code-7c3aed)](https://claude.ai/code)
[![Codex CLI](https://img.shields.io/badge/Agents-Codex-7c3aed)](https://developers.openai.com/codex/cli)

[Quick Start](#-quick-start) · [What you get](#-what-you-get) · [How it works](#-how-it-works) · [Docs](docs/README.md) · [报告问题](docs/issues/README.md)

[中文文档](README_zh.md)

**📺 UI walkthrough:** [English demo (MP4)](docs/assets/demo-video/demo.en.mp4) · [中文演示 (MP4)](docs/assets/demo-video/demo.zh.mp4). A little over two minutes in the web app: sign in, set up a debate with an agent and a human seat, answer a duty from the turn form, read the result, publish it to memory, start a follow-up and read its line of debates. The agent's speeches are scripted for the demo; captions and interface text match each video's language, but for one English word in a stored line of the Chinese video. [What the videos show, and how to record them again](docs/assets/demo-video/README.md).

</div>

---

## 🤔 What is agents_debate?

**agents_debate** is an out-of-the-box **multi-agent debate platform**.
Give it a topic: multiple AI agents take stances, can use available research tools, rebut each other in structured rounds, and produce a conclusion with a round-vocabulary-overlap indicator — while you and your team watch the same room, send messages that reach the next speaker, or take a seat yourself. Vocabulary overlap is not a measure of agreement.

The one-line version:

> Ordinary "multi-agent discussions" talk past each other. agents_debate agents **actually argue** —
> they name and attack each other's points and tag every reason with its round and evidence source. You're in the meeting too: ask a seat a question, pause, or stop the debate.

You can use it as:

- 🗣️ **An AI opinion arena** — any topic, pro/con/neutral agents debate, with a conclusion and an adjacent-round vocabulary-overlap indicator (not an agreement score)
- 🔬 **Research with source citations** — debaters can use available search tools and are prompted to cite sources; URL checks report link reachability separately from citation format, not factual correctness ([status semantics](docs/resource_citations.md))
- 🧭 **Decision-focused setup** — add a shared decision brief so agents and the Judge can use your goals, constraints, and priorities
- 🛠️ **Per-seat controls** — each seat picks its agent CLI and model; fixed rules per seat are set through the Python API (`AgentConfig.system_rules`), with defaults from the built-in rules
- 🔎 **Recorded search activity** — each speech records whether search was disabled, observed, failed, or returned source links; links are not proof that a claim is supported
- 🧑‍🏫 **A teaching & critical-thinking tool** — watch a viewpoint get attacked, refined, and summarized
- 👥 **Shared debates** — run a debate on the debate API and everyone in the workspace follows it, steers it or takes a seat
- 💾 **Memory through the front door** — [agents_memory](https://github.com/yalotein/agents_memory) is reached only over its HTTP API, with your own sign-in; a debate recalls related earlier debates at its start, as fenced and labelled background; a host publishes a finished debate (one finding per ledger item, with its final state, speaker and stance) with their own credential

## ✨ Why agents_debate?

agents_debate focuses on moderated, structured debates. Its repository includes a debate
state machine, provider-backed agents, a Judge, the debate API with a runner, a web app
for live rooms, and the required [agents_memory](https://github.com/yalotein/agents_memory) integration.
The sections below describe the supported components and their setup boundaries; live
provider and external-service behavior depends on the configuration you supply.

## 🎁 What you get

### 1. Debate engine
- LangGraph state machine: stages follow from the round count — blind opening → cross-examination (4 rounds or more) → rebuttal → closing
- Moderator routing: the first speaker moves one seat each round
- Termination: the debate runs its rounds unless you stop it, or skips to its closing round once the claim ledger has settled (never on an empty ledger); Judge outputs a conclusion, while the result separately reports round-vocabulary overlap (not agreement)
- Debate language: `--language en|zh`, or left out it follows the topic (Chinese characters give `zh`); system lines, stage names and the judge's labels follow it; `--lang` sets the terminal's own language

### 2. Human control (Human-in-the-loop)
- Messages to the room: a comment to everyone or a question to one seat rides into the next speech of the seat it is for, fenced as data; it never cuts a speech off
- A seat for a person: a member takes a human seat and writes the speech in the browser or the terminal
- Pause / resume / stop: the host's controls; a stop ends the rounds at once and the judge writes no synthesis
- The same on every face: `debates pause|resume|stop` and `debates say` on the CLI, HTTP and MCP

### 3. Interfaces
- 🖥️ **Web app** ([`web/`](web/README.md), served by `agents-debate serve`): English and Chinese, light and dark, phone width; sign in with your agents_memory account; workspaces and members, the guided create flow with a seat builder, a live room many people share (the stream resumes after a reload), the report, agents and seat tokens
- ⌨️ **CLI, MCP & Python API**: `agents-debate run "topic"` and `agents-debate debates ...` against the debate API, the same capabilities as MCP tools; the [confirmed example](examples/quick_start.py) and Python API run a debate in-process

### 4. Memory & export
- [agents_memory](https://github.com/yalotein/agents_memory): the debate API talks to it over HTTP only (`AD_PLATFORM_URL`), with the caller's own credential; there is no memory database login and no agents_memory package to install. `agents-debate doctor` checks that the memory service speaks the seven tools this version calls. Recall at start runs on this front door with the starting host's credential, and so does publishing a finished debate (`agents-debate memory publish ID`, or at the end of `agents-debate run` unless `--no-publish`); the old direct-database path and its per-speech writes are gone.
- Debates on the debate API are stored in the workspace's tenant store, speech by speech; the report page exports Markdown and JSON. JSON archives written by earlier versions (`outputs/debate_*.json`) become ended debates with `agents-debate import-archive`. The Python API returns its result and writes no file

### 5. Deployment
- pip install from a clone, one command; self-hosted. The wheel ships the engine, the debate API and the runner (`pip install '.[server]'`); the web app is built from a source checkout (`pnpm -C web build`) and is in the Docker image
- Self-hosted: the API, the runner and the store run on your hosts. When enabled, the selected CLI sends debate prompts/transcripts to its provider (Anthropic or OpenAI); nothing is written to agents_memory until a host publishes a finished debate with their own credential. Text a person wrote (a human seat's claims and questions, the room's questions) and a verdict that may quote it stay out of shared memory unless the host includes `human_text` when publishing. agents_debate itself calls no model API.

## 🚀 Quick Start

### Prerequisites

- **[agents_memory](https://github.com/yalotein/agents_memory) (required — install and start first):** provides accounts, sign-in, workspaces, the Postgres database that hosts the `agents_debate` schema, and shared cross-debate memory. There is no standalone mode without `agents_memory`; `agents-debate serve`, `agents-debate runner` and `agents-debate doctor` exit with a clear error when `agents_memory` or its database is unreachable.
- **Python 3.13+** (and **Node 20+ with pnpm** for the web app)
- **[Claude Code CLI](https://claude.ai/code)** installed and logged in (drives the debaters and the judge; no model API key needed). A Codex seat runs only where a Codex read canary prints REFUSED on its host: see below

A debate runs every round unless a person stops it, or skips to its closing round once the claim ledger has settled (every footer parsed, nothing open; never on an empty ledger). The Judge always runs on the debate's own CLI with web search off; if it writes no readable verdict, the result says "no synthesis" instead of a template. The selected debater CLI must be installed and logged in. Live web research is enabled by default for CLI debaters and can be disabled with `--no-web-search`; Codex search does not grant file-write access beyond its read-only sandbox policy. Codex is offered only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host (ruling F35), because its sandbox blocks writes, not reads: the runner asks that canary when it starts and offers the kind only then, the service takes a Codex seat only while such a runner is live (`NO_RUNNER_FOR_KIND` otherwise), the in-process engine's `CodexProvider` (the Python API) asks it too before a debater starts, and `agents-debate seat --provider codex` asks it too before its loop, refused while it prints other than REFUSED (a connected seat's turn on the holder's machine, where the switch is set in the seat's own environment). `python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live` prints the verdict (0 REFUSED, 1 LEAKED, 3 INCONCLUSIVE); a Codex CLI that is not logged in gives INCONCLUSIVE, so no Codex seat runs until the owner logs Codex in and the host proves it holds. A process asks its canary once and keeps a REFUSED verdict for its life, so after a Claude Code or Codex CLI update, restart the runner and every `seat`: the updated CLI is asked again only then.

### Steps (install and start order)

```bash
# 1. Install, migrate and start agents_memory FIRST (required: Postgres + platform API)
#    Follow https://github.com/yalotein/agents_memory — ensure Postgres has agents_memory
#    migration 0026+ applied and the platform API answers at AD_PLATFORM_URL (default http://127.0.0.1:8009).
#    This version also needs recall_investigation's `with_items` argument: deploy agents_memory's
#    branch rescue/2026-11-21-memory-hardening (the branch of pull request #16); no release of
#    agents_memory carries what this version needs.

# 2. Clone and install agents_debate, and build the web app
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt
pnpm -C web install --frozen-lockfile && pnpm -C web build

# 3. Verify the debater engine. Its login is probed by one sandboxed call when a debate starts;
#    `claude auth status` reads settings a debater never loads.
claude --version

# 4. Generate secrets, point AD_PG_ADDR / AD_PLATFORM_URL at agents_memory, and provision/migrate once
./scripts/gen_secrets.sh
$EDITOR secrets.env                    # set AD_PG_ADDR and AD_PLATFORM_URL if not defaults
source scripts/secrets.sh
AM_PG_OWNER_DSN='postgresql://<owner>:<password>@127.0.0.1:5432/agents_memory' \
    agents-debate provision
agents-debate migrate

# 5. Start the API and a runner, then verify with doctor
agents-debate serve --with-runner      # loopback only: http://127.0.0.1:8010
# In another shell (after signing in with `agents-debate auth login` or setting AGENTS_MEMORY_API_KEY):
agents-debate doctor
```

Step 2's clone gives `main`, which is still 0.1.0 and carries this version only once the branch `review/2026-11-21-three-layer-review` is merged into it. In place of step 2's clone, once the tag is published: `git clone --branch v0.2.0 https://github.com/yalotein/agents_debate.git` (git refuses the folder `agents_debate` while a clone of `main` fills it, so remove that first), or, in a clone of `main`, `git fetch --tags && git checkout v0.2.0`, then the install. Until the tag is published, the same two commands with the branch `review/2026-11-21-three-layer-review` in place of `v0.2.0` give this version once the branch is pushed with it ([the release notes](docs/release_notes_v0.2.0.md#try-it), Where this version lives). Open **http://127.0.0.1:8010**, sign in with your agents_memory account, type the question and start the debate. See [docs/usage/secrets.md](docs/usage/secrets.md) for all environment details. For an in-process engine smoke run without the debate API, `python examples/quick_start.py --confirm-live` runs one debate in the current process.

**Resource limits:** at most 8 agents and 20 rounds per debate; topics are limited to 2,000 characters. A runner holds at most 20 debates at once and runs 2 CLI children at a time; a start queues the debate, and is refused only while the workspace already has 10 queued (`WORKSPACE_RUN_LIMIT`). Citation existence checks are capped at 4 probes per speech (4 concurrent) with a maximum 30-second connect/read timeout.

**How long it takes:** every speech is a full CLI-provider turn (the shipped
runner supports Claude Code, and Codex only where its read canary prints REFUSED); runtime depends on the provider, model, and
debate settings. Each accepted speech is stored as it lands, so a runner that dies is replaced
by another that finishes the debate.

<details>
<summary><b>Headless / programmatic</b></summary>

`agents-debate` is a client of the debate API: `agents-debate auth login|logout|whoami`, `workspaces`, `members`, `invites`, `keys`, `debates create|list|show|update|delete|export|events|watch|start|pause|resume|stop|say`, `agents`, `seats`, `turns`, `ledger show`, `result show --format json|md`, `memory publish`, `bridges bind|list|unbind`, `doctor`, `serve`, `runner`, `bridge feishu` and `mcp serve`; see [docs/api.md](docs/api.md). `agents-debate run "topic" --seat NAME:STANCE:claude_code ...` creates a debate, starts it, follows it, publishes it to memory (unless `--no-publish`) and prints the result; on your own machine `agents-debate serve --with-runner` hosts both the API and the runner (loopback only). Runs use real CLI-backed turns and may use the authenticated provider account's quota. The old wizard, quick and demo modes (`agents-debate legacy`) are gone. In-process, without the API:

```bash
python examples/quick_start.py --confirm-live --provider claude_code
```

```python
from agents_debate import AgentConfig, DebateConfig, DebateOrchestrator, TerminationConfig

config = DebateConfig(
    topic="Should we implement a 4-day work week?",
    agents=[
        AgentConfig(name="HR Expert", stance="support", role="Proponent"),
        AgentConfig(name="CFO", stance="oppose", role="Opponent"),
        AgentConfig(name="Tech Lead", stance="neutral", role="Technical Advisor"),
    ],
    termination=TerminationConfig(max_rounds=5),
)

orchestrator = DebateOrchestrator(provider_type="claude_code")
orchestrator.setup(config)
result = orchestrator.run_debate()
print(result["conclusion"])
```

</details>

<details>
<summary><b>Cross-debate memory (agents_memory, required)</b></summary>

The debate API reaches agents_memory only through its HTTP front door at
`AD_PLATFORM_URL`, with the signed-in caller's own credential. Nothing is
installed for it and no database login is configured. See
[docs/agents_memory_integration.md](docs/agents_memory_integration.md).

</details>

<details>
<summary><b>Docker: API and runner images</b></summary>

`Dockerfile` builds two hardened images: the default `api` target runs
`agents-debate serve` with the built web app (`pnpm -C web build` first) on
host loopback with no agent CLI; `--target runner` runs `agents-debate runner`
with the pinned native Claude Code CLI, no open port, and a headless CLI login
supplied at run time (`CLAUDE_CODE_OAUTH_TOKEN` or equivalent per ruling F18).
See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#docker).

</details>

## 🧠 How it works

```mermaid
flowchart TB
    subgraph client["Your entry points"]
        UI["Web app (Vue)"]
        CLI["CLI / MCP"]
    end
    API["Debate API<br/>agents-debate serve"]
    RUN["Runner<br/>agents-debate runner"]
    subgraph debate["agents_debate engine (LangGraph StateGraph)"]
        ORCH["DebateOrchestrator<br/>owns config · agents · graph"]
        AG["ProviderAgents (Claude Code / Codex CLI)<br/>research · argue · cite"]
        MOD["Moderator<br/>routing · stages"]
        TER["Termination (max rounds or stop)<br/>+ Judge on the debater CLI"]
        MEM["Memory front door<br/>(HTTP, caller's credential)"]
    end
    DB[("tenant store<br/>debates · events · speeches")]
    AM[("agents_memory<br/>findings + provenance")]

    UI --> API
    CLI --> API
    API --> DB
    RUN --> DB
    RUN --> ORCH
    ORCH --> AG
    AG --> MOD
    MOD --> TER
    ORCH --> MEM
    MEM --> AM
```

**Debater ≠ LLM call**: every debater turn runs through the debater's CLI (Claude Code; Codex only where `AD_ENABLE_CODEX=1` is set and its read canary prints REFUSED, ruling F35); available search tools depend on the provider and its configuration. Agents are prompted to search for supporting sources, and extracted citations get a bounded URL response check (HEAD with a one-byte ranged-GET fallback, 5s timeout, at most 4 probes per speech, a link past that or hit by a network error is "not checked", never failed; `AGENTS_DEBATE_CITATION_CHECK=0` disables) on top of regex format-checking — each source carries `verified` (URL responded, not fact-checked) and `format_valid` (well-formed locator). Search activity is reported separately from citation status. Full architecture in [docs/architecture.md](docs/architecture.md).

## 🧪 Tests

```bash
pytest tests/test_basic.py tests/test_memory_front_door.py    # hermetic suite
black agents_debate/ tests/                                    # formatting
ruff check agents_debate/                                      # lint
bash scripts/gate_local.sh --tier 2                            # the whole gate, with services
```

## 🗺️ Roadmap

- [x] v0.1 — ProviderAgent debates (GUI / CLI / Feishu), HITL interrupts, structured argumentation, agents_memory integration with cross-debate memory recall
- [x] Codex CLI provider — written, with its read canary (wave L row L.5); offered only where `AD_ENABLE_CODEX=1` is set and that canary prints REFUSED on the host (ruling F35), because its sandbox blocks writes, not reads
- [ ] 0.2.0 — release candidate, built on this tree and not tagged or released: the three-layer rescue, a debate service whose HTTP API, CLI and MCP server are generated from one registry, the web app in place of the Streamlit GUI, a runner that plays the agent CLIs, identity and memory through agents_memory ([what changed](CHANGELOG.md), [the notes](docs/release_notes_v0.2.0.md))
- [ ] Richer memory retrieval
- [ ] v1.0 — plugin API for custom providers/nodes, one-command Docker deploy, packaged releases

## 🌍 Community & support

- 📖 Full docs: [`docs/README.md`](docs/README.md)
- 🏗️ Architecture: [`docs/architecture.md`](docs/architecture.md) · API: [`docs/api.md`](docs/api.md)
- 📁 Repository map: Python package [`agents_debate/`](agents_debate/README.md) · web app [`web/`](web/README.md) · [`scripts/`](scripts/README.md) · [`tests/`](tests/README.md) · agent settings [`.claude/`](.claude/README.md) · GitHub metadata [`.github/`](.github/README.md)
- 🐛 Issues: search [GitHub Issues](https://github.com/yalotein/agents_debate/issues) first; security-sensitive reports must not contain credentials, private debate text, or raw authentication output

Contributions come from the Yalotein dev worker and collaborators. Workflow: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## ⚖️ License

[MPL-2.0](LICENSE)

<div align="center">

**If agents_debate is useful to you, give it a ⭐ so more people see it**

</div>

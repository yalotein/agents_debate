<div align="center">

# agents_debate

**Watch multiple AI agents argue and rebut — with you in the room.**

[![License: MPL-2.0](https://img.shields.io/badge/License-MPL--2.0-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/)
[![Built on LangGraph](https://img.shields.io/badge/Engine-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Claude Code](https://img.shields.io/badge/Agents-Claude%20Code-7c3aed)](https://claude.ai/code)
[![Codex CLI](https://img.shields.io/badge/Agents-Codex-7c3aed)](https://developers.openai.com/codex/cli)

[Quick Start](#-quick-start) · [What you get](#-what-you-get) · [How it works](#-how-it-works) · [📱 Feishu Guide](docs/feishu_setup_guide.md) · [Docs](docs/README.md) · [报告问题](docs/issues/README.md)

[中文文档](README_zh.md)

**📺 UI walkthroughs:** [English demo (MP4)](docs/assets/demo-video/demo.en.mp4) · [中文演示 (MP4)](docs/assets/demo-video/demo.zh.mp4). Both show a real Codex CLI debate about evaluating Kimi K3 as an in-house model candidate; live messages and source links scroll into view, followed by the completed result. Captions and interface text match each video's language.

</div>

---

## 🤔 What is agents_debate?

**agents_debate** is an out-of-the-box **multi-agent debate platform**.
Give it a topic: multiple AI agents take stances, can use available research tools, rebut each other in structured rounds, and produce a conclusion with a round-vocabulary-overlap indicator — while you can interrupt at any time (up to 50 interruptions per debate; later ones are refused). Vocabulary overlap is not a measure of agreement.

The one-line version:

> Ordinary "multi-agent discussions" talk past each other. agents_debate agents **actually argue** —
> they name and attack each other's points, tag every reason with its round and evidence source, and hand the mic to whoever @mentions them. You're in the meeting too, and you can bang the table anytime.

You can use it as:

- 🗣️ **An AI opinion arena** — any topic, pro/con/neutral agents debate, with a conclusion and an adjacent-round vocabulary-overlap indicator (not an agreement score)
- 🔬 **Research with source citations** — debaters can use available search tools and are prompted to cite sources; URL checks report link reachability separately from citation format, not factual correctness ([status semantics](docs/resource_citations.md))
- 🧭 **Decision-focused setup** — add a shared decision brief so agents and the Judge can use your goals, constraints, and priorities
- 🛠️ **Per-agent prompt controls** — inspect and edit each debater's fixed system rules in the GUI; defaults start from the built-in rules
- 🔎 **Visible search activity** — the live view reports whether search was disabled, observed, failed, or returned source links; links are not proof that a claim is supported
- 🧑‍🏫 **A teaching & critical-thinking tool** — watch a viewpoint get attacked, refined, and summarized
- 💬 **Feishu group debates** — agents run as group bots; members @ a bot to intervene
- 💾 **Debates with memory** — when [agents_memory](https://github.com/yalotein/agents_memory) is installed, configured, and reachable, debates are recorded as structured findings + evidence chains; write failures are non-fatal and may leave memory incomplete

## ✨ Why agents_debate?

agents_debate focuses on moderated, structured debates. Its repository includes a debate
state machine, provider-backed agents, a Judge, human-in-the-loop controls, and optional
integrations for Streamlit, Feishu, and [agents_memory](https://github.com/yalotein/agents_memory).
The sections below describe the supported components and their setup boundaries; live
provider and external-service behavior depends on the configuration you supply.

## 🎁 What you get

### 1. Debate engine
- LangGraph state machine: full stage progression — opening → rebuttal → counter → additional → closing
- Moderator routing: speaker rotation, optional shuffling, @mention priority jump
- Termination: the debate runs its rounds unless you stop it (no early stop); Judge outputs a conclusion, while the UI separately reports round-vocabulary overlap (not agreement)
- Debate language: `--language en|zh`, or left out it follows the topic (Chinese characters give `zh`); system lines, stage names and the judge's labels follow it; `--lang` sets the terminal's own language

### 2. Human control (Human-in-the-loop)
- Interrupt: send a message mid-debate to cut off the current speech (process-group kill + ghost-mode discard)
- @mention: promote a specific agent to speak next, carrying your question
- Pause / resume / stop: full debate lifecycle controls
- Feishu commands: `/pause`, `/resume` to continue without extra input, `/resume <message>` to continue with input, and `/stop`

### 3. Three interfaces
- 🖥️ **Streamlit web UI**: bilingual (EN/中文), live streaming, archive survives page refreshes; Home + Configure + Live + Results + Feishu pages
- Configure the debater CLI, shared decision brief, and each agent's editable system rules; web search can be toggled in advanced settings
- 💬 **Feishu groups**: 2–4 bots per debate, webhook / long-polling, [illustrated setup guide](docs/feishu_setup_guide.md)
- ⌨️ **CLI & Python API**: install the package to use `agents-debate legacy --quick "topic"` (and `agents-debate debates ...` against the debate API); the [confirmed example](examples/quick_start.py) and Python API are also available

### 4. Memory & export
- [agents_memory](https://github.com/yalotein/agents_memory) integration: needs the sibling package installed alongside plus `AGENTS_MEMORY_DSN`; failures do not stop the debate but may leave records missing. v0.1 supports finding writes and later recall when the service is healthy (the GUI shows recalled context); richer retrieval is v0.2. For multi-user GUI deployments, configure a trusted authenticated proxy identity header and stable server-side HMAC secret; the GUI uses it for per-user memory, live-run ownership, and archive directories, fails closed if the identity is missing, and disables the tenant-only semantic index. Do not expose the GUI publicly until the authenticated HTTPS proxy is configured. CLI/Feishu use their configured `tenant`/`user` scope.
- Completed debates are automatically archived as JSON (`outputs/`) when storage is writable, and browsable in the UI; if saving fails, Results warns and lets you retry export

### 5. Deployment
- pip install from a clone, one command; self-hosted. The wheel ships the engine and webhook server (`pip install agents-debate[server]`); the Streamlit GUI runs from a source checkout (`gui/` is not packaged)
- Self-hosted: the app and local archives run on your machine. When enabled, the selected CLI sends debate prompts/transcripts to its provider (Anthropic or OpenAI); agents_memory writes extracted findings/evidence from AI-controlled agent speeches to its configured database. HumanAgent/HITL text stays in the local debate archive and is not copied to shared memory. agents_debate itself calls no model API.

## 🚀 Quick Start

### Prerequisites

- Python 3.13+
- [Claude Code CLI](https://claude.ai/code) or [Codex CLI](https://developers.openai.com/codex/cli) installed and logged in (drives the debaters and the judge; no model API key needed)

A debate has no early stop: it runs every round unless a person stops it. The Judge always runs on the debate's own CLI with web search off; if it writes no readable verdict, the result says "no synthesis" instead of a template. The selected debater CLI must be installed and logged in. Live web research is enabled by default for CLI debaters and can be disabled with `--no-web-search`; Codex search does not grant file-write access beyond its read-only sandbox policy. Codex debaters are off unless `AD_ENABLE_CODEX=1`: that sandbox blocks writes, not reads, so enable Codex only on a runner where it cannot read anything private.

### Three steps

```bash
# 1. Clone and install
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt

# 2. Verify the debater engine
claude --version
claude auth status

# 3. Launch the web UI
streamlit run gui/app.py --server.address 127.0.0.1 --server.port 8501
```

Open **http://localhost:8501** — type a topic, hit 🚀 开始辩论. The self-hosted GUI opts out of Streamlit usage statistics by default.
The GUI is available from this source checkout; `gui/` is not included in the wheel or sdist.

**Resource limits:** at most 6 agents and 20 rounds per debate; topics are limited to 2,000 characters. A process runs at most 2 debates at once; additional starts are rejected. Citation existence checks are capped at 8 probes per debate (4 concurrent) with a maximum 30-second connect/read timeout.

**How long it takes:** every speech is a full CLI-provider turn (the shipped
integration supports Claude Code and Codex); runtime depends on the provider, model, and
debate settings. The archive lands in `outputs/` when it finishes; a
crash mid-debate still exports the transcript so far, tagged `aborted`.

<details>
<summary><b>Headless / programmatic</b></summary>

The installed console command keeps the old modes under `agents-debate legacy` until the debate runner ships: an interactive flow (`agents-debate legacy`), a quick flow (`agents-debate legacy --quick "Should we adopt a four-day work week?" --rounds 1 --provider claude_code`), and a live preset-topic demo (`agents-debate legacy --demo`). The rest of the tree (`agents-debate auth login|logout|whoami`, `workspaces`, `members`, `invites`, `keys`, `debates create|list|show|update|delete|events|start|pause|resume|stop|say`, `doctor`, `serve`, `mcp serve`) talks to the debate API; see [docs/api.md](docs/api.md). Use `--provider claude_code|codex` with any CLI mode (Codex is refused unless `AD_ENABLE_CODEX=1` is set); live web research is on by default and `--no-web-search` turns it off. These modes run real CLI-backed turns and may use the authenticated provider account's quota. Quick mode accepts multiple `--agents name:stance:role:ai|human[:claude_code|codex]` values in one option (the optional last field picks that seat's CLI; `--provider` is the default for seats and the CLI the judge runs on) and repeatable `--human name:stance` options. A bare topic (`agents-debate legacy "topic"`) also runs quick mode. Options are never abbreviated: an unknown or misspelt option, or closed input in the wizard, exits 2 without starting a debate. The wizard and demo check the CLI before they ask anything; when a human debater is seated, the wizard's `/pause` `/resume` `/stop` prompt stays off so only one reader uses the terminal.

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
<summary><b>Optional: Feishu group debates</b></summary>

Create 2–4 custom apps on [open.feishu.cn](https://open.feishu.cn/) (each = one debate bot), grant the `im:message` scopes, fill `FEISHU_APP_ID_1..4` into `.env`, then:

```bash
python examples/feishu_debate.py longpoll --confirm-live
```

Set `DEBATE_PROVIDER=codex` and `AD_ENABLE_CODEX=1` to have the Feishu transport use the Codex CLI (Codex is refused without `AD_ENABLE_CODEX=1`); the default is `claude_code`. Live web research is on by default; set `DEBATE_WEB_RESEARCH=0` to disable it. Codex still runs in a read-only workspace sandbox.

Illustrated step-by-step guide (a screenshot for every click): **[docs/feishu_setup_guide.md](docs/feishu_setup_guide.md)**. The 📱 Feishu page in the web UI also auto-detects your config state.

</details>

<details>
<summary><b>Optional: cross-debate memory (agents_memory)</b></summary>

```bash
# Prerequisite: the sibling agents_memory package, installed alongside
# (pip install -e /path/to/agents_memory) — the DSN alone is not enough.
pip install sqlalchemy "psycopg[binary]"
# Replace <password> with a password for your local agents_memory database.
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:<password>@localhost:5432/agents_memory' >> .env
```

Both the sibling package and a working DSN are required. Without either,
debates run unchanged. When enabled, each debate
persists as structured findings + citation provenance, and later debates
recall those findings (the GUI shows what memory recalled). See
[docs/agents_memory_integration.md](docs/agents_memory_integration.md).
Important: optional semantic-index recall is tenant-scoped and shared by users
in the same tenant; it does not enforce per-user privacy within that tenant.

</details>

<details>
<summary><b>Docker: not supported yet</b></summary>

The image does not ship an authenticated debater CLI, so debaters cannot run inside
it and the GUI's Start button stays disabled. `Dockerfile` and
`docker-compose.yml` are kept for the GUI shell only. Run the pip path above
instead; tracked in [issues](docs/issues/README.md).

</details>

## 🧠 How it works

```mermaid
flowchart TB
    subgraph client["Your entry points"]
        UI["Streamlit Web UI (8501)"]
        FS["Feishu group (2-4 bots)"]
        CLI["CLI / Python API"]
    end
    subgraph debate["agents_debate (LangGraph StateGraph)"]
        ORCH["DebateOrchestrator<br/>owns config · agents · graph"]
        AG["ProviderAgents (Claude Code / Codex CLI)<br/>research · argue · cite"]
        MOD["Moderator<br/>routing · interrupts · stages"]
        TER["Termination (max rounds or stop)<br/>+ Judge on the debater CLI"]
        MEM["MemoryClient<br/>→ agents_memory"]
    end
    DB[("outputs/*.json<br/>debate archives")]
    AM[("agents_memory<br/>findings + provenance")]

    UI --> ORCH
    FS --> ORCH
    CLI --> ORCH
    ORCH --> AG
    AG --> MOD
    MOD --> TER
    ORCH --> MEM
    ORCH --> DB
    MEM --> AM
```

**Debater ≠ LLM call**: every debater turn runs through the selected Claude Code or Codex CLI; available search tools depend on the provider and its configuration. Agents are prompted to search for supporting sources, and extracted citations get a bounded URL response check (HEAD with a one-byte ranged-GET fallback, 5s timeout, at most 8 probes per debate; `AGENTS_DEBATE_CITATION_CHECK=0` disables) on top of regex format-checking — the UI shows 🟢 URL responded (not fact-checked) / 🟡 format checked only (not fetched) / 🔴 malformed locator per source. Search activity is reported separately from citation status. **Interrupt ≠ wait**: process-group kill + ghost mode means the human voice always wins. Full architecture in [docs/architecture.md](docs/architecture.md).

## 🧪 Tests

```bash
pytest tests/test_basic.py tests/test_memory_integration.py   # hermetic suite
black agents_debate/ gui/                                      # formatting
ruff check agents_debate/                                      # lint
```

## 🗺️ Roadmap

- [x] v0.1 — ProviderAgent debates (GUI / CLI / Feishu), HITL interrupts, structured argumentation, agents_memory integration with cross-debate memory recall
- [x] Codex CLI provider — local authenticated CLI, read-only sandbox
- [ ] v0.2 — richer memory retrieval
- [ ] v1.0 — plugin API for custom providers/nodes, one-command Docker deploy, packaged releases

## 🌍 Community & support

- 📖 Full docs: [`docs/README.md`](docs/README.md)
- 🏗️ Architecture: [`docs/architecture.md`](docs/architecture.md) · API: [`docs/api.md`](docs/api.md)
- 📱 Feishu setup (illustrated): [`docs/feishu_setup_guide.md`](docs/feishu_setup_guide.md) · permissions: [`FEISHU_PERMISSIONS.md`](FEISHU_PERMISSIONS.md) · long-polling status: [`LONGPOLL_STATUS.md`](LONGPOLL_STATUS.md)
- 📁 Repository map: Python package [`agents_debate/`](agents_debate/README.md) · web UI [`gui/`](gui/README.md) · [`scripts/`](scripts/README.md) · [`tests/`](tests/README.md) · agent settings [`.claude/`](.claude/README.md) · CI [`.github/`](.github/README.md)
- 🐛 Issues: search [GitHub Issues](https://github.com/yalotein/agents_debate/issues) first; security-sensitive reports must not contain credentials, private debate text, or raw authentication output

Contributions come from the Yalotein dev worker and collaborators. Workflow: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## ⚖️ License

[MPL-2.0](LICENSE)

<div align="center">

**If agents_debate is useful to you, give it a ⭐ so more people see it**

</div>

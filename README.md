<div align="center">

# agents_debate

**Watch multiple AI agents argue, rebut, and converge — with you in the room.**

[![License: MPL-2.0](https://img.shields.io/badge/License-MPL--2.0-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/)
[![Built on LangGraph](https://img.shields.io/badge/Engine-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Powered by Claude Code](https://img.shields.io/badge/Agents-Claude%20Code-7c3aed)](https://claude.ai/code)

[Quick Start](#-quick-start) · [What you get](#-what-you-get) · [How it works](#-how-it-works) · [📱 Feishu Guide](docs/feishu_setup_guide.md) · [Docs](docs/README.md) · [报告问题](docs/issues/README.md)

[中文文档](README_zh.md)

**📺 Watch agents_debate in 3 minutes** (two full debates: IL11/IL6 drug design for immune aging, Kimi architecture — home → configure → live debate → @interrupt → structured speech → results):

![agents_debate demo video](docs/assets/demo-video/demo.mp4)

</div>

---

## 🤔 What is agents_debate?

**agents_debate** is an out-of-the-box **multi-agent debate platform**.
Give it a topic: multiple AI agents take stances, research real sources, rebut each other in structured rounds, a moderator drives the agenda, and the room converges on a conclusion with a consensus score — while you can interrupt at any time.

The one-line version:

> Ordinary "multi-agent discussions" talk past each other. agents_debate agents **actually argue** —
> they name and attack each other's points, tag every reason with its round and evidence source, and hand the mic to whoever @mentions them. You're in the meeting too, and you can bang the table anytime.

You can use it as:

- 🗣️ **An AI opinion arena** — any topic, pro/con/neutral agents debate instantly, conclusions carry a consensus score
- 🔬 **A source-traceable research assistant** — every claim comes from real retrieval (papers / articles / data) with DOI or links
- 🧑‍🏫 **A teaching & critical-thinking tool** — watch a viewpoint get attacked, refined, and summarized
- 💬 **Feishu group debates** — agents run as group bots; members @ a bot to intervene
- 💾 **Debates with memory** — connect [agents_memory](https://github.com/yalotein/agents_memory) and every debate persists as structured findings + evidence chains

<!-- 📸 Screenshots are real; replace anytime -->
| Home | New debate |
|---|---|
| ![home](docs/assets/home.png) | ![configure](docs/assets/configure.png) |
| **Live debate: real-time stream + pause/resume/stop** | **@interrupt: your message enters the stream, the named agent takes over** |
| ![live](docs/assets/live-debate.png) | ![hitl](docs/assets/live-hitl.png) |

## ✨ Why agents_debate?

Multi-agent frameworks each have their strengths, but most of them give you **orchestration
building blocks** — you still have to build the debate itself. agents_debate is a **finished
debate product**: full agent debaters, a moderated structured argument, judged conclusions,
and human interrupts that land in seconds — ready to run in your terminal, your browser,
or your Feishu group.

| Feature | [AutoGen](https://github.com/microsoft/autogen) | [CAMEL](https://github.com/camel-ai/camel) | [ChatDev](https://github.com/OpenBMB/ChatDev) | [MetaGPT](https://github.com/FoundationAgents/MetaGPT) | **agents_debate** |
|---|:---:|:---:|:---:|:---:|:---:|
| Multi-agent role-play / orchestration | ✅ | ✅ | ✅ | ✅ | ✅ |
| Ready-to-run debate product (no custom code) | ❌ bring your own | 🟡 role-play scripts | 🟡 dev-pipeline only | 🟡 dev-pipeline only | ✅ topic in, conclusion out |
| Full agent debaters (real web research + existence-checked citations) | 🟡 tools optional | ❌ | 🟡 code tools only | 🟡 code tools only | ✅ Claude Code CLI sessions |
| Structured argumentation contract (conclusion → reasons → round+evidence tags) | ❌ | ❌ | ❌ | ❌ | ✅ required by prompt |
| Real-time human interrupts (instant kill + ghost mode) | ❌ | ❌ | ❌ | ❌ | ✅ |
| Judged conclusion + consensus score | ❌ | ❌ | 🟡 code review only | 🟡 code review only | ✅ |
| Configurable flow-control LLM (early-stop + summary) | ❌ | ❌ | ❌ | ❌ | ✅ any provider, no debater keys |
| Cross-debate memory integration | ❌ | ❌ | ❌ | ❌ | ✅ [agents_memory](https://github.com/yalotein/agents_memory) |
| Ready-to-use web UI + IM (Feishu) integration | ❌ | ❌ | 🟡 logs only | 🟡 logs only | ✅ bilingual UI + Feishu bots |
| Fully self-hosted | ✅ | ✅ | ✅ | ✅ | ✅ |

> 🟡 = partial / requires extra work. AutoGen, CAMEL, ChatDev and MetaGPT are all excellent
> frameworks. The positioning difference: **they give you the parts to assemble a
> conversation; agents_debate gives you the debate** — structured, judgeable, interruptible,
> and integrated with memory, ready to run.

## 🎁 What you get

### 1. Debate engine
- LangGraph state machine: full stage progression — opening → rebuttal → counter → additional → closing
- Moderator routing: speaker rotation, optional shuffling, @mention priority jump
- Multiple termination conditions: max rounds / consensus / convergence; Judge outputs a conclusion + consensus score
- Optional flow-control LLM: intelligently judges "have opinions converged enough to stop early"

### 2. Human control (Human-in-the-loop)
- Interrupt: send a message mid-debate to cut off the current speech (process-group kill + ghost-mode discard)
- @mention: promote a specific agent to speak next, carrying your question
- Pause / resume / stop: full debate lifecycle controls

### 3. Three interfaces
- 🖥️ **Streamlit web UI**: bilingual (EN/中文), live streaming, archive survives page refreshes; Home + Configure + Live + Results + Feishu pages
- 💬 **Feishu groups**: 2–4 bots per debate, webhook / long-polling, [illustrated setup guide](docs/feishu_setup_guide.md)
- ⌨️ **CLI & Python API**: `python examples/quick_start.py` or a 10-line script

### 4. Memory & export
- [agents_memory](https://github.com/yalotein/agents_memory) integration: needs the sibling package installed alongside plus `AGENTS_MEMORY_DSN`; auto-degrades on failure. v0.1 persists findings and recalls them into later debates (the GUI shows the recalled context); richer retrieval is v0.2
- Every debate auto-archived as JSON (`outputs/`), browsable in the UI

### 5. Deployment
- pip install from a clone, one command; self-hosted. The wheel ships the engine and webhook server (`pip install agents-debate[server]`); the Streamlit GUI runs from a source checkout (`gui/` is not packaged)
- Self-hosted: the app, transcripts and memory stay on your machine. Debaters are Claude Code CLI sessions, so debate text does reach Anthropic; an optional flow-control LLM reaches whichever provider you configure.

## 🚀 Quick Start

### Prerequisites

- Python 3.13+
- [Claude Code CLI](https://claude.ai/code) installed and logged in (drives the debaters; no LLM API keys needed)

### Three steps

```bash
# 1. Install (this is a private Yalotein repo — the dev worker usually
#    already has the checkout; clone is for collaborators with access)
cd /path/to/agents_debate            # or: git clone git@github.com:yalotein/agents_debate.git
pip install -r requirements.txt

# 2. Verify the debater engine
claude --version

# 3. Launch the web UI
streamlit run gui/app.py --server.port 8501
```

Open **http://localhost:8501** — type a topic, hit 🚀 开始辩论.

**How long it takes:** every speech is a full Claude Code CLI turn —
roughly 1–5 minutes each — so a typical debate (2–4 agents, 3–5 rounds)
runs 15–60 minutes. The archive lands in `outputs/` when it finishes; a
crash mid-debate still exports the transcript so far, tagged `aborted`.

<details>
<summary><b>Headless / programmatic</b></summary>

```bash
python examples/quick_start.py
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

orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")
orchestrator.setup(config)
result = orchestrator.run_debate()
print(result["conclusion"])
```

</details>

<details>
<summary><b>Optional: Feishu group debates</b></summary>

Create 2–4 custom apps on [open.feishu.cn](https://open.feishu.cn/) (each = one debate bot), grant the `im:message` scopes, fill `FEISHU_APP_ID_1..4` into `.env`, then:

```bash
python examples/feishu_debate.py
```

Illustrated step-by-step guide (a screenshot for every click): **[docs/feishu_setup_guide.md](docs/feishu_setup_guide.md)**. The 📱 Feishu page in the web UI also auto-detects your config state.

</details>

<details>
<summary><b>Optional: cross-debate memory (agents_memory)</b></summary>

```bash
# Prerequisite: the sibling agents_memory package, installed alongside
# (pip install -e /path/to/agents_memory) — the DSN alone is not enough.
pip install sqlalchemy "psycopg[binary]"
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:pw@localhost:5432/postgres' >> .env
```

Debates run unchanged without memory configured. When enabled, each debate
persists as structured findings + citation provenance, and later debates
recall those findings (the GUI shows what memory recalled). See
[docs/agents_memory_integration.md](docs/agents_memory_integration.md).

</details>

<details>
<summary><b>Docker: not supported yet</b></summary>

The image does not ship the Claude Code CLI, so debaters cannot run inside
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
        AG["ProviderAgents (Claude Code CLI)<br/>research · argue · cite"]
        MOD["Moderator<br/>routing · interrupts · stages"]
        TER["Termination + Judge<br/>flow-control LLM (optional)"]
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

**Debater ≠ LLM call**: every debater is a full Claude Code CLI session with browsing and retrieval tools — agents are instructed to verify sources via search, and extracted citations get a bounded existence check (HEAD with a one-byte ranged-GET fallback, 5s timeout, at most 8 probes per debate; `AGENTS_DEBATE_CITATION_CHECK=0` disables) on top of regex format-checking — the UI shows 🟢 existence-verified / 🟡 format-checked only / 🔴 malformed per source. **Interrupt ≠ wait**: process-group kill + ghost mode means the human voice always wins. Full architecture in [docs/architecture.md](docs/architecture.md).

## 🧪 Tests

```bash
pytest tests/test_basic.py tests/test_memory_integration.py   # hermetic suite
black agents_debate/ gui/                                      # formatting
ruff check agents_debate/                                      # lint
```

## 🗺️ Roadmap

- [x] v0.1 — ProviderAgent debates (GUI / CLI / Feishu), HITL interrupts, structured argumentation, agents_memory integration with cross-debate memory recall
- [ ] v0.2 — richer memory retrieval, Codex CLI provider
- [ ] v1.0 — plugin API for custom providers/nodes, one-command Docker deploy, packaged releases

## 🌍 Community & support

- 📖 Full docs: [`docs/README.md`](docs/README.md)
- 🏗️ Architecture: [`docs/architecture.md`](docs/architecture.md) · API: [`docs/api.md`](docs/api.md)
- 📱 Feishu setup (illustrated): [`docs/feishu_setup_guide.md`](docs/feishu_setup_guide.md) · permissions: [`FEISHU_PERMISSIONS.md`](FEISHU_PERMISSIONS.md) · long-polling status: [`LONGPOLL_STATUS.md`](LONGPOLL_STATUS.md)
- 📁 Repository map: Python package [`agents_debate/`](agents_debate/README.md) · web UI [`gui/`](gui/README.md) · [`scripts/`](scripts/README.md) · [`tests/`](tests/README.md) · agent settings [`.claude/`](.claude/README.md) · CI [`.github/`](.github/README.md)
- 🐛 Issues: this is a private repo — record them in [`docs/issues/`](docs/issues/README.md), not GitHub Issues

Contributions come from the Yalotein dev worker and collaborators. Workflow: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## ⚖️ License

[MPL-2.0](LICENSE)

<div align="center">

**If agents_debate is useful to you, give it a ⭐ so more people see it**

</div>

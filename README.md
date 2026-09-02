<div align="center">

# 🗣️ Agent Debate

**Watch multiple AI agents argue, rebut, and converge — with you in the room.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/built%20on-LangGraph-purple)](https://github.com/langchain-ai/langgraph)
[![Claude Code](https://img.shields.io/badge/agents-Claude%20Code-7c3aed)](https://claude.ai/code)

[News](#-news) · [Features](#-features) · [Quick Start](#-quick-start) · [How It Works](#-how-it-works) · [Roadmap](#-roadmap)

[中文文档](README_zh.md)

</div>

## 📰 News

- **[2026-09]** `v0.1.0` released — Streamlit web UI, human-in-the-loop interrupts, Feishu group debates, and [agents_memory](https://github.com/yalotein/agents_memory) integration.
- **[2026-08]** Feishu multi-bot debates and @mention interrupts.
- **[2026-07]** ProviderAgent architecture: debaters upgraded from raw LLM calls to full Claude Code CLI agent backends.

## 📸 Overview

Give it a topic. Agents research real sources, take stances, rebut each other in structured rounds, and a moderator drives the room toward a conclusion — while you watch live and jump in anytime.

| Home | New debate |
|---|---|
| ![home](docs/assets/home.png) | ![configure](docs/assets/configure.png) |

**Live debate** — real-time stream, round/message counters, pause / resume / stop:

![live debate](docs/assets/live-debate.png)

**Human-in-the-loop** — type mid-debate to interrupt the current speaker, or `@Agent_2` to summon a specific agent. Your message appears in the stream and the mentioned agent responds next:

![human interrupt](docs/assets/live-hitl.png)

Results are archived to `outputs/` automatically — browse past debates with consensus scores and full transcripts on the Result page:

![result](docs/assets/result.png)

**Debate inside Feishu (Lark)** — agents run as group bots; members `@` a bot to intervene. The GUI includes a built-in setup guide:

![feishu](docs/assets/feishu.png)

## ✨ Features

### Debate engine
- 🤖 **Full agent backends, not raw LLM calls** — every debater is a Claude Code CLI session that can WebSearch, read papers, and verify citations before speaking. No API keys needed for debaters.
- 🎯 **Structured argumentation** — every statement follows a fixed contract: one-line conclusion → one reason per paragraph → round + evidence tag per reason (`(R2 | evidence: Bloom et al. 2015, QJE, doi:...)`) → full references. No "Here is my statement" filler.
- 🧭 **Moderated flow** — opening → rebuttal → counter → closing stages, speaker rotation, optional early-stop judgment and final summary by a configurable flow-control LLM.
- 📊 **Termination conditions** — max rounds, consensus level, convergence signals; the Judge produces a conclusion with a consensus score.

### Human control
- ✋ **Interrupt anytime** — send a message mid-speech; the in-flight agent process is killed instantly (process-group kill) and its half-finished response is silently discarded.
- **@mentions** — target a specific agent; the moderator promotes them to speak next with your question in hand.
- **Pause / resume / stop** — full debate lifecycle controls in the UI.

### Interfaces
- 🖥️ **Streamlit web UI** — bilingual (EN/中文), live streaming, archived history that survives page refreshes.
- 💬 **Feishu groups** — 2–4 bots per debate, webhook or long-polling transport, @mention interrupts.
- ⌨️ **CLI & Python API** — `python examples/quick_start.py` or a 10-line script.

### Memory & export
- 💾 **Shared memory across debates** (optional) — connect [agents_memory](https://github.com/yalotein/agents_memory) and every debate persists as structured findings + citation provenance; agents receive earlier-argument context via recall.
- 📁 **Auto-archiving** — every debate saved as JSON (`outputs/`), browsable in the UI.

## 🚀 Quick Start

### 1. Install

```bash
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt

# Debaters run on the Claude Code CLI — verify it's installed
claude --version
```

### 2. Launch the web UI

```bash
streamlit run gui/app.py --server.port 8501
```

Open `http://localhost:8501`, pick a topic (or type your own), hit 🚀 **开始辩论**.

<details>
<summary><b>Or run headless</b></summary>

```bash
python examples/quick_start.py
```

Or programmatically:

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

### 3. Optional: shared memory

```bash
pip install sqlalchemy "psycopg[binary]"
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:pw@localhost:5432/postgres' >> .env
```

That's it — memory auto-enables when the DSN is present, and debates run unchanged when it's absent. Details: [docs/agents_memory_integration.md](docs/agents_memory_integration.md).

### 4. Optional: Docker

```bash
docker compose up -d   # GUI at http://localhost:8501
```

### 5. Optional: Feishu group debates

Create 2–4 custom apps on [open.feishu.cn](https://open.feishu.cn/), grant `im:message` scopes, fill `FEISHU_APP_ID_1..4` in `.env`, then run `python examples/feishu_debate.py`. Step-by-step guide lives right in the GUI (📱 **飞书** page) and in [docs/feishu_setup_guide.md](docs/feishu_setup_guide.md).

## ⚙️ Configuration

Everything works with zero configuration. Optional knobs:

| Setting | Where | Purpose |
|---|---|---|
| Flow-control LLM | GUI advanced settings or `MODERATOR_LLM_PROVIDER/MODEL/API_KEY` | LLM for early-stop judgment + final conclusion (debaters never use it). Auto-detects e.g. `MINIMAX_API_KEY` from `.env` |
| Shared memory | `AGENTS_MEMORY_DSN` | agents_memory persistence, auto-enabled when set |
| Feishu bots | `FEISHU_APP_ID_1..4`, `FEISHU_GROUP_CHAT_ID` | Group debate transport |
| Speaker shuffle | `SHUFFLE_SPEAKERS`, `SHUFFLE_SEED` | Randomize speaking order per round |
| Research on/off | GUI advanced settings | Toggle pre-speech web research by debaters |

## ❓ How It Works

```
                    ┌─────────────────────────────────────────┐
                    │           Entry points                  │
                    │  Streamlit GUI  ·  CLI  ·  Feishu group │
                    └───────────────────┬─────────────────────┘
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │           DebateOrchestrator            │
                    └───────────────────┬─────────────────────┘
                                        ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      LangGraph StateGraph                           │
│                                                                     │
│   ┌────────────┐   ┌────────────┐   ┌────────────┐                  │
│   │  agent_A   │──▶│  agent_B   │──▶│  agent_C   │  ...             │
│   └─────┬──────┘   └─────┬──────┘   └─────┬──────┘                  │
│         └────────────────┴───────┬────────┘                         │
│                                  ▼                                  │
│                        ┌────────────────┐   should_terminate       │
│                        │    Moderator   │────────────┐              │
│                        └───────┬────────┘            ▼              │
│                          continue│         ┌────────────────┐        │
│                          (loop) │         │     Judge      │        │
│                                 └────────▶│ conclusion +   │        │
│                                           │ consensus      │        │
│                                           └────────────────┘        │
└─────────────────────────────────────────────────────────────────────┘
```

1. **Setup** — config validated, ProviderAgents created (one Claude Code session each), memory investigation opened.
2. **Opening** — each agent (optionally) researches the topic with real web tools, then states its position in the structured format.
3. **Rebuttal rounds** — moderator alternates speakers; agents name each other's arguments and cite verified sources. Human interrupts kill the current speaker's process and reroute instantly.
4. **Termination** — max rounds / consensus / convergence; optionally judged by the flow-control LLM.
5. **Judgment** — final conclusion + consensus score, transcript archived to `outputs/`, findings persisted to agents_memory when enabled.

Deep dive: [docs/architecture.md](docs/architecture.md) · API: [docs/api.md](docs/api.md) · All docs: [docs/README.md](docs/README.md)

## 🗺️ Roadmap

- **v0.1** ✅ — ProviderAgent debates (GUI/CLI/Feishu), HITL interrupts, structured output, agents_memory integration
- **v0.2** — cross-debate memory recall surfaced in the GUI, richer memory retrieval, Codex CLI provider
- **v1.0** — plugin API for custom providers/nodes, one-command Docker deploy, packaged releases

## 🛠️ Development

```bash
pytest tests/test_basic.py tests/test_memory_integration.py   # hermetic suite
black agents_debate/ gui/                                      # formatting
ruff check agents_debate/                                      # lint
```

## 📄 License

[MIT](LICENSE)

# Release Notes — v0.1.0

**Date**: 2026-09-01
**Tag**: `v0.1.0`

## Highlights

agents_debate turns a topic into a structured multi-agent debate. Participants are not raw LLM calls — each one is a full agent backend (Claude Code CLI) that can research, cite, and argue, moderated into a virtual conference room until the group reaches a conclusion.

- 🗣️ **Real debates, real agents** — staged discussion (opening → rebuttal → counter → closing) with a moderator, termination checks, and a judged conclusion. The adjacent-round vocabulary-overlap indicator is not an agreement score.
- 🧑‍💻 **Human-in-the-loop** — interrupt any speaker mid-sentence, `@mention` an agent to bring it in next, or join as a full participant.
- 🖥️ **Three ways to run** — Streamlit web GUI, interactive CLI, or directly inside a Feishu group with 2–4 bots.
- 💾 **Shared memory (optional)** — connect agents_memory and every debate persists as structured findings + citation provenance, and later debates recall them. (Recall works in v0.1 once the sibling agents_memory package is installed — see docs/agents_memory_integration.md; richer retrieval was earmarked for v0.2; it is not in 0.2.0 and stays on the roadmap.)
- 🔬 **Research-first** — agents can generate a research report before speaking, with explicit source citations.
- 📦 **Deploy** — pip install from a clone. (Docker is not supported in v0.1: the image ships a GUI shell only, with no Claude Code CLI for debaters.)

## Try it

```bash
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt
streamlit run gui/app.py   # open http://localhost:8501
```

The Streamlit GUI runs from a source checkout; `gui/` is not included in the wheel or sdist. The command above must be run from the cloned repository root.

or headless:

```bash
python examples/quick_start.py --confirm-live
```

## What's inside 0.1.0

- Debate engine: LangGraph state machine, moderator routing, speaker shuffling, configurable rounds.
- ProviderAgent architecture: participants run as Claude Code CLI sessions; auxiliary nodes degrade gracefully without API keys.
- GUI: setup / live / result pages, bilingual UI, pause-resume-stop controls.
- Feishu integration: multi-bot debates, @mention interrupts, long-polling transport (no public webhook needed).
- agents_memory integration: fail-safe wrapper over the official MemoryRepo API; enable by installing the sibling agents_memory package and setting `AGENTS_MEMORY_DSN`.
- Quality: 6 latent bugs fixed via static analysis, unused imports removed, black-formatted, hermetic test suite for the memory integration.

## Upgrade & compatibility

First release — no upgrade path needed. (The `v0.1.0` tag was created after the fact; see CHANGELOG.md's 2026-10-05 corrections.)

## Thanks

Review: @Frank

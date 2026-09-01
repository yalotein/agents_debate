# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-09-01

First tagged release of the multi-agent debate platform.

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
- **Docker deployment** — `Dockerfile` + `docker-compose.yml`.

### Fixed

- Rewrote the agents_memory client: the previous hand-written SQL targeted a nonexistent schema and never persisted anything. Now wraps the official `MemoryRepo` API with graceful degradation.
- Six latent `NameError`-class bugs found by static analysis (missing imports in termination/structured-output/Feishu paths, duplicated `__init__` disabling a deprecation warning, stale variables in the moderator router).

### Known limitations

- Only the `claude` CLI provider is implemented; Codex support is a stub.
- Cross-debate memory recall is available via the API/CLI; GUI surfacing is planned for v0.2.

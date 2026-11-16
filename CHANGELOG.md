# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Release-level history lives here; dated entries for individual changes live in [docs/changelogs/](docs/changelogs/README.md).

## [Unreleased]

### Added

- Codex CLI provider with read-only sandboxing and configurable web search.
- Shared decision briefs, per-agent system-rule editing, and visible search activity in the GUI.
- Paired English and Chinese UI walkthroughs with matching captions; each starts after page render, follows live debate messages and source links, and ends on the Kimi K3 result view.
- Language-specific sidebar navigation and language-selector labels in the web UI.

### Updated

- CLI, installation, architecture, API, environment-variable, deployment, and bilingual README guidance for Claude Code and Codex.
- Removed unused screenshots of the superseded UI; the current video and Feishu setup screenshots remain in the media index.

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

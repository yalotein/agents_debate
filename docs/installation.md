# Installation Guide

Detailed installation instructions for agents_debate. For a quick start, see the [main README](../README.md).

## Requirements

- **Python 3.13** — the package metadata and CI target this floor.
- **Claude Code CLI** (`claude`) or **Codex CLI** (`codex`) — install and log in to the CLI you plan to use for debater turns. No separate LLM API key is required for CLI debaters. A debater runs with `--setting-sources ""`, so a login kept only in `~/.claude/settings.json` does not reach it: export the CLI's login variables (`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`) in the shell that starts agents_debate, or set `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`. Readiness runs one sandboxed `claude -p` call (once per process) and says not ready when it cannot log in. Codex is off unless `AD_ENABLE_CODEX=1` is set (see the README). [Claude Code](https://claude.ai/code) · [Codex CLI](https://developers.openai.com/codex/cli)
- Optional:
  - **Feishu (Lark) apps** — for running debates in Feishu groups
  - **agents_memory** — for persistent shared memory across debates

## Standard Installation

```bash
# 1. Clone the repository
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env if you want Feishu / agents_memory integration
# (a plain debate works with no extra configuration)

# 4. Run a quick debate with the selected CLI (real provider calls)
agents-debate legacy --quick "Should we adopt a four-day work week?" --rounds 1 --provider claude_code
```

Before starting, verify the CLI you selected with `claude --version` or `codex --version`.

## GUI

The web UI is built with Streamlit and is available only from a source checkout; `gui/` is not included in the wheel or sdist. Run this from the cloned repository root:

```bash
streamlit run gui/app.py --server.port 8501
# Open http://localhost:8501
```

The GUI has no sign-in, so the repository's `.streamlit/config.toml` binds it to `127.0.0.1`; put an authenticating proxy in front before exposing it. The GUI reads the repository's `.env` at start. A browser refresh keeps you attached to a running debate: the page URL carries the run id and a private owner token, so do not share that URL.

GUI pages:
- **Configure** — select the debater CLI, enter a topic and shared decision brief, choose agent roles, and edit each agent's fixed system rules; advanced settings include model and web-search controls
- **Live** — real-time debate stream with pause/resume/stop and @mention human-in-the-loop
- **Result** — full transcript, conclusion, adjacent-round vocabulary-overlap indicator (not agreement), JSON export

## Docker (not supported yet)

Docker Path B is frozen for v0.1. `docker compose up` starts only a
loopback-bound Streamlit shell. The image does not install or authenticate a
debater CLI, so no debate can run and the GUI disables Start. It is not a
local, remote, or production deployment path. Use the source installation
above; remaining image work is tracked as [I-015](issues/2026-09-04-docker-image-cannot-run-debates.md).

## Optional: agents_memory (shared memory)

```bash
pip install sqlalchemy "psycopg[binary]"
# make agents_memory importable (either)
pip install -e /path/to/agents_memory      # option A
export PYTHONPATH=/path/to/agents_memory   # option B

# point at your agents_memory Postgres
echo 'AGENTS_MEMORY_DSN=postgresql://am_app:<pw>@<host>:5432/agents_memory' >> .env
```

The memory adapter uses the psycopg 3 driver for these standard PostgreSQL DSN
forms; the sibling `agents_memory` package supplies SQLAlchemy and its
`MemoryRepo` implementation.

Auto-enabled when `AGENTS_MEMORY_DSN` is present and `memory.enabled` is unset; `memory.enabled=False` explicitly opts out. Debates run unchanged if memory is unavailable. Full guide: [agents_memory_integration.md](agents_memory_integration.md).

Privacy note: optional semantic-index recall is tenant-scoped and cannot isolate users in the same tenant. The multi-user GUI therefore requires an authenticated reverse proxy, derives the memory `user` from its trusted subject header, fails closed if identity is missing, and disables the semantic index. The same identity scopes GUI live-run ownership and archive directories. Configure `AGENTS_DEBATE_TRUSTED_USER_HEADER` and `AGENTS_DEBATE_USER_ID_SECRET` in the deployment secret store. Do not expose the GUI publicly until this proxy path is configured and verified.

## Optional: Feishu group debates

Create Feishu apps (one per debate bot), then set `FEISHU_APP_ID_1` … `FEISHU_APP_SECRET_1` etc. in `.env`. Complete walkthrough with screenshots-level detail: [feishu_setup_guide.md](feishu_setup_guide.md). Mention/interrupt behavior is documented in [FEISHU_MENTION_GUIDE.md](FEISHU_MENTION_GUIDE.md).

## Environment notes

- Virtualenv and conda setup plus the declared dependency ranges are described in [ENVIRONMENT.md](../ENVIRONMENT.md).
- `HOW_TO_DEBATE.md` in `examples/` walks through CLI usage interactively.

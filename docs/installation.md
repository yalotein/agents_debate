# Installation Guide

Detailed installation instructions for agents_debate. For a quick start, see the [main README](../README.md).

## Requirements

- **Python 3.13** — the package metadata and CI target this floor.
- **Claude Code CLI** (`claude`) or **Codex CLI** (`codex`) — install and log in to the CLI you plan to use for debater turns. No separate LLM API key is required for CLI debaters. A debater runs with `--setting-sources ""`, so a login kept only in `~/.claude/settings.json` does not reach it: export the CLI's login variables (`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`) in the shell that starts agents_debate, or set `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`. Readiness runs one sandboxed `claude -p` call (once per process) and says not ready when it cannot log in. Codex is off unless `AD_ENABLE_CODEX=1` is set (see the README). [Claude Code](https://claude.ai/code) · [Codex CLI](https://developers.openai.com/codex/cli)
- Optional:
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
# Edit .env if you want agents_memory integration
# (a plain debate works with no extra configuration)

# 4. Run one debate in this process with the selected CLI (real provider calls)
python examples/quick_start.py --confirm-live --provider claude_code
```

To run debates a team shares, start the debate API and a runner (`agents-debate serve --with-runner` on your own machine, after `agents-debate provision` and `migrate`; see [usage/secrets.md](usage/secrets.md)) and use `agents-debate run "topic" --seat NAME:STANCE:claude_code ...`; see [api.md](api.md). The old `agents-debate legacy` modes are gone.

Before starting, verify the CLI you selected with `claude --version` or `codex --version`.

## Web app

The web app lives in `web/` (Vue). It needs Node 20 or newer and pnpm (`corepack enable pnpm`):

```bash
pnpm -C web install --frozen-lockfile
pnpm -C web build                       # writes web/dist
agents-debate serve --with-runner       # loopback only; open http://127.0.0.1:8010
```

`agents-debate serve` serves `web/dist` on the API's own origin. You sign in with your agents_memory account, so agents_memory must be running at `AD_PLATFORM_URL`, and the store must be provisioned and migrated first ([usage/secrets.md](usage/secrets.md)). Pages: the workspace and its members, invites and access keys; the debate list and archive; the guided create flow with a seat builder; the live room (messages to the room, the host's pause, resume and stop, a human seat played in the browser); the report with Markdown and JSON export; agents and seat tokens; settings. English and Chinese, light and dark. See [`web/README.md`](../web/README.md).

## Docker

`docker compose up` builds the image of `agents-debate serve` with the built web app (run `pnpm -C web build` first) and publishes it on host loopback only. It reads `AD_DSN` and `AD_PLATFORM_URL` from your shell. It ships no agent CLI: debates are played by `agents-debate runner` on a host where the CLI is logged in.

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

Privacy note: optional semantic-index recall is tenant-scoped and cannot isolate users in the same tenant.

## Environment notes

- Virtualenv and conda setup plus the declared dependency ranges are described in [ENVIRONMENT.md](../ENVIRONMENT.md).
- `HOW_TO_DEBATE.md` in `examples/` shows `agents-debate run` and the Python API.

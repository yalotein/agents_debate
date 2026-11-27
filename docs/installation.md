# Installation Guide

Detailed installation instructions for agents_debate. For a quick start, see the [main README](../README.md).

[中文文档](installation_zh.md)

## Requirements

- **Python 3.13** — the package metadata and CI target this floor.
- **Claude Code CLI** (`claude`) — install and log in: it drives debater turns through the service. (Codex is offered nowhere in this version, ruling F35: with no Codex read canary, the service, the runner and the in-process `CodexProvider` all refuse it, whatever `AD_ENABLE_CODEX=1` says; `Codex CLI` is not needed.) No separate LLM API key is required for CLI debaters. A debater runs with `--setting-sources ""`, so a login kept only in `~/.claude/settings.json` does not reach it: export the CLI's login variables (`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`) in the shell that starts agents_debate, or set `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`. Readiness runs one sandboxed `claude -p` call (once per process) and says not ready when it cannot log in. A `codex` seat is refused through the service until a runner offers it (see the README). [Claude Code](https://claude.ai/code) · [Codex CLI](https://developers.openai.com/codex/cli)
- **agents_memory** — the platform the debate API signs people in with; memory is reached through its HTTP API, nothing is installed for it here

## Standard Installation

```bash
# 1. Clone the repository
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# (a plain debate works with no extra configuration)

# 4. Run one debate in this process with the selected CLI (real provider calls)
python examples/quick_start.py --confirm-live --provider claude_code
```

To run debates a team shares, start the debate API and a runner (`agents-debate serve --with-runner` on your own machine, after `agents-debate provision` and `migrate`; see [usage/secrets.md](usage/secrets.md)) and use `agents-debate run "topic" --seat NAME:STANCE:claude_code ...`; see [api.md](api.md). The old `agents-debate legacy` modes are gone.

Before starting, check that Claude Code is installed with `claude --version`. Its login is probed by one sandboxed call when a debate starts, never by `claude auth status`, which reads settings a debater never loads.

## Web app

The web app lives in `web/` (Vue). It needs Node 20 or newer and pnpm (`corepack enable pnpm`):

```bash
pnpm -C web install --frozen-lockfile
pnpm -C web build                       # writes web/dist
agents-debate serve --with-runner       # loopback only; open http://127.0.0.1:8010
```

`agents-debate serve` serves `web/dist` on the API's own origin. You sign in with your agents_memory account, so agents_memory must be running at `AD_PLATFORM_URL`, and the store must be provisioned and migrated first ([usage/secrets.md](usage/secrets.md)). Pages: the workspace and its members, invites and access keys; the debate list and archive; the guided create flow with a seat builder; the live room (messages to the room, the host's pause, resume and stop, a human seat played in the browser); the report with Markdown and JSON export; agents and seat tokens; settings. English and Chinese, light and dark. See [`web/README.md`](../web/README.md).

## Docker

`Dockerfile` and `docker-compose.yml` define two hardened, non-root images:

- `agents-debate` (default `api` target): runs `agents-debate serve` with the built web app (run `pnpm -C web build` first) on host loopback only, reading `AD_DSN` and `AD_PLATFORM_URL` from your shell. It ships no agent CLI.
- `agents-debate-runner` (`--target runner`): runs `agents-debate runner --kinds claude_code` with the pinned native musl Claude Code CLI, opens no port, and reads `AD_RUNNER_DSN` and a headless CLI login (`CLAUDE_CODE_OAUTH_TOKEN`, or `ANTHROPIC_AUTH_TOKEN` with `ANTHROPIC_BASE_URL`, or a mounted `CLAUDE_CONFIG_DIR`; ruling F18) from your shell.

See [DEPLOYMENT.md](DEPLOYMENT.md#docker) for build, scan, and standalone `docker run` commands.

## agents_memory (shared memory)

The debate API reaches agents_memory only through its HTTP front door at `AD_PLATFORM_URL`,
with the signed-in caller's own credential. There is no memory database login and no
agents_memory package to install. Full guide: [agents_memory_integration.md](agents_memory_integration.md).


## Environment notes

- Virtualenv and conda setup plus the declared dependency ranges are described in [ENVIRONMENT.md](../ENVIRONMENT.md).
- `HOW_TO_DEBATE.md` in `examples/` shows `agents-debate run` and the Python API.

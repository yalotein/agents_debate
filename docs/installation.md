# Installation Guide

Detailed installation instructions for agents_debate. For a quick start, see the [main README](../README.md).

[中文文档](installation_zh.md)

## Requirements

- **Python 3.13** — the package metadata targets this floor (`requires-python = ">=3.13"` in `pyproject.toml`).
- **Claude Code CLI** (`claude`) — install and log in: it drives debater turns through the service. (Codex is offered only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host, ruling F35: the runner asks that canary when it starts, the service takes a Codex seat only while such a runner is live, and the in-process `CodexProvider` asks it too, as `agents-debate seat --provider codex` does in its own process, before its first turn, refused while the canary prints other than REFUSED; a Codex CLI that is not logged in gives INCONCLUSIVE, so `Codex CLI` is not needed for Claude Code seats.) No separate LLM API key is required for CLI debaters. A debater runs with `--setting-sources ""`, so a login kept only in `~/.claude/settings.json` does not reach it: export the CLI's login variables (`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`) in the shell that starts agents_debate, or set `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`. Readiness runs one sandboxed `claude -p` call (once per process) and says not ready when it cannot log in. A `codex` seat is refused through the service until a runner offers it (see the README). [Claude Code](https://claude.ai/code) · [Codex CLI](https://developers.openai.com/codex/cli)
- **agents_memory** — the platform the debate API signs people in with; memory is reached through its HTTP API, nothing is installed for it here

## Standard Installation

These are the steps of the [README's quick start](../README.md#-quick-start), in
the same order and with the same files. agents_memory comes first: it provides
the sign-in, the Postgres database that hosts the `agents_debate` schema, and the
platform API the debate API calls at `AD_PLATFORM_URL`. Step 4 makes
`secrets.env`, the one file with this host's values; no `.env` is part of these
steps ([usage/secrets.md](usage/secrets.md)).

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

Step 2's clone gives `main`, which is still 0.1.0 and carries this version only once the branch `review/2026-11-21-three-layer-review` is merged into it. In place of step 2's clone, once the tag is published: `git clone --branch v0.2.0 https://github.com/yalotein/agents_debate.git` (git refuses the folder `agents_debate` while a clone of `main` fills it, so remove that first), or, in a clone of `main`, `git fetch --tags && git checkout v0.2.0`, then the install. Until the tag is published, the same two commands with the branch `review/2026-11-21-three-layer-review` in place of `v0.2.0` give this version once the branch is pushed with it (the [release notes](release_notes_v0.2.0.md#try-it), Where this version lives). Open **http://127.0.0.1:8010** and sign in with your agents_memory account. To start a debate a team shares from the terminal, use `agents-debate run "topic" --seat NAME:STANCE:claude_code ...`; see [api.md](api.md). The old `agents-debate legacy` modes are gone.

### In-process engine, without the service

`examples/quick_start.py` runs one debate in the current process on the in-process engine, not the service. It reaches no agents_memory and no store, uses no runner, and writes no file. What it needs is Python 3.13 with the dependencies installed, and the Claude Code CLI installed and logged in: its login is probed by one sandboxed call before the debate starts, never by `claude auth status`, which reads settings a debater never loads. The calls are real, so it starts only with `--confirm-live`. It needs no `.env`: the script loads one when the repository has it ([ENVIRONMENT.md](../ENVIRONMENT.md)) and runs without one. The block's clone gives `main` as step 2 does: use the tag's clone, or the checkout of the tag in a clone of `main`, named above.

```bash
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt
claude --version
python examples/quick_start.py --confirm-live --provider claude_code
```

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

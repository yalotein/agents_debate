# Python Environment

The release floor is Python 3.13. `pyproject.toml` is the dependency source of truth; `requirements.txt` installs the project editable with all development and optional integration extras.

## Recommended setup

```bash
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Conda users may instead create the checked-in environment:

```bash
conda env create -f environment.yml
conda activate agents-debate
python -m pip install -r requirements.txt
```

For an exact, hash-locked install of the declared project and all extras, use
[`uv`](https://docs.astral.sh/uv/):

```bash
uv sync --locked --all-extras
```

This installs from `uv.lock`; `--locked` fails if the lock no longer matches
`pyproject.toml`. The pip commands above remain supported and resolve within
the declared version ranges.

## Web app

The Vue app in `web/` needs Node 20 or newer and pnpm (`corepack enable pnpm`). `pnpm -C web install --frozen-lockfile` installs it from `web/pnpm-lock.yaml`; `pnpm -C web build` writes `web/dist`, which `agents-debate serve` serves on the API's own origin. The local gate's `web` step runs both and fails when node or pnpm is missing. The tier-2 browser test also needs Playwright's Chromium: `python -m playwright install chromium-headless-shell`.

## Dependency contract

- `langchain-core>=1.2.31,<2.0`
- `langgraph>=1.0.10,<2.0`
- No model API SDK: debaters and the judge run on the agent CLI
- `psycopg[binary]>=3` in the `server` extra, for the debate store only
- `server` and `dev` extras are declared in `pyproject.toml`. There is no memory extra:
  agents_debate reaches agents_memory over HTTP only and never installs or imports it

Do not copy a package snapshot from a developer environment into documentation. Resolve versions from the current metadata. `uv.lock` records a reproducible development resolution; CI installs the declared requirements and runs a dependency vulnerability audit against that resolution.

## Preflight

```bash
python --version
python -c "import agents_debate; print(agents_debate.__version__)"
claude --version
```

Debaters and the judge need the local CLI, Claude Code, logged in (Codex only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host, ruling F35); agents_debate reads no model API key. `claude --version` shows the CLI is installed; its login is probed by one sandboxed call when a debate starts (a runner makes that call when it starts), never by `claude auth status`, which reads settings a debater never loads. External integrations are optional. Never paste raw authentication status, environment files, or dependency credentials into public evidence.

## Runtime environment variables

`.env.example` is the template of the current modes; copy it to `.env` for source-based runs. The tenant store and the services that arrive from Wave 4 on read `secrets.env` instead, made from `config/secrets.env.example`; see [docs/usage/secrets.md](docs/usage/secrets.md). Only the one uncommented safe default (`DEBATE_DEBUG=0`) is loaded by default. Uncomment optional credentials only for integrations you intend to use.

| Variables | Purpose and scope |
| --- | --- |
| `AGENTS_DEBATE_LANG`, `LANG` | Language of the `agents-debate` terminal, `en` or `zh`. Order: the `--lang` flag, then `AGENTS_DEBATE_LANG`, then `LANG`, else English. This is the reader's language only; a debate's own language comes from `--language` or, left out, from its topic. |
| `AD_PLATFORM_URL`, `AGENTS_MEMORY_API_KEY` | The agents_memory platform (sign-in and the memory front door) and the CLI's own access key. Memory goes through the front door with the caller's credential; there is no memory database login. The platform must run agents_memory `a9c1f205` (it sends a still-open line as its summary alone, with why it is open as the `gap` code beside the line) or later, and `a04f545b` or later for a source to reach the claim finding of its label (an older one matches a source by its text); `recall_investigation` must also take `with_items`, which the platform has taken since row 10.4 of the rescue plan (`8ff43c44`), and against a platform without the argument every memory call fails closed with `MEMORY_CONTRACT_MISMATCH`, so deploy agents_memory first. See [agents_memory integration](docs/agents_memory_integration.md). |
| `DEBATE_DEBUG`, `AD_ENABLE_CODEX` | `DEBATE_DEBUG=1` turns on debug logs, which can contain private debate content. `AD_ENABLE_CODEX=1` opens no Codex debater alone: Codex is offered only where it is set and a Codex read canary prints REFUSED on the host (ruling F35). The runner asks that canary when it starts and offers the kind only then, the service refuses the kind (`NO_RUNNER_FOR_KIND`) while no such runner is live, and the in-process `CodexProvider` asks it too; its read-only sandbox blocks writes, not reads. The canary is `python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live` (one live call; INCONCLUSIVE from a Codex CLI that is not logged in). The Feishu bot keys, the webhook server settings and `DEBATE_CONTROL_TOKEN` went with the in-process Feishu agents and the webhook server (plan row 5.6); Feishu returns as a bridge that is a client of the debate API: `agents-debate bridge feishu` reads `FEISHU_APP_ID`, `FEISHU_APP_SECRET`, `FEISHU_VERIFICATION_TOKEN`, `FEISHU_ENCRYPT_KEY`, `FEISHU_GROUP_CHAT_ID` and optionally `FEISHU_API_BASE` on its own host ([docs/usage/feishu-bridge.md](docs/usage/feishu-bridge.md)). |

Model API keys and `MODERATOR_LLM_*` (which older agents_memory `scripts/secrets.sh` exported) are ignored: no agents_debate code reads them and the debater CLI child does not receive them.

Docker Compose runs the API and the web app only (`AD_DSN` and `AD_PLATFORM_URL` from your shell); it does not load `.env` or forward these variables, and it runs no debater. See [installation notes](docs/installation.md#docker).

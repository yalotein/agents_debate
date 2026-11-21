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

## Dependency contract

- `langchain-core>=1.2.31,<2.0`
- `langgraph>=1.0.10,<2.0`
- No model API SDK: debaters and the judge run on the agent CLI
- `psycopg[binary]>=3` and `sqlalchemy>=2` for the optional memory extra
- `server`, `gui`, `memory`, and `dev` extras are declared in `pyproject.toml`

Do not copy a package snapshot from a developer environment into documentation. Resolve versions from the current metadata. `uv.lock` records a reproducible development resolution; CI installs the declared requirements and runs a dependency vulnerability audit against that resolution.

## Preflight

```bash
python --version
python -c "import agents_debate; print(agents_debate.__version__)"
claude --version
claude auth status
```

Debaters and the judge need the selected local CLI (Claude Code or Codex), logged in; agents_debate reads no model API key. External integrations are optional. Never paste raw authentication status, environment files, or dependency credentials into public evidence.

## Runtime environment variables

`.env.example` is the template of the current modes; copy it to `.env` for source-based runs. The tenant store and the services that arrive from Wave 4 on read `secrets.env` instead, made from `config/secrets.env.example`; see [docs/usage/secrets.md](docs/usage/secrets.md). Only the five uncommented safe defaults are loaded by default. Uncomment optional credentials only for integrations you intend to use.

| Variables | Purpose and scope |
| --- | --- |
| `CLAUDE_MODEL` | Optional model override used by selected live examples; unset uses the Claude CLI default. |
| `AGENTS_DEBATE_LANG`, `LANG` | Language of the `agents-debate` terminal, `en` or `zh`. Order: the `--lang` flag, then `AGENTS_DEBATE_LANG`, then `LANG`, else English. This is the reader's language only; a debate's own language comes from `--language` or, left out, from its topic. |
| `AGENTS_MEMORY_DSN`, `AGENTS_MEMORY_API_KEY` | Optional shared-memory connection and service credential. See [agents_memory integration](docs/agents_memory_integration.md). |
| `AGENTS_DEBATE_TRUSTED_USER_HEADER`, `AGENTS_DEBATE_USER_ID_SECRET` | Optional multi-user GUI identity binding. Use only behind an authenticated reverse proxy that removes client-supplied identity headers and sets the configured trusted header. Keep the HMAC secret stable in deployment secret storage; invalid or missing identity fails closed for user-scoped memory access. |
| `FEISHU_APP_ID_1..4`, `FEISHU_APP_SECRET_1..4`, `FEISHU_ENCRYPT_KEY_1..4`, `FEISHU_VERIFICATION_TOKEN_1..4`, `FEISHU_GROUP_CHAT_ID` | Optional Feishu bot credentials and group target. `FEISHU_GROUP_CHAT_ID` is required in webhook mode: without it the receiver refuses every message and `run_server` does not start. Each numbered bot has its own credential set. In webhook mode, the Encrypt Key enables event decryption and raw-body signature verification; the per-bot Verification Token is also checked. Install the `server` extra. Public webhook use still requires HTTPS ingress and live tenant verification. See [Feishu setup](docs/installation.md#optional-feishu-group-debates). |
| `DEBATE_DEBUG`, `WEBHOOK_PORT`, `WEBHOOK_HOST`, `DEBATE_CONTROL_TOKEN`, `DEBATE_TOPIC`, `DEBATE_DESCRIPTION`, `DEBATE_PROVIDER`, `DEBATE_CLI_MODEL`, `DEBATE_WEB_RESEARCH`, `DEBATE_MAX_ROUNDS`, `AD_ENABLE_CODEX` | Safe local defaults and optional controls for diagnostics, webhook bind, control API, and Feishu examples. `DEBATE_PROVIDER` selects `claude_code` or `codex`; Codex is refused unless `AD_ENABLE_CODEX=1`, which belongs only on a runner where its read-only sandbox cannot read anything private; `DEBATE_CLI_MODEL` optionally overrides the CLI model; `DEBATE_WEB_RESEARCH` controls live search; `DEBATE_DESCRIPTION` supplies the shared decision brief. `DEBATE_MAX_ROUNDS` applies to `examples/feishu_debate.py`, accepts 1–20, and defaults to 20; use 1 for a bounded live acceptance run. Debug logs can contain private message content. The control API remains disabled until a non-empty token is configured. |

Model API keys and `MODERATOR_LLM_*` (which agents_memory's `scripts/secrets.sh` exports) are ignored: no agents_debate code reads them and the debater CLI child does not receive them.

Docker Compose is currently an unsupported GUI-shell preview, not a debate deployment: it does not load `.env` or forward these provider/integration variables. Do not infer source-install environment behavior from the Compose service; see [installation notes](docs/installation.md#docker-not-supported-yet).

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
- `langchain-openai>=1.1.14,<2.0`
- `langchain-anthropic>=1.4.6,<2.0`
- `langgraph>=1.0.10,<2.0`
- `anthropic>=0.52,<1.0` (keeps the SDK API used by `AnthropicClient`)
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

Debaters need the selected local CLI (Claude Code or Codex), not a direct LLM API key. Flow-control keys and external integrations are optional. Never paste raw authentication status, environment files, or dependency credentials into public evidence.

## Runtime environment variables

`.env.example` is the complete template; copy it to `.env` for source-based runs. Only the five uncommented safe defaults are loaded by default. Uncomment optional credentials only for integrations you intend to use.

| Variables | Purpose and scope |
| --- | --- |
| `AI_PROVIDER`, `OPENROUTER_API_KEY`, `AI_MODEL` | Optional provider/client configuration for examples and compatibility paths. Main debate agents use the selected authenticated local CLI (Claude Code or Codex); they do not require an OpenRouter key. |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENAI_MODEL` | Optional API client credentials/model. `OPENAI_MODEL` defaults to `gpt-4`. |
| `MINIMAX_API_KEY`, `MINIMAX_BASE_URL`, `MINIMAX_MODEL` | Optional MiniMax client. Set your account's OpenAI-compatible endpoint explicitly; there is no implicit gateway. `MINIMAX_MODEL` defaults to `MiniMax-M3` in the client and `MiniMax-M2.7-highspeed` in the GUI selector. |
| `MODERATOR_LLM_PROVIDER`, `MODERATOR_LLM_MODEL`, `MODERATOR_LLM_API_KEY` | Optional flow-control LLM used for moderator early-stop decisions only (the judge runs on the debater CLI). Set the provider (`openrouter`, `anthropic`, `openai`, or `minimax`) and one matching provider key (or `MODERATOR_LLM_API_KEY`); without a provider override, the CLI uses OpenRouter. This is separate from Claude Code or Codex CLI debate participants. Sourcing the agents_memory settings loader (`scripts/secrets.sh`) sets these and turns the flow-control model on, even with a blank provider. |
| `CLAUDE_MODEL` | Optional model override used by selected live examples; unset uses the Claude CLI default. |
| `AGENTS_MEMORY_DSN`, `AGENTS_MEMORY_API_KEY` | Optional shared-memory connection and service credential. See [agents_memory integration](docs/agents_memory_integration.md). |
| `AGENTS_DEBATE_TRUSTED_USER_HEADER`, `AGENTS_DEBATE_USER_ID_SECRET` | Optional multi-user GUI identity binding. Use only behind an authenticated reverse proxy that removes client-supplied identity headers and sets the configured trusted header. Keep the HMAC secret stable in deployment secret storage; invalid or missing identity fails closed for user-scoped memory access. |
| `FEISHU_APP_ID_1..4`, `FEISHU_APP_SECRET_1..4`, `FEISHU_ENCRYPT_KEY_1..4`, `FEISHU_VERIFICATION_TOKEN_1..4`, `FEISHU_GROUP_CHAT_ID` | Optional Feishu bot credentials and group target. `FEISHU_GROUP_CHAT_ID` is required in webhook mode: without it the receiver refuses every message and `run_server` does not start. Each numbered bot has its own credential set. In webhook mode, the Encrypt Key enables event decryption and raw-body signature verification; the per-bot Verification Token is also checked. Install the `server` extra. Public webhook use still requires HTTPS ingress and live tenant verification. See [Feishu setup](docs/installation.md#optional-feishu-group-debates). |
| `DEBATE_DEBUG`, `WEBHOOK_PORT`, `WEBHOOK_HOST`, `DEBATE_CONTROL_TOKEN`, `DEBATE_TOPIC`, `DEBATE_DESCRIPTION`, `DEBATE_PROVIDER`, `DEBATE_CLI_MODEL`, `DEBATE_WEB_RESEARCH`, `DEBATE_MAX_ROUNDS`, `AD_ENABLE_CODEX` | Safe local defaults and optional controls for diagnostics, webhook bind, control API, and Feishu examples. `DEBATE_PROVIDER` selects `claude_code` or `codex`; Codex is refused unless `AD_ENABLE_CODEX=1`, which belongs only on a runner where its read-only sandbox cannot read anything private; `DEBATE_CLI_MODEL` optionally overrides the CLI model; `DEBATE_WEB_RESEARCH` controls live search; `DEBATE_DESCRIPTION` supplies the shared decision brief. `DEBATE_MAX_ROUNDS` applies to `examples/feishu_debate.py`, accepts 1–20, and defaults to 20; use 1 for a bounded live acceptance run. Debug logs can contain private message content. The control API remains disabled until a non-empty token is configured. |

Sourcing agents_memory's `scripts/secrets.sh` in a shell exports `MODERATOR_LLM_*` there and turns on the optional flow-control model; start agents_debate from a shell that did not source it.

Docker Compose is currently an unsupported GUI-shell preview, not a debate deployment: it does not load `.env` or forward these provider/integration variables. Do not infer source-install environment behavior from the Compose service; see [installation notes](docs/installation.md#docker-not-supported-yet).

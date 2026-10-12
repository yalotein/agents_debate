# 2026-09-04 · Hardening milestones M5 and M6

Branch: `fix/harden-from-review-2026-09-04` (off `final-version`) · Plan:
[2026-09-04-harden-and-fix-from-review](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md)
· Two commits, `8efde24` and `5cb3ac3`

M1 to M4 made the product work. These two milestones make the repository
describe the product that now exists, and remove the one install path that
could never have worked.

## M5, an install path that was never going to run (`8efde24`)

The README's second-listed install was `docker compose up`. Four independent
faults meant a user following it reached a GUI whose Start button is
permanently disabled:

- the image installs no Claude Code CLI, and debaters are CLI sessions;
- the healthcheck shells out to `curl`, absent from the slim base;
- `.dockerignore` excludes the `README.md` the Dockerfile then copies;
- compose exports `FEISHU_APP_ID` while the code reads `FEISHU_APP_ID_1..4`.

Decision taken with the owner: remove Docker from v0.1 rather than ship a
broken path or delay the release repairing it. The README, README_zh and
`docs/installation.md` no longer offer it. The Dockerfile and compose file
stay, with a banner saying GUI shell only, and the four faults plus the work
to fix them are written down in
[the Docker issue](../issues/2026-09-04-docker-image-cannot-run-debates.md).

Separately, `thread_id` was the constant `"debate_session_1"`, so two debates
in one process shared a checkpoint thread and could read each other's state.
Each debate now gets `debate-<uuid4>`, and `DebateOrchestrator.thread_config()`
is the single source of both the thread id and the recursion limit, so the GUI
polls the checkpoint the run actually writes to.

Swapping `MemorySaver` for `SqliteSaver` was deliberately not done: it adds a
dependency and only pays off with a resume path nobody has asked for. The
trigger that should reopen it is in
[the checkpoint issue](../issues/2026-09-04-durable-checkpoint-store.md).

## M6, the repository describing what it actually does (`5cb3ac3`)

**One license instead of three.** README, README_zh, pyproject and
CONTRIBUTING said MIT; DEPLOYMENT said Apache 2.0; the LICENSE file was
MPL-2.0 the whole time. Decided: keep MPL-2.0, aligned across all six files.
pyproject authors and URLs move to Yalotein, and the Python floor is 3.11
everywhere, having claimed 3.9, 3.10 and 3.11 in different files.

**Behaviour the docs already claimed.**

- `DebateOrchestrator` defaults to `use_provider_agent=True`. `quick_debate()`
  and the CLI now take the architecture of record instead of the legacy
  `DebateAgent` path, which needs an API key the project tells you not to use.
- `check_environment()` probes for the `claude` binary. It used to refuse to
  start without `OPENROUTER_API_KEY` on a deployment that intentionally has no
  LLM keys, then offer a "degraded mode (simulated responses)" that does not
  exist in the code.
- Agent stance reaches the agent. The GUI and README both ask for
  support/oppose/neutral; `ProviderAgent` hardcoded `"neutral"`, so the choice
  was collected, rendered as a badge and written to memory while every debater
  argued neutrally. It now shapes the system prompt.

**Dead surface removed.** `persona_agent_v2.py` had zero importers.
`create_provider("codex", ...)` built a debate whose agents could not speak,
because `CodexProvider.call_agent` is a stub; it now raises with that
sentence. `docs/architecture/overview.md` contradicted `architecture.md` on
which agent class is recommended.

**Claims that were not true.** "Structured argumentation contract: enforced"
becomes "required by prompt", because there is no parser or validator. "Data
never leaves your server" now says what does leave: debate text reaches
Anthropic through the CLI, and the optional flow-control LLM reaches whichever
provider you configure. CLAUDE.md recommended OpenRouter three sections below
its own rule forbidding LLM API providers. Dead links fixed:
`HOW_TO_DEBATE.md` lives in `examples/`, and `config/` never existed.

**Deferred with a reason rather than silently.** Splitting `gui/app.py` (1520
lines) and `core/state.py` under the 500-line rule is
[an issue](../issues/2026-09-04-split-oversized-modules.md), not a commit: no
test exercises the Streamlit UI, so a lost `session_state` key would ship
unnoticed. The issue names the target layout and the smoke test to write first.

## Verification

```
pytest tests/ -q                              62 passed, 1 skipped   (claude absent)
ruff check agents_debate/ scripts/            All checks passed
black --check agents_debate/ gui/ scripts/    45 files unchanged
python3 scripts/scan_secrets.py               No credential-shaped strings
```

A wheel built and installed in a clean venv imports the subpackages and
refuses the codex provider with the explanatory message. Stance reaches the
prompt for support and oppose and adds nothing for neutral. Every local link
in the two READMEs, the docs index and the routers resolves.

## Still required from the owner

**Rotate the Firecrawl key and both Feishu app secrets at their providers.**
The literals are out of the working tree but remain in git history. Then push
`final-version` to `main` and tag `v0.1.0`; the default branch is still two
files, so nobody can clone this yet.

Related: [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix plan]], [[apps/agents_debate/docs/issues/2026-09-04-docker-image-cannot-run-debates|Docker debates issue]], [[apps/agents_debate/docs/issues/2026-09-04-durable-checkpoint-store|durable checkpoint store issue]], [[apps/agents_debate/docs/issues/2026-09-04-split-oversized-modules|split oversized modules issue]]

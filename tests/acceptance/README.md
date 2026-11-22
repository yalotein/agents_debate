# Acceptance and live-test tools

This directory contains repeatable test code and fixtures for the project. It intentionally contains no run reports, deployment audit snapshots, or credentials.

- `fixtures/`: synthetic archives and fake CLI programs used by tests.
- `scripts/`: opt-in browser, lifecycle, security, and integration probes.
- `specs/requirements.md`: project-level test requirements.
- `specs/feature-plan.md`: reusable feature families and release acceptance criteria.
- `specs/web-cases.md`: the real-browser actions written for the removed Streamlit GUI; the web app's are in `tests/web/`.

The regular automated suite remains `pytest tests/ -q`. Scripts in `scripts/` are not auto-run by pytest. Read each script's module docstring first. Scripts marked live may call Codex, Feishu, a configured memory service, or systemd; run them only against an explicitly selected test environment and with the required confirmation flag. They must not be pointed at production data unless the operator has approved that run.

Codex-backed opt-in probes resolve tools without machine-specific defaults:

```bash
export AGENTS_DEBATE_CODEX_ADAPTER=/path/to/authorized/codex-backed-claude-adapter
export CODEX_CLI_PATH=/path/to/codex
export PLAYWRIGHT_CHROMIUM_PATH=/path/to/chrome  # only for browser probes
python tests/acceptance/scripts/run_live_e03.py --confirm-live
```

Each probe documents its own `--confirm-live` or `--confirm-local` flag. Never set these paths to a native Claude CLI when the intended test is the Codex adapter.

Host-specific results and action ledgers are maintained outside this source repository. A release still requires the project owner to complete the relevant manual deployment and integration checks in the target environment.

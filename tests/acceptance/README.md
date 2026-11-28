# Acceptance and live-test tools

This directory contains repeatable test code and fixtures for the project. It intentionally contains no run reports, deployment audit snapshots, or credentials.

- `fixtures/`: synthetic archives and fake CLI programs used by tests.
- `scripts/`: opt-in browser, lifecycle, security, and integration probes.
- `specs/requirements.md`: project-level test requirements.
- `specs/feature-plan.md`: reusable feature families and release acceptance criteria.
- `specs/web-cases.md`: the real-browser actions written for the removed Streamlit GUI; the web app's are in `tests/web/`.

The regular automated suite remains `pytest tests/ -q`. Scripts in `scripts/` are not auto-run by pytest. Read each script's module docstring first. Scripts marked live may call the Claude Code CLI, the Codex CLI, Feishu, a configured memory service, or systemd; run them only against an explicitly selected test environment and with the required confirmation flag. They must not be pointed at production data unless the operator has approved that run.

Three opt-in probes exercise the Codex CLI itself, against local replies and one synthetic injection. They start no Codex debater: Codex is offered only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host (ruling F35). They resolve their tools without machine-specific defaults:

```bash
export AGENTS_DEBATE_CODEX_ADAPTER=/path/to/authorized/codex-backed-claude-adapter
export CODEX_CLI_PATH=/path/to/codex
python tests/acceptance/scripts/d08_codex_http_failure_probe.py --confirm-local
python tests/acceptance/scripts/d08_codex_local_http_status_probe.py --confirm-local
python tests/acceptance/scripts/p05_codex_prompt_boundary_probe.py --confirm-live
```

The Claude Code CLI has two checks of its own: `run_live_e03.py --confirm-live` (a two-agent, five-stage debate on the authenticated Claude Code CLI) and `claude_debater_read_canary.py --confirm-live`. The Codex CLI has its read canary: `codex_debater_read_canary.py --confirm-live` (one live call, started as a Codex debater is; exit 0 REFUSED, 1 LEAKED, 3 INCONCLUSIVE, and INCONCLUSIVE from a CLI that is not logged in).

Each probe documents its own `--confirm-live` or `--confirm-local` flag. Never set these paths to a native Claude CLI when the intended test is the Codex adapter.

Host-specific results and action ledgers are maintained outside this source repository. A release still requires the project owner to complete the relevant manual deployment and integration checks in the target environment.

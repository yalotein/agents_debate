# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`agents_debate` is a **multi-agent debate platform** based on LangGraph that enables multiple AI agents to discuss topics in a virtual conference room and reach consensus or conclusions.

## Start here

1. [README.md](README.md) - Project overview and quick start guide
2. [examples/HOW_TO_DEBATE.md](examples/HOW_TO_DEBATE.md) - How to start a new debate
3. [ENVIRONMENT.md](ENVIRONMENT.md) - Environment setup and dependencies

## Repository structure

- `agents_debate/` - Main package directory
  - `core/` - Core data structures and configuration
  - `agents/` - Agent implementations (ProviderAgent on an agent CLI)
  - `providers/` - Provider implementations for different AI services
  - `engine/` - Set-up, LangGraph nodes (speaker, moderator, judge) and the one run lifecycle
  - `prompts/` - Prompt templates
  - `utils/` - Utility functions
- `examples/` - Example scripts and usage demonstrations
- `web/` - The Vue web app; `agents-debate serve` serves its build (see `web/README.md`)
- `tests/` - Test files

## Golden rules

1. **Agents MUST use the ProviderAgent architecture (local CLI), NOT direct LLM API calls.**
   Debate agents and the judge are full agent backends driven through their CLI. The code has no direct model API path and reads no model API key (no API keys exist for OpenRouter/OpenAI/etc. on this deployment, and that is intentional).
   - Do NOT add UI or config surfaces for LLM API providers/api keys. The Moderator stops early only on claim-ledger facts, never on an empty ledger (B16); the Judge runs on the debate's CLI — keep it that way. `tests/test_no_model_api_surface.py` pins this.
   - Claude Code CLI is the default. Codex is offered only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host (D6, ruling F35); its read-only sandbox blocks writes, not reads or its shell. The runner asks that canary when it starts and offers the kind only then, the service takes a Codex seat (`NO_RUNNER_FOR_KIND` otherwise) only while such a runner is live, and the in-process `CodexProvider` (`create_provider("codex", ...)`) asks it too before a debater starts. `agents-debate seat --provider codex` is refused while the canary prints other than REFUSED: it asks it in its own process, before its first turn. `tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live` prints the verdict (0 REFUSED, 1 LEAKED, 3 INCONCLUSIVE); a Codex CLI that is not logged in gives INCONCLUSIVE.
   - Debate text is untrusted input. Keep each CLI invocation in an isolated scratch working directory; retain the Codex read-only sandbox.
   - Claude debaters run on an allow list: `--tools WebSearch` (`--tools ""` when web search is off), `--strict-mcp-config` and `--setting-sources ""`, so no shell, file, MCP or operator-settings tool exists for them; the deny list is a second lock. Web search is on by default and `--no-web-search` turns it off. `tests/test_claude_code_provider.py` pins the command line; `tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live` must print REFUSED.
2. **Keep docs true.** When you change architecture or functionality, update the relevant documentation.
3. **No secrets** in commits. The Python examples load a repository `.env` when there is one (one variable, `DEBATE_DEBUG`; see `.env.example`); the service and the runner never read `.env` and take their settings from `secrets.env` ([docs/usage/secrets.md](docs/usage/secrets.md)).
   The local gate runs `scripts/scan_secrets.py --self-test`, the tracked-file scan and `--history`; `--history` fails until I-001 is closed. `--candidate` (reads ignored files such as `.env`) is for release freezes.
4. **Translation** - English is the source language of every document. The three user-facing documents (the README, the install guide and the user guide) also have a Chinese mirror, `README_zh.md`, `docs/installation_zh.md` and `docs/user_guide_zh.md`, kept in step with their source: change both sides together. `tests/test_doc_mirrors.py` compares the headings, the fenced code and the relative links of each pair. The one other Chinese document is the older `docs/resource_citations_zh.md`, a short note of its own and not a mirror: it is not deleted under this rule, and no pair holds it.
5. **Parity.** A capability exists once, in `CAPS` (`agents_debate/service/registry.py`); the HTTP routes, the CLI tree and the MCP tools are generated from it. It is done when HTTP, CLI and MCP have it, or the registry records why a face is missing (`secret_in_or_out`, `administration`, `browser_transport`). Never write a route, command or tool by hand beside the registry. Every error code lives in `agents_debate/errors.py` with both texts in `agents_debate/locales/`.

## Common commands

```bash
# Activate conda environment
conda activate agents-debate

# Run a quick debate (without --confirm-live it only explains itself and exits 2)
python examples/quick_start.py --confirm-live

# Run tests
pytest tests/

# The local gate (this repo has no CI); see CONTRIBUTING.md for the pre-push hook
bash scripts/gate_local.sh

# Code formatting
black agents_debate/

# Type checking
mypy agents_debate/
```

Branches and pull requests: feature branches only, the local gate before a push and a pull request against the branch the owner names, which the owner merges and the author of the branch does not merge; see ["Before you push"](CONTRIBUTING.md#before-you-push) in CONTRIBUTING.md.

## Configuration

**CLI-backed debaters need no model API key.** They use the selected
Claude Code or Codex CLI; provider preflight checks that selected CLI is
installed and, for Claude, that one sandboxed `claude -p` call can log in
(once per process). The CLI's own login variables reach its child (ruling F18);
see docs/installation.md.

The judge is a seat on the debate's own CLI with web search off. It writes a
verdict with a JSON footer; without a readable verdict the result says "no
synthesis" and nothing is stored as decided. The moderator stops early only on claim-ledger facts;
no model API key is read anywhere. A debate's `language` (`en`/`zh`, left out:
from the topic) picks its system lines from `agents_debate/locales/`.

Access control: every `/ad/v1` route of `agents-debate serve` names its caller
with an agents_memory credential; see `docs/api.md`. The old webhook server,
`DEBATE_CONTROL_TOKEN` and the in-process Feishu agents are gone (Feishu returns
as an API client bridge).

## See also

AGENTS.md (same rules, tool-agnostic) · README.md

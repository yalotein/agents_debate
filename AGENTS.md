# AGENTS.md

Guidance for any AI coding agent working in this repository (tool-agnostic). It mirrors
[`CLAUDE.md`](CLAUDE.md); keep the two in sync.

## What this is

`agents_debate` — a **multi-agent debate platform** based on LangGraph that enables multiple AI agents to discuss topics in a virtual conference room and reach consensus or conclusions.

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

## Non-negotiable rules

1. **Agents MUST use the ProviderAgent architecture (local CLI), NOT direct LLM API calls.**
   The code has no direct model API path and reads no model API key; do not add
   one, nor a UI or config field for one. The judge runs on the debate's CLI.
   `DebateOrchestrator()` defaults to Claude Code CLI. Codex is offered only where
   `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host
   (D6, ruling F35): its read-only sandbox blocks writes, not reads or its shell.
   The runner asks that canary when it starts and offers the kind only then, the
   service takes a Codex seat only while such a runner is live
   (`NO_RUNNER_FOR_KIND` otherwise), and the in-process `CodexProvider` asks it
   too before a debater starts. `agents-debate seat --provider codex` is refused while the canary
   prints other than REFUSED: it asks it in its own process, before its first turn.
   `tests/acceptance/scripts/codex_debater_read_canary.py
   --confirm-live` prints the verdict; a Codex CLI that is not logged in gives
   INCONCLUSIVE. Debaters use a
   scratch working directory because debate text is untrusted input.
   Claude debaters run on an allow list: `--tools WebSearch` (`--tools ""`
   when web search is off), `--strict-mcp-config` and `--setting-sources ""`;
   the deny list is a second lock. Web search is on by default and
   `--no-web-search` turns it off. A test pins the command line.
2. **Keep docs true.** When you change architecture or functionality, update the relevant documentation.
3. **No secrets** in commits. The Python examples load a repository `.env` when there is one (one variable, `DEBATE_DEBUG`; see `.env.example`); the service and the runner never read `.env` and take their settings from `secrets.env` ([docs/usage/secrets.md](docs/usage/secrets.md)).
   The local gate (`scripts/gate_local.sh`) runs `python3 scripts/scan_secrets.py --self-test`,
   the tracked-file scan and `--history`; `--history` is expected to fail until I-001 is closed.
   `--candidate` (which also reads ignored files such as `.env`) is for release freezes.
4. **Translation** - Every document is written in English first. The three user-facing
   documents (the README, the install guide and the user guide) also keep a Chinese
   mirror in step with their source: `README_zh.md`, `docs/installation_zh.md` and
   `docs/user_guide_zh.md`. `tests/test_doc_mirrors.py` compares the headings, the fenced
   code and the relative links of each pair. The one other Chinese document is the older
   `docs/resource_citations_zh.md`, a short note of its own and not a mirror: it is not
   deleted under this rule, and no pair holds it.
5. **Parity.** A capability exists once, in `CAPS` (`agents_debate/service/registry.py`); the HTTP routes, the CLI tree and the MCP tools are generated from it. It is done when HTTP, CLI and MCP have it, or the registry records why a face is missing (`secret_in_or_out`, `administration`, `browser_transport`). Never write a route, command or tool by hand beside the registry. Every error code lives in `agents_debate/errors.py` with both texts in `agents_debate/locales/`.

## Commands

See the command block in [`CLAUDE.md`](CLAUDE.md).

Branches and pull requests: feature branches only, the local gate before a push and a pull request against the branch the owner names, which the owner merges and the author of the branch does not merge; see ["Before you push"](CONTRIBUTING.md#before-you-push) in CONTRIBUTING.md.

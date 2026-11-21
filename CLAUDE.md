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
  - `agents/` - Agent implementations (DebateAgent, PersonaAgent, ProviderAgent)
  - `providers/` - Provider implementations for different AI services
  - `nodes/` - LangGraph nodes (AgentNode, ModeratorNode, JudgeNode)
  - `prompts/` - Prompt templates
  - `utils/` - Utility functions
- `examples/` - Example scripts and usage demonstrations
- `tests/` - Test files

## Golden rules

1. **Agents MUST use the ProviderAgent architecture (local CLI), NOT direct LLM API calls.**
   Debate agents are full agent backends driven through their CLI — never plain `DebateAgent` + API calls (no API keys exist for OpenRouter/OpenAI/etc. on this deployment, and that is intentional).
   - `DebateOrchestrator()` defaults to this path; `use_provider_agent=False` selects the legacy `DebateAgent` and is not the architecture of record.
   - Do NOT add UI or config surfaces for LLM API providers/api keys. The Moderator tolerates a missing key and degrades gracefully; the Judge runs on the debate's CLI — keep it that way.
   - Claude Code CLI is the default. Codex CLI (`create_provider("codex", ...)`) is off unless `AD_ENABLE_CODEX=1`: its read-only sandbox blocks writes, not reads or its shell, so enable it only on a runner where a home-directory read canary is refused.
   - Debate text is untrusted input. Keep each CLI invocation in an isolated scratch working directory; retain the Codex read-only sandbox.
   - Claude debaters run on an allow list: `--tools WebSearch` (`--tools ""` when web search is off), `--strict-mcp-config` and `--setting-sources ""`, so no shell, file, MCP or operator-settings tool exists for them; the deny list is a second lock. Web search is on by default and `--no-web-search` turns it off. `tests/test_claude_code_provider.py` pins the command line; `tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live` must print REFUSED.
2. **Keep docs true.** When you change architecture or functionality, update the relevant documentation.
3. **No secrets** in commits. Use `.env` file for local development (see `.env.example`).
   The local gate runs `scripts/scan_secrets.py --self-test`, the tracked-file scan and `--history`; `--history` fails until I-001 is closed. `--candidate` (reads ignored files such as `.env`) is for release freezes.
4. **Translation** - All documentation should be in English.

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

## Configuration

**CLI-backed debaters need no separate LLM API key.** They use the selected
Claude Code or Codex CLI; provider preflight checks that selected CLI is
installed and available before the debate starts.

The judge is a seat on the debate's own CLI with web search off. It writes a
verdict with a JSON footer; without a readable verdict the result says "no
synthesis" and nothing is stored as decided. An *optional* flow-control LLM
decides early termination only; without it the moderator uses a measured
convergence heuristic. Configure one with `MODERATOR_LLM_PROVIDER` plus its
key: OpenRouter, Anthropic, OpenAI or MiniMax. Sourcing the agents_memory
settings loader (`scripts/secrets.sh`) turns this model on, even with a blank
`MODERATOR_LLM_PROVIDER`.
Sourcing agents_memory's `scripts/secrets.sh` in a shell exports
`MODERATOR_LLM_*` there and turns on the optional flow-control model; start
agents_debate from a shell that did not source it.

Access control, when the Feishu webhook server is exposed: set
`DEBATE_CONTROL_TOKEN` (the `/api/*` routes return 503 until you do) and
`FEISHU_VERIFICATION_TOKEN_1..4`. See `.env.example`.

## See also

AGENTS.md (same rules, tool-agnostic) · README.md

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
  - `nodes/` - LangGraph nodes (AgentNode, ModeratorNode, TerminationNode, JudgeNode)
  - `prompts/` - Prompt templates
  - `utils/` - Utility functions
- `examples/` - Example scripts and usage demonstrations
- `tests/` - Test files

## Golden rules

1. **Agents MUST use the ProviderAgent architecture (Claude Code CLI), NOT direct LLM API calls.**
   Debate agents are full agent backends driven through their CLI — never plain `DebateAgent` + API calls (no API keys exist for OpenRouter/OpenAI/etc. on this deployment, and that is intentional).
   - `DebateOrchestrator()` defaults to this path; `use_provider_agent=False` selects the legacy `DebateAgent` and is not the architecture of record.
   - Do NOT add UI or config surfaces for LLM API providers/api keys. Auxiliary nodes (Moderator/Judge) tolerate a missing key and degrade gracefully — keep it that way.
   - Only `claude` CLI is implemented. `create_provider("codex", ...)` raises: `codex_provider.py` is a stub whose `call_agent` always fails.
   - Debaters run with `Bash`, `Write`, `Edit` and `Task` denied and a scratch working directory. Debate text is untrusted input; keep it that way.
2. **Keep docs true.** When you change architecture or functionality, update the relevant documentation.
3. **No secrets** in commits. Use `.env` file for local development (see `.env.example`).
4. **Translation** - All documentation should be in English.

## Common commands

```bash
# Activate conda environment
conda activate agents_debate

# Run a quick debate
python examples/quick_start.py

# Run tests
pytest tests/

# Code formatting
black agents_debate/

# Type checking
mypy agents_debate/
```

## Configuration

**Debaters need no LLM API key.** They are Claude Code CLI sessions; the only
requirement is `claude` on PATH, which `check_environment()` verifies.

An *optional* flow-control LLM decides early termination and writes the final
summary. Without it the moderator uses a measured convergence heuristic and the
judge emits a template. Configure one with `MODERATOR_LLM_PROVIDER` plus its
key: OpenRouter, Anthropic, OpenAI or MiniMax.

Access control, when the Feishu webhook server is exposed: set
`DEBATE_CONTROL_TOKEN` (the `/api/*` routes return 503 until you do) and
`FEISHU_VERIFICATION_TOKEN_1..4`. See `.env.example`.

## See also

AGENTS.md (same rules, tool-agnostic) · README.md

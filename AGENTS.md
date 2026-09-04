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
  - `agents/` - Agent implementations (DebateAgent, PersonaAgent, ProviderAgent)
  - `providers/` - Provider implementations for different AI services
  - `nodes/` - LangGraph nodes (AgentNode, ModeratorNode, TerminationNode, JudgeNode)
  - `prompts/` - Prompt templates
  - `utils/` - Utility functions
- `examples/` - Example scripts and usage demonstrations
- `tests/` - Test files

## Non-negotiable rules

1. **Agents MUST use the ProviderAgent architecture (Claude Code CLI), NOT direct LLM API calls.**
   `DebateOrchestrator()` defaults to it. Only `claude` is implemented;
   `create_provider("codex", ...)` raises because that provider is a stub.
   Debaters run with `Bash`, `Write`, `Edit` and `Task` denied and a scratch
   working directory: debate text is untrusted input.
2. **Keep docs true.** When you change architecture or functionality, update the relevant documentation.
3. **No secrets** in commits. Use `.env` file for local development (see `.env.example`).
   `python3 scripts/scan_secrets.py` runs the same check CI does.
4. **Translation** - All documentation should be in English.

## Commands

See the command block in [`CLAUDE.md`](CLAUDE.md).

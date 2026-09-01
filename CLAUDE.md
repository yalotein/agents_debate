# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`agents_debate` is a **multi-agent debate platform** based on LangGraph that enables multiple AI agents to discuss topics in a virtual conference room and reach consensus or conclusions.

## Start here

1. [README.md](README.md) - Project overview and quick start guide
2. [HOW_TO_DEBATE.md](HOW_TO_DEBATE.md) - How to start a new debate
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
- `config/` - Configuration files

## Golden rules

1. **Agents MUST use the ProviderAgent architecture (Claude Code CLI / Codex CLI), NOT direct LLM API calls.**
   Debate agents are full agent backends driven through their CLIs — never plain `DebateAgent` + API calls (no API keys exist for OpenRouter/OpenAI/etc. on this deployment, and that is intentional).
   - Use `DebateOrchestrator(use_provider_agent=True, provider_type="claude_code")`.
   - Do NOT add UI or config surfaces for LLM API providers/api keys. Auxiliary nodes (Moderator/Judge) tolerate a missing key and degrade gracefully — keep it that way.
   - Only `claude` CLI is actually implemented; `codex_provider.py` is a stub. Codex support requires real implementation first.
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

The project supports multiple AI providers:
- OpenRouter (recommended)
- Anthropic Claude
- OpenAI
- MiniMax

See `.env.example` for configuration details.

## See also

AGENTS.md (same rules, tool-agnostic) · README.md

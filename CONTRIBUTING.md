# Contributing to agents_debate

Thanks for contributing. This file covers the practical conventions you need to
get a change merged. For the deeper system model, read the documentation and
the rules in [`CLAUDE.md`](CLAUDE.md) / [`AGENTS.md`](AGENTS.md).

## Development setup

```bash
# Python 3.11+. Editable install with dev extras (tests, lint).
pip install -e ".[dev]"

# Or using requirements.txt
pip install -r requirements.txt
```

### Conda environment

The project uses a conda environment `agents_debate`:

```bash
conda activate agents_debate
```

See [ENVIRONMENT.md](ENVIRONMENT.md) for detailed environment information.

## Before you push

Run tests locally:

```bash
# Run tests
pytest tests/

# Code formatting
black agents_debate/

# Type checking
mypy agents_debate/
```

## Conventions

- **Keep the docs true** — update documentation when you change architecture or functionality.
- **No secrets** in code, docs, or commits. Use `.env` file for local development (see `.env.example`).
- **Translation** — All documentation should be in English.

## Project structure

- `agents_debate/` - Main package directory
  - `core/` - Core data structures and configuration
  - `agents/` - Agent implementations
  - `providers/` - Provider implementations
  - `nodes/` - LangGraph nodes
  - `prompts/` - Prompt templates
  - `utils/` - Utility functions
- `examples/` - Example scripts
- `tests/` - Test files

## License

This project is licensed under the Mozilla Public License 2.0. See [LICENSE](LICENSE).

# Contributing to agents_debate

Thanks for contributing. This file covers the practical conventions you need to
get a change merged. For the deeper system model, read the documentation and
the rules in [`CLAUDE.md`](CLAUDE.md) / [`AGENTS.md`](AGENTS.md).

## Development setup

```bash
# Python 3.13+. Editable install with dev extras (tests, lint).
pip install -e ".[dev]"

# Or using requirements.txt
pip install -r requirements.txt
```

### Conda environment

The project uses a conda environment `agents-debate` (see `environment.yml`):

```bash
conda activate agents-debate
```

See [ENVIRONMENT.md](ENVIRONMENT.md) for detailed environment information.

## Before you push

Work on a feature branch only; a branch lands through a pull request (the last
paragraph of this section). This repo has no CI; the local gate is the gate. It
runs tests, ruff, black, mypy, the three secret-scan modes, the dependency and
container audits and the wheel build, and ends with a summary:

```bash
bash scripts/gate_local.sh            # tier 1, no services
bash scripts/gate_local.sh --tier 2   # plus a throwaway Postgres and the agents_memory platform
```

Tier 2 needs a container runtime (Apple Container or `C=docker`) and an
agents_memory checkout with its own `.venv` at `AD_GATE_AM_ROOT` (default
`../agents_memory`); see [docs/usage/secrets.md](docs/usage/secrets.md#gate-tier-2).

The pre-push hook, `scripts/hooks/pre-push`, runs the gate (tier 1) before every
push. Install it once per clone: without it a push runs no gate at all.

```bash
git config core.hooksPath scripts/hooks
```

The gate needs the dev extra (`uv sync --all-extras`, which includes pip-audit and build), a running
Docker for the container audit, and network access. A step whose tool is
missing prints `SKIPPED: <step>` and the result is `INCOMPLETE`, not `PASS`.
Until the leaked credentials are rotated (issue I-001), `secrets-history` fails
by name; after rotation the owner adds the dead blobs to
`config/secrets-history-allow.txt`.

Push the branch and open a pull request against the branch the owner names:
`main`, or the integration branch they give you. The owner reviews and merges it;
the author of a branch does not merge it. The State block of
[docs/HANDOFF.md](docs/HANDOFF.md) names the branch and the pull requests of the
current work, and the branch they are against.

## Releasing

A release is the owner's word, taken as it was offered and recorded so. Its steps, as 0.2.0's were
([the record](docs/changelogs/2026-12-04-release-0.2.0.md)): the version in the four places
`tests/test_version_is_one_thing.py` holds; `docs/release_notes_vX.Y.Z.md`; `CHANGELOG.md`'s
section; a search for every sentence the release makes false ("not tagged", "candidate", a
fallback to a branch), in every living record and not the notes alone; the local gate on the
release tree and its result written where the notes record runs; an independent read before the
tag; the branch pushed, its outgoing range read with the repository's scanner first; an annotated
tag with a message in v0.1.0's shape; the tag pushed; the GitHub release titled in v0.1.0's
shape, with the notes as its body and their relative links made absolute at the tag; then the
dated changelog, the plan and its tracker, both boards and the handoff. The notes are the
tag's text: after the tag they are not edited on the branch; a fault found in them is written
into the dated changelog, and the next release's notes take it from there.

## Conventions

- **Keep the docs true** — update documentation when you change architecture or functionality.
- **No secrets** in code, docs, or commits. The Python examples load a repository `.env` when there is one (the template `.env.example` names one variable, `DEBATE_DEBUG`; see [ENVIRONMENT.md](ENVIRONMENT.md)), and the service and the runner never read `.env`: they take their settings from `secrets.env` ([docs/usage/secrets.md](docs/usage/secrets.md)). Both files are git-ignored and are never committed.
- **Translation** — every document is written in English. The README, the install guide and the user guide also keep a Chinese mirror (`README_zh.md`, `docs/installation_zh.md`, `docs/user_guide_zh.md`) in step with their source. The one other Chinese document is the older `docs/resource_citations_zh.md`, a short note of its own and not a mirror.

## Project structure

- `agents_debate/` - Main package directory
  - `core/` - Core data structures and configuration
  - `agents/` - Agent implementations
  - `providers/` - Provider implementations
  - `engine/` - Set-up, LangGraph nodes and the run lifecycle
  - `prompts/` - Prompt templates
  - `utils/` - Utility functions
- `examples/` - Example scripts
- `tests/` - Test files

## License

This project is licensed under the Mozilla Public License 2.0. See [LICENSE](LICENSE).

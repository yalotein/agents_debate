# examples

Runnable Python examples of the debate engine. They run one debate in this process through
the Python API; they are not part of the pytest suite (that lives in `tests/`). To run a
debate that a team can follow, use `agents-debate run` against the debate API instead (see
[HOW_TO_DEBATE.md](HOW_TO_DEBATE.md)).

Examples that start authenticated CLI sessions (paid model calls) require
`--confirm-live`. This includes `quick_start.py` and `run_provider_debate.py`. Such flags are explicit authorization, not dry-run modes. Each guarded command checks its configuration before starting its provider.

The old Feishu bot scripts, the mention demos and their long-poll clients were removed with
the in-process Feishu agents (plan row 5.6). Feishu comes back as a bridge that is a client of
the debate API.

The memory example that wrote to agents_memory through a database login was removed with that
path (plan row 8.1). A debate reaches memory only through agents_memory's HTTP front door, with
the caller's own credential (see [docs/agents_memory_integration.md](../docs/agents_memory_integration.md)).

| Path | What it is |
| --- | --- |
| [HOW_TO_DEBATE.md](HOW_TO_DEBATE.md) | How to start a debate: `agents-debate run`, or `quick_start.py` |
| [README.md](README.md) | This file |
| [quick_start.py](quick_start.py) | One debate on the Python API with your own topic and seats |
| [run_provider_debate.py](run_provider_debate.py) | One debate through `DebateOrchestrator` and `ProviderAgent` |

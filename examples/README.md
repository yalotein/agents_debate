# examples

Runnable Python examples of the debate engine. They run one debate in this process through
the Python API; they are not part of the pytest suite (that lives in `tests/`). To run a
debate that a team can follow, use `agents-debate run` against the debate API instead (see
[HOW_TO_DEBATE.md](HOW_TO_DEBATE.md)).

Examples that start authenticated CLI sessions (paid model calls) require
`--confirm-live`. This includes `quick_start.py`, `run_provider_debate.py`, and
`verify_memory_integration.py`. Such flags are explicit authorization, not dry-run modes. Each guarded command checks its configuration before starting its provider.

The old Feishu bot scripts, the mention demos and their long-poll clients were removed with
the in-process Feishu agents (plan row 5.6). Feishu comes back as a bridge that is a client of
the debate API.

| Path | What it is |
| --- | --- |
| [HOW_TO_DEBATE.md](HOW_TO_DEBATE.md) | How to start a debate: `agents-debate run`, or `quick_start.py` |
| [README.md](README.md) | This file |
| [quick_start.py](quick_start.py) | One debate on the Python API with your own topic and seats |
| [run_provider_debate.py](run_provider_debate.py) | One debate through `DebateOrchestrator` and `ProviderAgent` |
| [verify_memory_integration.py](verify_memory_integration.py) | One debate that writes its findings to agents_memory |

# providers

Agent CLI providers used by debaters, the offered provider for seats answered from outside, and the A2A provider for remote agents.

| Path | What it is |
| --- | --- |
| [__init__.py](__init__.py) | File |
| [base.py](base.py) | File |
| [claude_code_provider.py](claude_code_provider.py) | File |
| [codex_provider.py](codex_provider.py) | File |
| [a2a.py](a2a.py) | `A2AProvider`: an `a2a` seat played by a remote A2A 1.0 server over the HTTP+JSON binding; card fetch and pin, send, poll, cancel, the probe turn, the sealed credential, the egress rules of each call |
| [offered.py](offered.py) | `OfferedProvider`: a `connected` or `human` seat, answered through `turns.submit`; the runner binds it to the turn row |
| [process.py](process.py) | The one child-process runner both CLI providers use: environment allow list, process-group stop, timeout, output cap |

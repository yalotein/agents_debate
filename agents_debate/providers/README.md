# providers

Model and Feishu provider adapters used by debate agents.

| Path | What it is |
| --- | --- |
| [__init__.py](__init__.py) | File |
| [base.py](base.py) | File |
| [claude_code_provider.py](claude_code_provider.py) | File |
| [codex_provider.py](codex_provider.py) | File |
| [offered.py](offered.py) | `OfferedProvider`: a `connected` or `human` seat, answered through `turns.submit`; the runner binds it to the turn row |
| [process.py](process.py) | The one child-process runner both CLI providers use: environment allow list, process-group stop, timeout, output cap |
| [feishu_longpoll_client.py](feishu_longpoll_client.py) | File |
| [feishu_provider.py](feishu_provider.py) | File |

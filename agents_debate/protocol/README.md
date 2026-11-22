# protocol

The discussion protocol v2 ([design 11](../../docs/plans/2026-11-21-three-layer-rescue/design/11-discussion-protocol-and-remote-agents.md)), read by code from untrusted speeches.

| Path | What it is |
| --- | --- |
| [__init__.py](__init__.py) | Package marker |
| [footer.py](footer.py) | Speech contract v2: `parse_speech` splits a speech into its prose and its JSON footer (`speech-footer/2`, a strict Pydantic model); a missing or broken footer is marked `absent` or `failed` with one fixed code, never fatal; the format text a debater is given and the one-line reminder after a broken footer |

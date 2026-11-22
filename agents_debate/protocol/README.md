# protocol

The discussion protocol v2 ([design 11](../../docs/plans/2026-11-21-three-layer-rescue/design/11-discussion-protocol-and-remote-agents.md)), read by code from untrusted speeches.

| Path | What it is |
| --- | --- |
| [__init__.py](__init__.py) | Package marker |
| [footer.py](footer.py) | Speech contract v2: `parse_speech` splits a speech into its prose and its JSON footer (`speech-footer/2`, a strict Pydantic model); a missing or broken footer is marked `absent` or `failed` with one fixed code, never fatal; the format text a debater is given and the one-line reminder after a broken footer |
| [ledger.py](ledger.py) | The claim ledger (design 11 section 4), pure functions over a list of entries: a parsed footer moves claims (`open`, `contested`, `conceded`, `agreed`, `unanswered`), replies and questions, item by item, and an item it cannot apply is dropped and counted; the obligations a seat must answer next (unanswered attacks on its claims, open questions put to it, oldest first, at most 8, labels and seat letters only); the room's questions and flags; the close after the last round; the five blind-spot sources |

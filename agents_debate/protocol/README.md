# protocol

The discussion protocol v2 ([design 11](../../docs/plans/2026-11-21-three-layer-rescue/design/11-discussion-protocol-and-remote-agents.md)), read by code from untrusted speeches.

| Path | What it is |
| --- | --- |
| [__init__.py](__init__.py) | Package marker |
| [evidence.py](evidence.py) | Evidence states (design 11 section 6) of a footer's sources: `cited`, `reachable` (the link checker, 4 per speech, cited sources first; `null` when not checked), `grounded` (the seat's own search results this turn; `null` when the hub cannot see its tools) and `contradicted` (a standing rebut by another seat that cites a source of its own) |
| [footer.py](footer.py) | Speech contract v2: `parse_speech` splits a speech into its prose and its JSON footer (`speech-footer/2`, a strict Pydantic model); a missing or broken footer is marked `absent` or `failed` with one fixed code, never fatal; the format text a debater is given and the one-line reminder after a broken footer |
| [ledger.py](ledger.py) | The claim ledger (design 11 section 4), pure functions over a list of entries: a parsed footer moves claims (`open`, `contested`, `conceded`, `agreed`, `unanswered`), replies and questions, item by item, and an item it cannot apply is dropped and counted; the obligations a seat must answer next (unanswered attacks on its claims, open questions put to it, oldest first, at most 8, labels and seat letters only); the room's questions and flags; the close after the last round; the five blind-spot sources; what a blind opener may see (`blind`) |
| [stages.py](stages.py) | Stages (design 11 section 5): what each stage's footer must hold (`misses`: `NO_CLAIM`, `NO_CROSS_QUESTION`, `OBLIGATION_SKIPPED`, `NO_CHANGE_MY_MIND`, `LATE_CLAIM`; stored with the speech, never a failed speech) and the early stop on ledger facts only (B16: from round 3, every active debater's footers parsed in the last two rounds, each owns a claim, nothing added, no claim open, no unanswered attack, no open question) |

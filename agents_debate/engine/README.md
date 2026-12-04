# engine

The debate engine: set-up, the LangGraph nodes and the one run lifecycle.

| Path | What it is |
| --- | --- |
| [__init__.py](__init__.py) | Public names: `DebateOrchestrator`, `quick_debate`, `install_signal_reapers` |
| [graph.py](graph.py) | Set-up: seats, the judge provider, readiness probes, the compiled graph |
| [run.py](run.py) | `DebateOrchestrator.run_debate`, the in-process run of the Python API (returns the result, writes no file); `quick_debate` |
| [shutdown.py](shutdown.py) | Signal and interpreter-exit clean-up of live debates |
| [slots.py](slots.py) | Process-local cap on concurrent debates |
| [moderator.py](moderator.py) | Moderator node: the stage from the round count, the next speaker (the first one moves a seat each round), the early stop on ledger facts |
| [termination.py](termination.py) | When a debate ends (the closing round, all muted, stop, a time limit); round overlap |
| [speaker.py](speaker.py) | Agent node: ask one seat, with the room's interventions and the run's stop; the speech footer into the claim ledger |
| [accept.py](accept.py) | After a seat answers: citations, the failure circuit |
| [judge.py](judge.py) | Judge node: the judge's instruction (`build_judge_instruction`: every agent text fenced, each seat's final position, the evidence table and the blind spots beside the transcript and the ledger, the whole capped like a debater's with each part left out named), the judge seat and its synthesis |

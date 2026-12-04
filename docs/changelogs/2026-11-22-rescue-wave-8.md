# 2026-11-22 · Rescue Wave 8: memory through the front door

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-294 to NEW-324). Rulings F67-F73: [design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

Wave 8 ran in its own worktrees (agents_debate `rescue/w8-memory`, agents_memory
`rescue/am-w8-contract`) and was brought onto the review branch (`a63071c`..`00a8cc7`, web types
`630c0d3`, `ad8c3a7`); agents_memory's branch `rescue/2026-11-21-memory-hardening` was
fast-forwarded to `fbc29138`.

## What was done

- **Front door (8.1).** agents_debate reaches agents_memory only through its HTTP tool API with
  the caller's own credential: a client for seven tools (F67) with a version handshake that names
  the tool and argument on a mismatch. The database login path, `utils/memory.py` and the tests
  that ran on hand-made fakes are deleted. `doctor` checks memory with a fresh handshake and
  asks for the caller's identity past the cache.
- **Recall at start (8.2).** `debates.start` recalls up to three earlier debates by title (or by
  semantic search when it is healthy), never the debate itself, in 5 s, with labels that keep
  speaker, stance and final state, fenced as unverified. A2A seats get no recalled lines unless the
  host turns `memory.share_with_remote` on (one audit row, F69). Recall asks agents_memory for no
  model narrative.
- **Publish (8.3).** A host publishes a finished debate as a Debate Record once; repeats write
  nothing; a second host gets the stored record (F72). Text a person wrote goes only with the
  host's `human_text` tick (F71). Publishing waits out agents_memory's rate limit and resumes from
  saved progress. A follow-up (`from_debate_id`) recalls its parent first and carries the parent's
  open items in `carried[]` (F70, F73).
- **One contract test (8.4).** `tests/contract/test_memory_front_door.py`, run by both repos'
  gates on real services. agents_memory's gate step `ad-contract` runs it against a named
  agents_debate checkout and blocks the result when it cannot run.
- **agents_memory side.** The Workbench shows each published source under its claim (a bounded
  label pattern); `recall_investigation` takes `narrative`; `secrets.sh` exports no flow-control
  model; the `extensions/platform/app.py` marker is gone.
- **Review.** agents_debate: 8 findings, 2 High (publish could never finish past the rate limit;
  a room flag reached memory without the tick), all fixed. agents_memory: 8 findings, the
  reviewer's High downgraded by the skeptic to Medium, fixed with the other Medium and Lows.
- **Check, run by the coordinator** on the merged review branch (`630c0d3`): agents_memory's full
  gate against it: `ad-contract: PASS 8 passed (agents_debate 630c0d3ececf dirty=no)`,
  `result: PASS`. agents_debate's gate `--tier 2`: every step PASS (tests 891 passed, tier 2 135
  passed, web) except `secrets-history` (I-001). The 8 contract tests cover the check: debate 2
  on a related Chinese topic recalls debate 1 by title and not itself; a second member reads the
  published record and its sources in the Workbench; a non-member is refused by both services;
  republishing writes nothing.

## What was not done

- Web screens for memory: the publish dialog, the follow-up flow, the lineage page, the Memory
  tab in the room: join row.
- Rows the removed database path wrote into agents_memory need the owner's one-time move or drop
  (SQL in [agents_memory integration](../agents_memory_integration.md)).
- Deploy order: agents_debate needs agents_memory `073737f0` or later; deploy agents_memory first.

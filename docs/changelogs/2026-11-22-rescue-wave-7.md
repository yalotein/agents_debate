# 2026-11-22 · Rescue Wave 7: discussion protocol v2

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-198 to NEW-226). Rulings F47-F53: [design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

Wave 7 ran in its own worktree beside Waves 6 and 9 and was brought onto the review branch
(`69d89d4`..`9d3045a`, plus merge follow-ups `f5efc6c` and `57b81cc`).

## What was done

- **Speech contract v2 (7.1).** A speech is prose plus one fenced JSON footer (claims, replies
  to named claims, answers, open questions, sources). A broken footer is kept and marked, never
  fatal; empty prose is a failed speech (F47).
- **Claim ledger (7.2).** Claims, replies, questions and blind spots are rows written in the
  same transaction as the accepted speech. A seat is told "You must answer: A1 (attacked by seat
  B)" with labels only outside the fence. Five blind-spot sources: unanswered attack,
  unanswered question, unexamined claim, room flag, judge note. `ledger.get` on every face.
- **Stages (7.3).** Blind opening, cross-examination (4 rounds or more), rebuttal, closing, from
  the round count; the first speaker rotates; early stop only on ledger facts.
- **Evidence states (7.4).** Each cited source is reachable, grounded (seen in the seat's own
  search results), contradicted, or not checked (F51).
- **Result document (7.5).** `debate-result/1`: positions, claim map (agreed, contested,
  unanswered attacks, unexamined, conceded), evidence table, open questions, blind spots,
  dissent, method with footer counts, and the judge's synthesis, which now reads the ledger.
  The same document on HTTP, CLI (`result show`) and MCP.
- **Review.** 12 findings; the one High (the ledger handed to a seat was cut from the end, so
  the newest claims and duties fell off) was confirmed and fixed with ten others.
- **Close-out.** Empty prose, unresolved sources, withdrawn rebuts (F52), a stop with no runner
  now closes the ledger, test order, a false citation doc line.
- **Check, run by the coordinator.** Lane gate: every step PASS except `secrets-history`;
  scripted debate: A's rebutted claim unanswered, C's question unanswered, two blind spots, a
  broken footer kept and marked. On the review branch: tier 2 111 passed; tier 1 2 failed, both
  NEW-178 (row 8.1). Live, real Claude CLIs with web search, 3 rounds: completed; footers 5 of 6
  parsed (one absent, kept and marked); claim map 3 agreed and 6 unexamined; 9 evidence rows
  (reachable, grounded and not checked all seen); 1 unanswered open question; 10 blind spots
  (5 judge notes, 4 unexamined claims, 1 unanswered question); judge synthesis with confidence
  0.6 naming decisive claims by label; two members' streams identical; 10 of 10 interventions
  delivered.

## What was not done

- The web result screen and ledger panel, a human seat answering duties from the browser
  (F53), and a debater answering a seat that never spoke (NEW-173): the join row after Wave 6.
- `result show --format` and `debates export --format md` from design 20: join row.
- Memory in the result (`memory` is empty until Wave 8); `carried[]` with B7 in Wave 8.

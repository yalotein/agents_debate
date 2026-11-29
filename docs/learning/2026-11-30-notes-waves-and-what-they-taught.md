# 2026-11-30 · The notes waves: what closing Low rows taught

Lessons from waves L, M, N and O of the 2026-11-21
[rescue plan](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md), run from 2026-11-28 to
2026-11-30, each of which closed the notes the wave before it left. Their records are the four changelogs of
2026-11-29 and 2026-11-30. Each lesson cost a review round or a rerun.

1. **A verdict reads the tool's own words, not its exit.** The Codex read canary printed REFUSED when the
   debater's shell commands merely failed, whatever made them fail. On a host where Codex can read the disk, a
   model that fumbled the path opened the kind (WS-1, fixed in `8ad0cf5`). A refusal now needs a failed command
   whose own output shows a permission denial; any other failure prints INCONCLUSIVE. A gate that decides from an
   exit code decides from the least informative part of the evidence.
2. **A unit suite is hermetic only where nothing listens at the page's origin.** A page still at work after its
   case had ended asked again; the case had already unstubbed `fetch`, so the request went to jsdom's
   `http://localhost:3000`, where a real server answered on the development host. Its `Date` header was measured
   into the module-level clock and the next case read it. One run in eight failed, and nowhere else (row O.1,
   fixed in `4730f7f`). The harness now makes the page's `fetch` refuse (`web/src/testSupport/noNetwork.ts`). A
   test that passes on one machine and fails on another is reaching out.
3. **A carried clock is anchored again at every answer.** A step of the browser's clock moved every room timer;
   the fix carried the moment on the monotonic clock (`8ad0cf5`). Then a system sleep left that moment behind by
   the time slept, through every later answer, because the next answer found the same offset and kept the old
   anchor (WS-5, fixed in `46f98fb`). Each fix moved the bound, and the records name the one that remains: the
   time between a sleep and the page's next answer.
4. **A row's reach is written once, in the plan as on the board.** The plan's row M.2 promised a failing test's
   report with no session at all; the board's row named the test's parameters. The builder built the board's
   scope and flagged a ruling needed, and the lane's review found the difference (WM-1). When a plan widens a
   row, it names the build that widens it.
5. **The last wave for Low notes is decided in the plan.** Each of the four waves closed the notes before it and
   left ten to seventeen new ones, all Low and none blocking a release. Wave O's section says it is the last, and
   its records say what it leaves, each with its row and its reason (I-108, I-109, I-113 to I-115). A tail
   without an end is a choice, not a state.
6. **The owner's runner claims a test's debates.** A tier-2 case that starts a debate on the owner's stack is
   claimed by the owner's runner within a second, where the case assumed its own process ran it; the first run
   could fail and leave a team and a debate behind. Its teardown now stops, waits and deletes whatever one delete
   answers, and the documents say to run it with the runner stopped (WS-3, fixed in `8ad0cf5`).

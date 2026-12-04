# 2026-11-30 · Rescue wave O: the last small notes closed, with the wave's review, the whole-system review of the delta and its Check

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-759 to NEW-783: twenty-five rows; thirteen open, each with its board row).
Evidence: the tables and lists below, the [register](../review/2026-11-21-three-layer-review/01-findings-register.md), the
[tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml), the gate's summary and its
step logs, the [board](../issues/README.md), and rulings F104, F106 and F109 in the
[design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

## What this entry is

The records of wave O, the last small notes of waves M and N that are the dev worker's and need no decision: I-108 (the
report scrubber's two limits), I-109 (the acceptance spec's other stale lines), I-111 (the relative time outside the room)
and two of I-113's four notes (F106's figure, NEW-756; the judge's transcript, NEW-757). Left open on purpose, as the
plan's wave O section says: I-106 (the owner's deployment decision), I-107 and I-110 (the owner's call under ruling F108),
I-112 (a limit of the guard's kind), NEW-754 (a split when a change next adds to the file) and NEW-755 (mypy over `tests/`,
a hygiene wave of its own). The wave was built in one lane (branch `rescue/wave-o`) on 2026-11-29, the test first: row O.1
in two commits, O.2 in three and O.3 in two, cherry-picked onto `review/2026-11-21-three-layer-review` as `c1873e2` to
`b420678`, each the same patch as its source. The wave ended with two reviews, the lane's own (two findings, both Low) and a
whole-system review of everything since the last one's end (`e3c4b3d`), which found eight (one Medium and seven Low) and no
Critical or High, both ended on 2026-11-29 by the host's clock, and with two fix commits, cherry-picked as `46f98fb` and
`576c5d0`, each the same patch as its source: nine commits in all. These records were written on 2026-11-30 by the host's
clock (CST, UTC+8; in UTC the evening of 2026-11-29) on `576c5d0`. They record five things: what each row closed, the two
reviews and their fixes, the Check (the gate with tier 2 on the wave's tree) and what stays open. The records step ran no
gate, no tier-2 test and no live check; what it ran itself is in "Checks run while writing these records". Every commit
named here is the one its review branch carries.

The plan says of this wave that it is the last opened for Low notes, and that what its builders note beyond its rows is
recorded with a row and a reason. What that leaves, plainly: fourteen notes were written beyond the rows (NEW-769 to
NEW-782), one of them closed with its cause and thirteen open, and each of the thirteen is a row of the register with its
reason and an open row on the board; no wave is opened for them. Some of those rows wait on nobody: I-109's three stale
families of the spec, I-115's two small notes of the web app, and I-113's notes of the test files (a test's docstring, two
warnings of the tier-1 run, and mypy over `tests/` as a wave of its own). They stay on the board until the owner asks for a
wave or a change touches their file; each is Low and none blocks a release.

Who ran what, in this entry: the rows' test counts are the rows' own accounts, as their commit messages and their answers
to the coordinator hold them, run in the lane unless a line says otherwise; the fixes' are the fixer's; the reviews' are the
reviewers'; the second pass's runs are its own; the gate is the coordinator's run, and its step logs were read again for
this entry; what the records step read or ran itself is marked so.

## The commits

As `git log` shows them on the review branch, from the base `db953cb` (the plan's wave O section) to `576c5d0`. Each
review commit was compared with its source in the lane by `git patch-id --stable`: the same patch, nine times (read by the
records step from this checkout's object store; no command was run in the lane).

| Commit | What | Files | Size |
|---|---|---|---|
| `c1873e2` | Row O.1 (1 of 2): a collection error's report is scrubbed as a failing test's is, and a value under a credential's name is replaced whatever its shape; what the scrubber leaves alone is named | 6 | +414, −38 |
| `4730f7f` | Row O.1 (2 of 2): a web unit test reaches no server: a setup file makes the page's `fetch` refuse | 4 | +57, −1 |
| `0e79345` | Row O.2 (1 of 2): the acceptance spec's other stale lines say what the tree has or are dated | 3 | +121, −10 |
| `b35aca9` | Row O.2 (2 of 2): F106's figure is counted again with the mention block, and the cap that does not reach that block is dated (ruling F109) | 2 | +5, −4 |
| `83ae5f1` | Row O.2 (3 of 3): ruling F109's count of waiting interventions corrected, 32 in the opening and 38 in a stage that shows speeches | 1 | +1, −1 |
| `fc5e760` | Row O.3 (1 of 2): the Debates list's time is a time element, and six pages draw a relative time again as the clock that does not step turns, through one page clock | 14 | +272, −33 |
| `b420678` | Row O.3 (2 of 2): the judge's transcript is built in one call, its prompt unchanged byte for byte | 3 | +46, −8 |
| `46f98fb` | The reviews' fix (1 of 2): WO-1, WO-2, WS-1 to WS-5, WS-7 and WS-8 | 16 | +256, −62 |
| `576c5d0` | The reviews' fix (2 of 2): WS-6, records: three board rows and their register entries dated on the tree | 2 | +8, −8 |

The nine commits change 38 files, +1153 and −138 (`git diff --shortstat db953cb 576c5d0`). `46f98fb` is the last commit that
changed anything but records; `576c5d0` changed the board and the register alone. No commit of the wave touches
agents_memory.

## What each row closed

### O.1 (`c1873e2`, `4730f7f`): the scrubber's reach and the suite's door (I-108; NEW-749; NEW-769)

- **A collection error's report is scrubbed as a failing test's is.** `pytest_make_collect_report` is the fourth hook
  `tests/conftest.py` imports by name, a wrapper as the test report's is and `tryfirst`, the outermost, so that the capture
  plugin has appended what a module wrote at import to the report's sections before this one reads them
  (`tests/report_redaction.py:204-216`); both hooks call one `_scrubbed` (`:179-190`): a failed report's `longrepr` becomes
  its scrubbed text when, and only when, the text changes, and the captured sections of every report are scrubbed. Shown
  before the change, by the row, with a made-up session on a module that raised at import in a frame holding it: under the
  gate's `-q` the session stood whole in the report's "Captured stdout" section, which the terminal prints under the error;
  one line under `--tb=long` and one under `--full-trace`; the module's globals under `--showlocals`. Now each prints the
  placeholder, and what a reader needs stays: the error, its cause and its place.
- **A value under a credential's name is replaced whatever its shape.** `NAMES` (`tests/report_redaction.py:84-104`: the
  settings the package reads by name, `provision`'s three role passwords and the owner DSN, the Feishu bridge's,
  `Person.token`, `token`, `password` and the tests' `PASSWORD`), `_ASSIGNED` (`:127-131`) and `_by_name` (`:155-160`), in
  the forms a report writes: `name = 'value'` in a frame's argument and a locals line, `name="value"` and `"name": "value"`
  on a captured or a logged line, and `--name="value"` on a command line. The placeholder names the name
  (`password = '<password>'`, `AD_DSN = '<AD_DSN>'`); a value a shape already names keeps that name (`token = '<session>'`;
  a DSN keeps its lead, its host and its database). So a turn token under `token` and a role's password under `password`
  are reached.
- **What the scrubber still leaves alone**, the module's "Left alone" list (`tests/report_redaction.py:39-50`), dated
  2026-11-29 by the row and three times since by the reviews' fix (WO-2, WS-3 and WS-7): a bare token with no prefix and no
  name; a value under a name nobody listed (`bearer`, `credential`, a dict of passwords by role, the bridge's
  `settings_from` locals `secret` and `key`), with a dot before it (an attribute's, or the last part of a dotted catalogue
  key) or not in quotes (`password=None`); a value whose name pytest's cut took; fewer than eight characters of a
  credential after an ellipsis, or eight to fifteen of its letters with no digit; a skip's reason; a collection error before
  the root conftest is loaded, at pytest's start; an internal error's traceback under `--full-trace`, where every frame's
  arguments print and no report is made for the hooks to see; `-s` and the live log, which are no report; a warning raised
  before the module is loaded. Each is a limit named, not a defect left: nothing in the text says such a value is a
  credential, and the list grows only from the code that makes a value. They are what keeps I-108 open, as NEW-773.
- **The web unit tests reach no server** (`4730f7f`). The failure the coordinator's run of the web step met in one command
  was reproduced and cured, though it was not the one the coordinator named (below). In `pnpm -C web test` on the
  development host `src/j7Web.test.ts` failed about one run in eight and passed alone every time: `expected 'Seen 23 Nov
  2026' to be 'Seen 1 minute ago'` at `web/src/j7Web.test.ts:345`. Proven by the row by instrumenting
  `web/src/serverClock.ts` for one run, then restored: in the failing case the server's clock was measured four times, and
  the fourth had a `Date` six days from the case's fake clock. A page still at work once its case was over
  (`web/src/pages/Settings.vue:55-79`) asked again after the case's `vi.unstubAllGlobals()`; the request went to the page's
  own origin, `http://localhost:3000`, jsdom's page, where `web/src/api/client.ts:60` sends, and a real server of the
  owner's answers on that port on the development host; `:79` measured its `Date` header into the module-level clock that
  the next case read. The suite was described as hermetic and was not, on that host. The fix, at the harness level:
  `web/vite.config.ts:41` names `./src/testSupport/noNetwork.ts` in `test.setupFiles`, and the file (new, 21 lines) makes
  the page's `fetch` one that refuses, put in place with `Object.defineProperty` rather than `vi.stubGlobal`, because
  vitest 5.1.1 keeps the first descriptor it met as the one to give back, so a case's own stand-in is unstubbed to the
  refusing one and never to the real one; a late request's answer is then the client's `OFFLINE`, as to no server. No
  product code changes. The host dependence is named in the rule: where nothing listens at the page's origin the suite was
  hermetic, and where something does it was not.
- **Tests.** By the row's account. Red first, the new test before the change, `pnpm -C web exec vitest run
  src/testSupport/noNetwork.test.ts`: `Tests 2 failed (2)`, both `AssertionError: promise resolved "Response { status: 200,
  ... 'x-powered-by': 'Nuxt' ...`, the real server's answer; green after, `2 passed`. Reproduced before the change,
  `pnpm -C web test`: `60 idle full runs: pass=53 fail=7`, each failure the j7Web line above; beside a parallel pytest run,
  `12 runs: pass=11 fail=1`; the file alone, `60 runs: pass=60`. Green after the change: `60 idle full runs: pass=60
  fail=0`, and `12 runs: pass=12 fail=0` with `Test Files 55 passed (55)` and `Tests 400 passed (400)`; on the committed
  tree `pnpm -C web test` exit 0 with the same counts, and the three files of the harness, j7Web and j8Room green (2, 9 and
  18 tests). `pnpm -C web lint` exit 0 with `2 problems (0 errors, 2 warnings)`, both in `MemoryTab.vue`, older than the row;
  `typecheck` exit 0; `test:locales` `11 passed`; `build` exit 0. Seven document, size and secrets files of pytest `68
  passed`; `scripts/scan_secrets.py` clean on everything staged. The scrubber's reach: `tests/test_report_redaction_reach.py`
  (new), by the row's account 12 cases, 10 failed on the tree before the change, and 15 mutations of the module each fail
  at least one test of the two files.
- **The failure the coordinator named is not fixed, because it was not reproduced.** `src/j8Room.test.ts`, "is dismissed
  once the reader's scroll has come to rest (desk)", `web/src/j8Room.test.ts:124`, failed 0 times in about 100 runs of the
  whole web suite (idle, under 12 and 24 busy loops, beside a parallel pytest run, with the server clock instrumented),
  about 45 runs of the file alone and 750 iterations of its own sequence. Every guard that can keep the card was read by
  the row (`web/src/pages/room/follow.ts:63-132`: `own`, reset on jsdom's next animation frame; `readers()`; `atEnd()`; the
  scroll event's target against `band`), and a measure of the server clock stamped with the real clock, injected at three
  points of the desk sequence, left the card's going unchanged. The row did not change that test: making it wait longer
  would be loosening a timing assertion to pass a failure it could not see. So row O.1 closed its two limits and stands
  partial for that one failure, which is NEW-771, kept open at I-114 so that a recurrence has a row.
- **Documents and dated notes.** The module's docstring names the fourth hook and the "Left alone" list;
  `tests/README.md`'s row for `conftest.py` (`tests/README.md:29`) says four hooks and its row for `report_redaction.py`
  (`:30`) names the collection error's report (I-108); F104's row in the design README (`design/README.md:250`) carries the dated note of both
  limits; and `web/README.md` carries the rule under "Rules the checks hold" (`:310-318`): a unit test reaches no server, how a case
  stands its own answer in, and what happened on 2026-11-29.
- **What the row left, each with its row now:** `load()` on the Settings page goes on asking after the page is unmounted,
  harmless in production and not changed on purpose (NEW-770, I-115); the two lint warnings of `MemoryTab.vue:29-30`, older
  than the row (NEW-772, I-115); the names `NAMES` does not hold (NEW-773, I-108); and the two warnings of the tier-1 run
  (NEW-774, I-113).
- **Not run by the row:** the gate itself, its tier-2 step, `pnpm -C web install`, `check:api` (no dependency and no API
  model changed), Docker.

### O.2 (`0e79345`, `b35aca9`, `83ae5f1`): the spec's lines, F106's figure and ruling F109 (I-109; NEW-750; NEW-756 of I-113)

- **The spec's eight lines** (`tests/acceptance/specs/feature-plan.md`), in the voice of row N.2's dated lines: P14 (`:164`)
  corrected, Codex being offered only where `AD_ENABLE_CODEX=1` is set and its read canary prints REFUSED (rulings F35 and
  F99), where it said Codex "remains an explicit unsupported stub"; H13 (`:180`), A01 (`:232`), A02 (`:233`) and A03
  (`:234`) dated as retired (the legacy CLI's command loop, wizard, quick and demo modes, deleted by plan row 5.6,
  `2a6b2cb`, with what stands in their place); A04 (`:235`) corrected and dated (`--rounds` and `--seat` on
  `agents-debate run`; `--agents` and `--human` were the legacy CLI's flags); A16 (`:247`) and the checklist's criterion
  (`:375`) corrected and dated ("flow LLM" and "flow control", deleted by plan row 3.2, `ab4d1ad`). A02 and A04 were not
  named by NEW-750; they are the same family beside the lines it named. Held by three cases in
  `tests/test_docs_gate_and_env.py` (`:161`, `:188`, `:204`): a line that names what a plan row deleted is dated, names the
  plan row and a commit in the tree's history and says retired where something was deleted; P14's condition is the README's
  and the Codex provider reads the flag; what the spec names in place of the legacy CLI is in the tree, read through
  `build_parser`. `tests/README.md`'s acceptance row says three passages of the spec are held (it said two).
- **F106's figure, counted again with the mention block.** The F106 row in the design README (`design/README.md:252`)
  carries the dated note (2026-11-29; I-113, NEW-756), one line: in a stage that shows speeches at every maximum at once the template's own
  text 4,728 + the topic's block 2,215 + the brief's 20,434 + a ledger section past its cut 12,869 = 40,246, and 120,000 −
  40,246 = 79,754 characters of history; one waiting intervention takes its block (2,521) and leaves 77,233, each further
  one 2,093; the longest entry a speech makes is 65,536 + 89 = 65,625, so it fits while at most 6 interventions wait and is
  kept in part from 7 (the room is 64,675), the corner row N.4 built. Design 11 lines 197 and 467 are dated (the file keeps
  its 499 lines).
- **Ruling F109** (`design/README.md:255`), written by the row: what holds a debater's instruction to its cap when the room
  has much to say. Design 11 line 197 says an instruction "is at most 120,000 characters"; design 10 line 333 says the next
  speaker gets every waiting intervention, each of at most 2,000 characters, and as many as 50 may wait. The two cannot
  both hold at every maximum, and built, `history_under_cap` (`agents_debate/agents/provider_agent.py:78-92`, called at
  `:271-274`) cuts the history alone: no cut reads the mention block. Dated, not built, since no option is both stricter and
  smaller (a cut of the mention block, or fewer interventions in one instruction, is a third marker and a rule against
  design 10 line 333). **RULING NEEDED:** the owner's call between the dated line and a cap that reaches the mention block.
  The third commit `83ae5f1` corrects one phrase of F109, its count of waiting interventions being the opening's, 32, and 38
  in a stage that shows speeches; it was not amended into the second, amending being forbidden in the lane.
- **Plainly, the premise of NEW-756 did not hold as stated.** The room for a speech history is wider than F106's 69,900 and
  row N.4's 66,627, not about 1,000 narrower, because both set the recall block beside a speech history, which no
  instruction does (the block is fenced into the opening instruction alone, where an opener's history holds no other seat's
  speech). And the mention block was under-counted: a person's words reach a debater as an intervention of at most 2,000
  characters (`agents_debate/service/interventions.py:30`; the 500 of `agents_debate/service/control.py:39` is a control
  event's note, which no instruction holds), and up to 50 may wait for one instruction (`WAITING_MAX`,
  `agents_debate/service/interventions.py:23`; `agents_debate/runner/drive.py:376-383`). So the corner row N.4 built is
  reached today, from 7 waiting interventions of 2,000 characters at every other maximum, with the fixed text as it is and
  no growth of it; and from 38 the cap is not held at all (by the row's probe on the tree of `4730f7f`: 120,324; 145,440 at
  50 in a stage that shows speeches, where nothing of the history stays and its place is the cut's marker, 116 characters
  on that tree, which the parts above do not name; in the opening with the recall block from 32, 157,864 at 50; corrected
  2026-11-30 after an independent read, by a probe of the records step on both trees, the entry's last section: on
  `576c5d0`, the marker being `the whole` since WS-4's fix, 120,318 and 145,434; the opening's from 32 holds with
  questions waiting, each one a duty in the ledger, and its 157,864 at 50 is one character from what the path builds on
  the tree of `4730f7f`: the entry's two last sections). The stance line is in the system prompt
  (`_build_system_prompt`), which the cap does not read.
- **Tests.** By the row's account. Red first, on the tree before the spec changed (`4730f7f` on this branch):
  `tests/test_docs_gate_and_env.py -k "names_what_a_plan_row_deleted or offers_codex or in_place_of_the_legacy_cli"`
  gave `3 failed, 19 deselected`, the eight undated lines listed by the first test. On the final tree (`83ae5f1`):
  `tests/test_docs_gate_and_env.py` `22 passed in 0.25s`, black and ruff clean on the file (261 lines on the tree at
  `576c5d0`, the fix having typed one line); `tests/test_doc_mirrors.py` `19 passed`;
  `tests/test_public_docs_privacy.py` `5 passed`; `tests/test_file_sizes.py` `7 passed`; `tests/test_tests_index.py` with
  `tests/test_web_tokens.py` `3 passed`; `scripts/scan_secrets.py` clean; `git diff --check` clean; and a mutation check of
  the spec's text in memory, eight mutants each `pytest exit 1 (killed)`. The figures of F106's note were measured with
  probes in no commit; no test holds them, no test holding a design file.
- **Documents.** The spec's eight lines; `tests/test_docs_gate_and_env.py`'s three cases; `tests/README.md`'s acceptance
  row; the F106 row's dated note; design 11 lines 197 and 467; F109 and the status line of the design README, which reads
  F1 to F109.
- **What the row left, each with its row now:** the owner's call of F109 (NEW-775, I-116); the recall block, which has no
  character bound of its own, `shown()` counting a line by `len(text) + 4` and writing it with its label, title and date
(`agents_debate/service/recall.py:202` and `:206`; NEW-776, I-116); three families of the spec
(`tests/acceptance/specs/feature-plan.md`) beyond the row's, section J's JSON archive files (`:289-304`; NEW-777), the
diagram of section 4.2 and section 4.3's "Path B" (`:76-87` and
  `:100-107`; NEW-778), and F18 and S03's control API (`:268` and `:310`; NEW-779), all at I-109; and the docstring of
  `tests/test_cli_tree.py:5`, which still says the old modes run under `legacy` (NEW-780, I-113).
- **Not run by the row:** the gate, the tier-2 stack, Docker, the full suite, mypy (no file under `agents_debate/`
  changed).

### O.3 (`fc5e760`, `b420678`): the list's time, one page clock and the judge's transcript (I-111; NEW-752; NEW-757 of I-113)

- **The Debates list's time cell is a time element:** `web/src/pages/Debates.vue:248` (`:datetime` is the time the cell
  prints, `dated()` at `:86`, and its tooltip the formatted absolute time). Proven by `web/src/reviewPages.test.ts:99`
  (the home's created time and the archive's ended time), red first with `Error: Unable to get tbody time`. No catalogue
  string changed.
- **One page clock.** `web/src/useSteadyNow.ts` (new, 24 lines; `useSteadyNow()` at `:19`): a ref of `steadyNow()` read
  again each second, its interval cleared when the caller's scope ends; called by the six pages, `Room.vue:68`,
  `Settings.vue:94`, `Keys.vue:67`, `integrations/Bindings.vue:37`, `agents/Agents.vue:47` and `agents/Agent.vue:69`.
  Proven by `web/src/useSteadyNow.test.ts` (new) and by the unchanged tests of Settings, Keys and the room staying green.
  The room's own clock is unchanged, held through the same call; `web/src/pages/room/Room.vue` stands at 468 lines.
- **The bindings, Agents and Agent pages draw their relative times again as the clock turns**, on the server's clock:
  `Bindings.vue:106`, `Agents.vue:153` and `:215`, `Agent.vue:253`, `:278`, `:293` and `:295`. Proven by
  `web/src/j9Feishu.test.ts:70-71` (the bound time, a server 90 seconds ahead, 2 then 3 then 4 minutes, the timer gone on
  unmount; `:49` on the row's tree, before the reviews' fix added a case above it) and `web/src/agents.test.ts:77` (the
  Agents page's two Seen lines and the Agent page's four times), red first: the lines stayed at their first age.
- **The judge's transcript in one call:** `agents_debate/engine/judge.py:267`, `history_entries(state["messages"])`, the
  cast and the import of `get_debate_history` gone. Proven by `tests/protocol/test_judge.py:109`,
  `test_the_judges_transcript_is_built_in_one_call` (one call for three messages, one for none, the empty record's line
  kept), red first (`assert [1, 1, 1] == [3]`, with the judge module of the tree before the row put back for one run and
  restored); by `tests/protocol` 131 passed; and by the prompt byte for byte, by the row's account: the builder of the tree
  before the row and the one of the row run side by side on 3,012 states, each fence's id made a counter, the same byte for
  byte in all (a scratch script outside both repositories, not a test of the tree). The comparison is not vacuous: a
  careless one-call builder differs on an empty record over the cap. `agents_debate/agents/provider_agent.py` is not
  touched and stays at 500 lines (NEW-754).
- **Tests.** By the row's account. Red first, on the tree before the row (`83ae5f1` on this branch), four vitest files:
  `Test Files 4 failed (4)`, `Tests 4 failed | 24 passed (28)`. Green on the committed tree (`b420678`): `pnpm -C web test`
  `Tests 405 passed (405)` in 56 files (400 before the row); `typecheck` exit 0; `lint` `2 problems (0 errors, 2
  warnings)`, the same two on the tree before the row; `tests/protocol` `131 passed`; in tier 2 through the coordinator's
  driver `tests/test_cli_golden.py` with `tests/test_face_parity.py` `6 passed, 7 deselected`; the other tests that import
  the judge module `93 passed, 15 skipped`; the house rules' five files `34 passed`; the lane's whole tier 1
  (`pytest -q -p no:cacheprovider tests -m "not tier2"`) `1501 passed, 2 skipped, 201 deselected, 2 warnings`; ruff,
  black and mypy clean on the two files; `scripts/scan_secrets.py` clean. The web suite in a loop on that tree: 1 failure
  in 148 runs, its log not kept, then 147 green; the tree before the row 48 of 48 green. Not reproduced, no cause claimed:
  NEW-781, open at I-114.
- **Documents and dated notes.** `docs/plans/2026-11-21-three-layer-rescue/design/34-frontend-components-live-parity.md`,
  section 9.3 step 4 (line 88): a dated note, because it lists the pages that tick; corrected by the lane's review's fix
  (WO-1) and dated twice more by the whole-system review's fix (WS-2, WS-5). `tests/README.md`, the protocol row (`:23`):
  the judge seat's tests name the transcript built in one call. Design 31 section 4.14 rule 14 names no page, so it has no
  note.
- **What the row left, with their rows now:** one failure in 148 runs of the web suite, the test unknown (NEW-781,
  I-114); two test files near the house limit of 500 lines, `web/src/j7AgentsReport.test.ts` at 469 and
  `tests/protocol/test_judge_prompt.py` at 462, which is why the row's tests sit where they do (NEW-782, I-113).
- **Not run by the row:** the gate; the tier-2 tests other than the golden two; `pnpm -C web build`; any browser screen.

## Review and fixes: the lane's review

- **The review of the lane's whole diff: two findings, both Low.** WO-1: the dated note of design 34 line 88 said the
  bindings page drew its bound line again "at no event" and that a line kept its first age "for as long as the page was
  open", but before the row the Feishu page re-read the bindings on every window focus and the line was drawn again with
  them, so the note told a reader less than the tree did and contradicted the comment the same commit wrote
  (NEW-759). WO-2: the scrubber's name rule let the last part of a dotted catalogue key stand for a credential's name, so
  `cli.auth.password` and `cli.group.token`, four labels of the two CLI catalogues, would have printed as the placeholder
  on both sides of a differing item (NEW-760). No Medium, no High, no Critical.
- **The skeptics' verdicts.** None stands for either. The review's list of verdicts came back empty: no skeptic read a
  finding, as none reads a Low. Each carries the reviewer's severity alone, and neither was refuted.
- **The recheck.** The review's recheck list is empty: no independent reader looked at the fixes after they were made.
- **The fixes,** the fixer's account, read in the tree by the records step:
  - WO-1, fixed in `46f98fb` (the note) and `576c5d0` (the records): design 34 line 88's O.3 note says all three lines drew
    again when their page read again (`Agents.vue:115` and `Agent.vue:174` on their own focus listener; the bindings when
    the Feishu page read its list again on focus, `Feishu.vue:107` on the tree before the wave), so a line kept its first
    age between two such reads; "at no event" and "for as long as the page was open" are gone from the note, and I-111 and
    NEW-752 carry a dated correction of the same phrase. The body of row O.3's first commit repeats the sentence and cannot
    be changed, no commit being amended.
  - WO-2, fixed in `46f98fb`: the lookbehind of `_ASSIGNED` is `(?<![\w.])` (`tests/report_redaction.py:128`). Test first
    in `tests/test_report_redaction_reach.py`, `test_a_dotted_catalogue_key_that_ends_in_a_credentials_name_keeps_its_label`
    (`:268`), reading every key of the two CLI catalogues that ends in a listed name in the three shapes a report writes,
    and two catalogue lines among those that keep their text: 4 failed before the fix, 27 passed in the two files after.
    The cost is named in the module's "Left alone" and in F104: an attribute's form (`settings.password = '...'`) is left
    alone too.

## The whole-system review of the delta

One review of everything since the last whole-system review, which stopped at `e3c4b3d`, the last commit of wave N that
changed anything but records: wave N's records, their two corrections and the record of their push (four commits, records
alone); the plan's wave O section (`db953cb`); and this wave's seven commits of rows. That is 12 commits on the review
branch since `e3c4b3d` when the review ran (`git rev-list --count e3c4b3d..b420678`); the two fix commits came after it, and
`e3c4b3d..576c5d0`, which counts them too, prints 14. The review's own list holds five names, each a commit the review
branch carries: `c1873e2`, `4730f7f`, `0e79345`, `fc5e760` and `b420678`. Row O.2's other two commits, `b35aca9` and
`83ae5f1`, are not in that list, and the review read them: its WS-4 names them both as its subject.

- **Its findings: eight, one Medium and seven Low, and no Critical or High.**
  - **WS-1, Low (NEW-761):** since row O.3's second commit no code in `agents_debate/` calls `get_debate_history`, yet
    `docs/architecture.md:86` and the docstring of `human_interrupt_message` named it as the function that builds an agent's
    prompt, so a developer who followed them would have changed no prompt.
  - **WS-2, Low (NEW-762):** the Feishu page's own "Checked" line was `when(at, Date.now())` with no clock, so it kept its
    first age under a bindings list that ticked each second: the defect of I-111's second note on a page outside the row's
    three, which the row's report had named first.
  - **WS-3, Low (NEW-763):** the "Left alone" list row O.1 wrote did not name an internal error's traceback under
    `--full-trace`, where every frame's arguments print and no report reaches the scrubber's hooks.
  - **WS-4, Low (NEW-764):** where the cap leaves no room for any history, `history_under_cap` returned the marker alone
    and it still said "the oldest part of the discussion history" was cut, whether the whole history went or none existed,
    so the seat was told a part was cut and found an empty fence (F109's corner).
  - **WS-5, Medium (NEW-765):** the bound the records accept for a system that suspends its monotonic clock had no end short
    of a reload or an answer more than a second slow: after such a sleep `noteServerDate` kept the old anchor and the
    carried moment stayed behind by the time slept through every later answer, with every timer and every relative line of
    the pages that read that clock, six since row O.3.
  - **WS-6, Low (NEW-766):** three open board rows and their register entries (I-094 and NEW-712, I-081 and NEW-622, I-102
    and NEW-729) cited what the delta had moved: three tickers where six pages tick, and line numbers that had moved.
  - **WS-7, Low (NEW-767):** the scrubber's by-name list held the Feishu settings' environment names but not the names the
    package's own code gives the same values, so a frame holding the bridge's built settings printed its app secret and its
    encrypt key whole while it replaced the verification token beside them.
  - **WS-8, Low (NEW-768):** row O.2's new case read a subparser through argparse's private attributes, adding two mypy
    errors to a file that had none, under `tests/` where nothing on the gate holds them.
- **The skeptics' verdicts.** None. The review's list of verdicts came back empty: a skeptic was to read every High or
  Critical, and there was none to read; none reads a Medium or a Low. Each finding carries its reviewer's severity alone,
  and none was refuted.
- **What the completeness critic named: four gaps.** GAP-1: of the gate's web step only `typecheck` and `lint` had run on
  the head by the round, so `pnpm -C web test` (and `test:locales`, `build`, `check:api`) had no run there under what the
  delta did to every web unit file. GAP-2: three of the four Python test files the delta added or changed were not run by
  the round, which ran `tests/test_report_redaction_reach.py` alone. GAP-3: whether the by-name list reaches the package's
  own credential-carrying names was not looked at. GAP-4: the records' citations that the delta moved were not re-read,
  nor the bound they accept.
- **What the second pass found.** GAP-1 no fault: it ran `pnpm -C web typecheck` (exit 0), `lint` (0 errors, 2 warnings in
  `MemoryTab.vue:29-30`, which the delta does not touch), `pnpm -C web test` (56 files, 405 tests passed, exit 0), and
  `test:locales` (11 passed), a build written outside the lane (626 ms) and `check:api` (both generated files match);
  `pnpm -C web install --frozen-lockfile` it did not run, for it writes `node_modules`. `pnpm -C web test` ran twelve more
  times idle, all green, and twelve times under 24 busy loops of its own making, six red for vitest's fixed timeout in
  starting a worker, every file that started passing: a load of its making, not the gate's condition and not attributable
  to the delta. GAP-2: the named cases pass (`tests/protocol/test_judge.py` 23 passed; the three docs-gate cases called
  directly outside pytest, a narrower stand-in; `tests/test_report_redaction.py` not run by it), and one fault, WS-8, the
  two mypy errors at what was then line 216. GAP-3: a fault, WS-7. GAP-4: two faults, WS-5 and WS-6. Its list of findings
  is those four alone: four of the eight, so no finding was added.
- **So, the goal's condition 6, plainly.** The round found no Critical and no High, and it left none open: **the round ended
  with no Critical or High, found or left open.** Its one Medium, WS-5, is fixed in `46f98fb`, and the seven Lows with it
  or in `576c5d0`: none of the eight findings is left open.
- **The two rechecks.** Both recheck lists are empty, the lane review's and the whole-system review's: after the fixes no
  independent reader read them. What holds the two fix commits is that the gate ran on the tree that carries both (below),
  and that each fix names its test, red first.
- **The fixes.** WO-1, WO-2 and WS-1 to WS-5, WS-7 and WS-8 in `46f98fb`; WS-6 in `576c5d0` (the fixer's account, read in
  the tree by the records step):
  - WS-1, fixed: `docs/architecture.md:86`, the docstring of `human_interrupt_message`
    (`agents_debate/engine/accept.py:102-103`) and that of `get_debate_history` (`agents_debate/core/state.py:292-294`)
    name `history_entries`, say the judge and a debater's `stage_view` join the entries into their prompts, and that
    `get_debate_history` builds none. The function is kept, not deleted, the smaller change, so its two direct tests
    (`tests/test_room_queue.py:122`, `tests/test_interrupt_delimiters.py:132`) are untouched; `git grep -n
    "get_debate_history(" -- agents_debate examples` still prints the definition alone (`agents_debate/core/state.py:291`).
  - WS-2, fixed: `web/src/pages/integrations/Feishu.vue:57-58` hold `const now = useSteadyNow()` and
    `checkedAgo = (at: Date) => when(at, now.value)`, still the browser's clock. Test first in `web/src/j9Feishu.test.ts`:
    a new case (`:55`) turns the clock by a minute with no click and no focus, red first ("Checked now"), and the I-095
    case turns both clocks, since a step of the browser's clock alone now moves the line nothing until the page's next
    answer: red first too, 2 failed, then 13 passed with `web/src/useSteadyNow.test.ts`. `web/src/useSteadyNow.ts`'s head
    and design 34 line 88 name the seventh page.
  - WS-3, fixed: one clause in the module's "Left alone" list (`tests/report_redaction.py:46-49`) and one in F104's "Not
    reached": an internal error's traceback under `--full-trace`, where every frame's arguments print and no report is made
    for the hooks to see. Reproduced before it was written, with a conftest outside the lane and a made-up session:
    `bearer = '...'` whole under `--full-trace`, no argument under `-q` or `--showlocals`. A document fix: no test holds it.
  - WS-4, fixed: `HISTORY_CUT`'s `{what}` names the whole history too, where no character of the newest entry stays
    (`agents_debate/agents/provider_agent.py:55-58` and `:91-92`), and `history_under_cap` (`:78-92`) is rewritten with the
    file still at 500 lines. Test first in `tests/protocol/test_stages.py` (`:341` through `generate_response` and the
    function, `:370` an opener with no entry): 2 failed on the old module for the exact defect, and the final tests were
    run again on the old module (2 failed) before the fixed one (18 passed); the old and the new function agree on 20,000
    random histories wherever both keep something. Design 11 lines 197 and 467 and F106's and F109's notes are dated. One
    departure from the fix as written: an opener whose view holds no entry now cuts nothing (the caller's guard,
    `agents_debate/agents/provider_agent.py:273`,
    the fence keeping `(No discussion record yet)`) instead of reading "the whole", there being no history to name; if the
    owner wants the marker there, it is that one condition.
  - WS-5, fixed: `noteServerDate` sets `anchoredAt` and `monotonicAt` at every measured answer and moves the offset only
    when it stood more than a second from the kept one (`web/src/serverClock.ts:53-60`). Test first in
    `web/src/serverClock.test.ts` (`:101`, an hour's sleep then an answer of the same offset): 1 failed before, 3,600,000 ms
    behind, then 8 passed. The real module was read under held clocks before and after: before, an hour behind after the
    next answer and after twelve more, until an answer 1.5 s slow; after, right at the first answer after the sleep and not
    moved while awake. The module's head, design 34 step 4, I-094 and NEW-712 say the bound now ends at the next answer,
    whatever its offset; what remains is the time between a sleep and the page's next answer. One new bound, said in the
    module's head: a correction of the browser's clock under a second moves the carried moment by as much, at the answer.
    Not run: a real browser across a real sleep. The bound reaches no further than the page's next answer: a running room
    whose seats are all connected still gets no answer while its stream is healthy, which is what I-094 keeps open.
  - WS-6, fixed in `576c5d0`, records only: I-094 and NEW-712 say six pages tick by the carried clock and the bound's end;
    I-081 and NEW-622 say `Room.vue` has 468 lines, its tick at `:68` and the notice at `:323-324`; I-102 and NEW-729 date
    the Keys lines to `:99` and `:107`. Each note is dated 2026-11-29 and says which tree it read; the figures each row
    had stay, marked with theirs. The fixer's notes named two commits of the lane's branch, which resolve only there; these
    records and the register's data name the commits the review branch carries (`fc5e760` and `46f98fb`).
  - WS-7, fixed: `NAMES` holds `app_secret`, `encrypt_key` and `tenant_access_token` (`tests/report_redaction.py:98-100`).
    The pin, `test_the_names_are_pinned_to_the_code` (`tests/test_report_redaction_reach.py:322`), reads them from the
    fields of `Settings` and from the keys the bridge gives its body and Feishu's answer, two-way as before, and a new case
    (`:295`) holds the Settings line and the body: 4 failed before the fix. Not added, and named in the module's "Left
    alone" and in F104: `settings_from`'s locals `secret` and `key`, too common a word to list, and `access_token`, a
    session under it being caught by its shape.
  - WS-8, fixed: `tests/test_docs_gate_and_env.py:217` carries `# type: ignore[union-attr, index]`, with a comment saying
    argparse has no public reader of its subparsers. By the fixer's account `mypy tests/test_docs_gate_and_env.py` answered
    "Success: no issues found in 1 source file" and `mypy tests/` "Found 186 errors in 70 files", none in this file, 186
    being the figure of NEW-755 before row O.2 added its two.
- **What the fixer said to know, in its own words' substance:** (1) WS-4 departs from the fix as written on an empty view,
  which now cuts nothing instead of reading "the whole", the reason being above; (2) WS-5 shortens the bound to the page's
  next answer and no further, a running room whose seats are all connected still getting no answer while its stream is
  healthy, which is what I-094 keeps open; (3) two slips against the letter of the rules, neither with an effect on any
  tree: one `git stash` and `git stash pop` in the lane, to read black's verdict on an untouched file (the working tree came
  back byte for byte), and one read-only `git status --short | wc -l` in the main checkout at the end, to confirm it was
  untouched (it printed 0). The probe files under the temporary folder, made-up values only, are removed.

## The Check

The gate ran on the wave's tree on 2026-11-29, in the lane, by the coordinator's script: `bash scripts/gate_local.sh
--tier 2`, on a clean tree (`dirty=no`), its step logs written from 23:48 on 2026-11-29 to 00:13 on 2026-11-30 by the
host's clock. The tree it ran on is the review branch's tree: the head it names in the lane and `576c5d0` here have one
tree id (`git rev-parse <commit>^{tree}` gives `72906e4b4c03305c37e0a033a966c3e48115c8a7` for both, read by the records
step from this checkout's object store), so every result below holds for `576c5d0`. The summary is the gate's own summary
block as the coordinator's record holds it, with two lines changed by hand: its `logs:` line (the folder of the step logs
on the coordinator's machine) is left out, and its `commit:` line named the lane's head, a commit of the lane's branch,
which these records do not name: the line says where the tree is instead.

```
== gate_local summary ==
commit: <the lane's head of 2026-11-29; its tree is the review branch's `576c5d0`'s> dirty=no
tier: 2
tests: PASS 1505 passed, 203 skipped, 2 warnings in 261.11s (0:04:21)
ruff: PASS All checks passed!
black: PASS 331 files would be left unchanged.
mypy: PASS Success: no issues found in 99 source files
web: PASS src/api/limits.json matches /openapi.json
secrets-self-test: PASS scan_secrets.py self-test passed
secrets-tracked: PASS No credential-shaped strings in tracked files.
secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
dependency-audit: PASS agents-debate distribution marked as editable
container-audit: SKIPPED docker not running
wheel: PASS wheel imports cleanly: 0.1.0
tier2: FAIL 1 failed, 200 passed, 1507 deselected in 1400.78s (0:23:20)
result: FAIL
```

Three steps do not pass, the same three as on wave N's tree the day before (tests 1485 passed, 203 skipped; tier2 200
passed, 1 failed) and on every tree since `2f33031`, each for the owner's:

- `secrets-history` waits on the owner's rotation (I-001). Its log was counted (25 lines), not read.
- `container-audit` is SKIPPED, and `tier2` fails on one test, both for want of Docker's engine (I-089; the coordinator's
  record says the engine was not up). By the step's log the failure is
  `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py:94`, "the
  runner image test needs Docker"), and the other 200 passed.

So the Check of wave O stands as the plan's other Checks do: every step passes but the owner's two items, and the wave's
own tests are in the counts, the two fix commits' among them. `tests` is 20 more than on wave N's tree (1485) and its skips
are 203 as before; `tier2` ran 201 tests against 201 (200 passed against 200, the one failure the same); `black` 331 files
against 330, the one more `tests/test_report_redaction_reach.py`; `mypy` 99 source files as before. Of the 203 skips, the
records of wave N counted two as the recall index case's (`SKIPPED: AD_SEARCH_INDEX_LIVE`, by ruling F100), which the
tier-2 step therefore does not select; this log's dots do not name tests. Every test marked tier 2 ran: 1505 passed and 203
skipped in tier 1 make 1708 collected, of which the step deselected 1507 and ran 201; none was skipped there, since the
step fails on a skipped marked test and printed no such line.

What the records step read of the logs, on the host that ran the gate: the summary's lines in `tests.log` (which ends
`1505 passed, 203 skipped, 2 warnings in 261.11s`, its warnings summary naming
`tests/test_debate_concurrency_limit.py::test_debate_slot_limit_is_process_local_not_aggregate` twice, Python 3.14's
`fork()` in a multi-threaded process: NEW-774), `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`,
`secrets-tracked.log`, `dependency-audit.log` (which begins "No known vulnerabilities found") and `wheel.log`; `web.log`'s
own run: the web step is `typecheck` (exit 0), `lint` (`2 problems (0 errors, 2 warnings)`, on
`web/src/pages/room/MemoryTab.vue:29-30`, a file the wave does not touch), `test` (`Test Files 56 passed (56)`, `Tests
407 passed (407)`), `test:locales` (11 passed), `build` (`built in 695ms`) and `check:api`, whose last two lines say both
generated files match; `tier2.log` whole (the dots, the one failure and its last line); the three setup logs
(`tier2-pg.log`, `tier2-ad-setup.log`, which ends at `0009_claim_running_cap.sql`, and `tier2-am-setup.log`, which ends at
`0026_claim_provenance_source_label.sql`). `container-audit` left no log file, and `tier2-am-platform.log` (the platform's
own) was not read.

So the whole-system review's GAP-1, that the gate's web step had no run on the head by the round, is answered by the gate
itself: its web step ran whole on the tree of both fixes, `install` included, and its unit tests are 407 in 56 files
against 398 in 54 on wave N's tree. The tier-2 tests the rows ran themselves, through the coordinator's driver on one
stack, before the gate, by their accounts: the five CLI golden tests over `tests/golden/cli` in en and zh, and the shared
error codes against agents_memory (`tests/test_cli_golden.py` with `tests/test_face_parity.py`: 6 passed). No row of the
wave wrote a tier-2 test.

agents_memory's gate has no run on this day: nothing of agents_memory changed in the wave, and its last run is the
clean-environment one of 2026-11-28 on `4a980994`, in [the final records](2026-11-28-rescue-final-state.md).

## Rulings

Rulings F104, F106 and F109 are rows of the [design README](../plans/2026-11-21-three-layer-rescue/design/README.md)
(`design/README.md:250`, `:252` and `:255`), whose status line reads F1 to F109, dated 2026-11-29. **The owner may overturn each on the pull
request.** The option not taken is named in each row.

- **F104**, dated by row O.1 (I-108; NEW-749) and by the reviews' fix (WO-2, WS-3, WS-7): the collection error's report is
  scrubbed as a failing test's is, by a fourth hook; a value under a credential's name is replaced whatever its shape,
  where the name is one the code reads; the limit is dated (a bare token with no prefix and no name, a value under a name
  nobody listed); the name rule begins where a word does, and `NAMES` holds the bridge's own names. RULING NEEDED stands,
  as wave N left it.
- **F106**, dated by row O.2 (I-113; NEW-756) and by the reviews' fix (WS-4): the figure is counted again from the code
  with the mention block, and the room is wider than the ruling's 69,900, not narrower, the corner being reached today
  from 7 waiting interventions at every other maximum; where no character of the newest entry stays the marker names the
  whole of the discussion history, and an opener with no entry cuts nothing.
- **F109**, written by row O.2 (I-113; NEW-756) and dated by the reviews' fix (WS-4): what holds a debater's instruction to
  its cap when the room has much to say. Dated, not built: design 11 lines 197 and 467 say what the tree does, and F106's
  note carries the count. No option is both stricter and smaller. **RULING NEEDED:** the owner's call between the dated
  line and a cap that reaches the mention block. Its row on the board is I-116.

## New findings

- **The lane's review's two, NEW-759 and NEW-760: Low, fixed** in `46f98fb` (and `576c5d0`, for WO-1's records). No
  verdict stands for either.
- **The whole-system review's eight, NEW-761 to NEW-768:** WS-5, Medium, fixed in `46f98fb` (NEW-765); WS-1 to WS-4, WS-7
  and WS-8, Low, fixed in `46f98fb`; WS-6, Low, fixed in `576c5d0` by records (NEW-766). None is open. The critic's four
  gaps and the second pass added no finding: each gap is one of the eight, or no fault (GAP-1). No verdict stands for any
  of them.
- **The rows' notes, NEW-769 to NEW-782: fourteen rows, all Low; one closed and thirteen open, each with its board row:**
  NEW-769 (the web unit tests could reach a real server on the development host; fixed in `4730f7f`); NEW-770 (the Settings
  page's `load()` goes on after unmount: I-115); NEW-771 (the j8Room failure the coordinator named, not reproduced: I-114);
  NEW-772 (two lint warnings in `MemoryTab.vue`, older than the wave: I-115); NEW-773 (the names `NAMES` does not hold:
  I-108); NEW-774 (two warnings of the tier-1 run: I-113); NEW-775 (ruling F109's call, the cap that holds the history
  alone: I-116); NEW-776 (the recall block has no character bound of its own: I-116); NEW-777, NEW-778 and NEW-779 (the
  spec's three families left: I-109); NEW-780 (the docstring of `tests/test_cli_tree.py:5`: I-113); NEW-781 (one failure in
  148 runs of the web suite, the test unknown: I-114); NEW-782 (two test files near the house limit: I-113). By the plan's
  rule for this wave, each note of a row that stands in the tree is a row of the register. Each was read again in the tree
  at `576c5d0` by the records step, except where its row says a count or a run is the row's account; the `SyntaxWarning`
  of NEW-774 was compiled by it, and the two lint warnings of NEW-772 and the two warnings of the tier-1 run it read in the
  gate's logs. Their severities are the records step's: none was read by a skeptic.
- **NEW-783, Low, closed by this records commit:** wave O had no records until this entry.
- **Five older rows now read fixed:** NEW-749 (`c1873e2`), NEW-750 (`0e79345`), NEW-752 (`fc5e760`), NEW-756 (`b35aca9`
  and `83ae5f1`) and NEW-757 (`b420678`), each with its tests and, for NEW-756, with the ruling it was dated under.
  **Three older rows carry the notes `576c5d0` wrote and keep their state:** NEW-622 (I-081) and NEW-729 (I-102) re-dated
  on this tree, and NEW-712 (I-094), open for the bound that remains. **Five closed rows are dated where a pointer of
  theirs moved and keep their state:** NEW-727, NEW-728, NEW-737, NEW-721 and NEW-716.
- **The register now:** 783 new findings, 749 fixed, 34 open. The open ones, each with its written reason and its open row:
  the eight that were open before wave M and are still (NEW-150 at I-060 and NEW-445 at I-065, the owner's; NEW-529 at
  I-076; NEW-534 at I-078; NEW-622 at I-081; NEW-691 at I-086; NEW-582 at I-090 and NEW-690 at I-091, with their issue
  rows in agents_memory); NEW-704 at I-082; NEW-711 to NEW-713 at I-094; NEW-729 and NEW-735 at I-102; NEW-732 at I-103;
  NEW-745 at I-106 and NEW-746 at I-107; NEW-751 at I-110; NEW-753 at I-112; NEW-773 at I-108; NEW-777 to NEW-779 at
  I-109; NEW-754, NEW-755, NEW-774, NEW-780 and NEW-782 at I-113; NEW-771 and NEW-781 at I-114; NEW-770 and NEW-772 at
  I-115; NEW-775 and NEW-776 at I-116. 47 of 48 root causes closed; wave O closes no root cause.

## The board

- **Moved to Closed, one row:** I-111 (`fc5e760`, with the Feishu page's own line in `46f98fb`).
- **Dated and kept open, three rows:** I-108 (its two limits closed by `c1873e2`; what keeps it open is the scrubber's
  named limits, NEW-773); I-109 (three families closed by `0e79345`; three are left, NEW-777 to NEW-779); I-113 (NEW-756
  and NEW-757 closed by `b35aca9` and `b420678`; NEW-754 and NEW-755 kept, and three notes of the test files joined them:
  NEW-774, NEW-780 and NEW-782). I-081, I-094 and I-102 carry the notes `576c5d0` wrote and stay open as they were, their
  two hashes of the lane's branch replaced by the commits the review branch carries.
- **Opened, three rows, for the open notes above:** I-114 (two failures of the web unit suite that nobody reproduced:
  NEW-771, NEW-781); I-115 (two small notes of the web app: the Settings page's late loads and two lint warnings,
  NEW-770, NEW-772); I-116 (ruling F109's call, a cap that holds the history alone, and the recall block's own bound,
  NEW-775, NEW-776). None blocks a release.
- **Counts:** the Open table holds 36 rows, 35 that wait and I-032 with a closed status; the Closed table holds 80.
  Before this entry: 34 (33 that wait) and 79.

## What stays open, and why

On the [board](../issues/README.md) the Open table holds 36 rows: 35 that wait, and I-032, which is listed there with a
closed status. Each that waits, with why it is open and whose it is:

- **The owner's (10):** I-001 (the rotation, until which `secrets-history` fails); I-038 (D1 to D6 and the keys); I-060
  (a second machine); I-065 (the demo videos' call); I-068 (the debater's login); I-071 (a real remote agent); I-084
  (row 6.0's agreement); I-089 (Docker's engine); I-090 (the live stack for agents_memory's browser suite); I-091 (three
  decisions on agents_memory's issues).
- **The owner's decision, then the dev worker's (2):** I-078; I-081.
- **Built in wave L, blocked on the owner's live part (2):** I-082 and I-086, each with its command on its row.
- **The owner's deployment decision (1):** I-106.
- **The owner's call under ruling F108, or a limit (3):** I-107, I-110, I-112.
- **The owner's call under ruling F109 (1):** I-116.
- **The dev worker's (6):** I-083; I-108; I-109; I-113; I-114; I-115.
- **The owner's web decision first (1):** I-103.
- **Limits accepted (2):** I-094 (three of wave L, the third dated and narrowed twice) and I-102 (two of wave M).
- **The live checks that wait on the owner (3):** I-028 (Codex: the owner's login, then the canary's verdict); I-033
  (the live Feishu group check); I-037 (row 10.2's headless run and systemd start).
- **The live proof's own (4):** I-069 and I-070 (both close with the run of I-068); I-073 (deferred); I-076 (a
  stopped-CLI failure seen once, with two roads to tell apart on a recurrence).

What the wave left, in the kinds the ask named:

1. **I-106: the owner's deployment decision.** A process that holds a DSN it must never get is not refused, and design 50
   section 3.3's check for it was never written: to refuse it changes how a process is started, since `scripts/secrets.sh`
   puts every DSN into the shell. The shape proposed on its row: one declared list of names each entry point must not see,
   a named refusal by exit 2 before any store is opened, the check `tests/test_secrets_pattern.py` was to hold, and the
   three faces' documents. Design 50 line 98 is dated; the build waits on the owner's word, under F108 (ii).
2. **I-107, I-110 and I-112: the owner's call, or a limit under ruling F108.** I-107 (NEW-746): a REFUSED verdict is kept
   for a process's life while the CLI under it can be updated; the guides say to restart after a CLI update, and the
   design's letter, a verdict per CLI version, needs `--version` on every ask and a moment in two loops to ask again: under
   F108 (iv). I-110 (NEW-751): the reason a seat sends is stored and read by no face; showing it is a change of what
   `turns.decline` stores on every face, the option F108 (iii) names and does not take. I-112 (NEW-753): the scope guard's
   switch rule reads the guides alone, and its command rule is a read of words: a limit of the guard's kind, for the owner to
   weigh.
3. **NEW-754 and NEW-755, kept at I-113.** NEW-754: `agents_debate/agents/provider_agent.py` is at 500 lines, the house
   limit, and the wave's fix kept it there line for line; the split comes when a change next adds to it. NEW-755: mypy
   over `tests/` reports 186 errors in 70 files by the fixer's account, which nothing holds, the gate reading
   `agents_debate/` alone; the tests are typed file by file, and it is a hygiene wave of its own, not a row's. With them
   three notes of the test files: NEW-774 (a `SyntaxWarning` and two `fork()` warnings of the tier-1 run), NEW-780 (the
   docstring of `tests/test_cli_tree.py:5`) and NEW-782 (two test files near the limit, 469 and 462 lines).
4. **I-102's two limits and I-094's three, none built.** I-102: NEW-729, a key's lines are stamped by agents_memory and read
   against the debate server's clock (`web/src/pages/Keys.vue:99` and `:107` on this tree); reopen when a deployment puts
   the two services on two hosts. NEW-735: the doctor reports `claude_code` as enabled on every host; reopen if a reader is
   misled by it. I-094: NEW-711, a queued debate's room learns of a place freed elsewhere only by its own read every 15
   seconds; NEW-712, a clock corrected or a system asleep while the page is open: since `8ad0cf5` a step of the browser's
   clock moves no timer, since `46f98fb` the carried moment is placed again by the next answer after a sleep, whatever its
   offset, and what remains is the time between a sleep and that answer (for a running room whose seats are all connected,
   none while its stream is healthy) and the stream watchdog, which no timer shows; six pages tick by that clock since
   `fc5e760` and seven since `46f98fb`, so the bound reaches the bindings, Agents and Agent lines too; reopen when a room's
   clock is seen wrong for minutes. NEW-713: the web names no Codex model; reopen on the owner's word, which comes first.
5. **I-103's web line.** `web/src/pages/agents/agent.ts:122` shows the command to run a connected seat with
   `--provider claude_code` fixed (NEW-732). The page's second line waits on the owner's web decision, as NEW-713 waits on
   the owner's word.
6. **NEW-704 (I-082's live part): a REFUSED host needs a Codex that cannot read outside its working root.** By the code's
   own account an ordinary logged-in host is expected to print LEAKED; since `8ad0cf5` a fumbled command prints
   INCONCLUSIVE and no longer REFUSED. It is the owner's decision and build: after `codex login` (plan row 0.4), read the
   canary's report; a REFUSED host then needs a separate OS user, a container or an outer sandbox, which nobody has built.
7. **The live verdict every Codex gate shares (I-082; plan row 0.4; ruling F35).** What is built: the canary, its script
   and every gate that reads its verdict, the runner, the in-process provider, the service and the doctor through the offer
   of a live runner, the web app through the service, and the connected seat, which asks the canary in its own process. What
   is needed: the Codex CLI logged in on the host that will run it, as the user that runs the canary (`codex login`); then
   the verdict, and a host where Codex cannot read outside its working root if the verdict is to open the kind. The one
   command, from the checkout, after the login:

   ```
   .venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live
   ```

   Exit 0 prints REFUSED: with it and `AD_ENABLE_CODEX=1` a runner offers `codex`, the doctor says so, the service and the
   web app take the seat, `agents-debate seat --agent NAME --provider codex` takes a connected turn on the real Codex
   CLI, and Wave 3's mixed-seat clause has its run. Exit 1 prints LEAKED and names what ran; exit 3 prints INCONCLUSIVE (the
   CLI not logged in, the call failed, or no failed command held a permission denial). No host has printed REFUSED. After a
   CLI update, restart the runner and every `seat` (`docs/DEPLOYMENT.md:106`), since a process keeps its verdict for its
   life.
8. **I-083: three limits accepted as rulings, none built.** NEW-182 (after a runner crash an `a2a` turn is expired
   `RUNNER_LOST` and asked again with a new message id; reopen when a remote's work for one turn becomes costly), NEW-196
   (the A2A load caps count within one runner process; reopen when a workspace runs several runners) and NEW-205 (the
   research status keeps at most 20 search-result URLs per speech; reopen when a speech's sources exceed the cap in
   practice). The row is as it was; the event that reopens each is in it.
9. **I-108: what the scrubber still leaves alone (NEW-773).** The two limits of the row are closed by `c1873e2`. What keeps
   it open is the module's "Left alone" list (`tests/report_redaction.py:39-50`): a bare token with no prefix and no name,
   and a value under a name nobody listed, as `provision`'s dict of role passwords, `bearer`, `credential`, `owner_dsn` and
   `turn_token`, the bridge's `secret` and `key`, a value with a dot before it or not in quotes, and an internal error's
   traceback under `--full-trace`. The reason is the row's own: nothing in the text says such a value is a credential, and
   the list grows only from the code that makes a value. Reopen when a credential is seen in a report under a name the code
   reads and the list does not hold.
10. **I-109: the spec's three families left (NEW-777 to NEW-779).** In `tests/acceptance/specs/feature-plan.md`, section
    J's JSON archive files (`:289-304`), the diagram of section 4.2 and section 4.3's "Path B" (`:76-87`, `:100-107`),
    and F18 and S03's control API (`:268`, `:310`) still name what the tree retired. Each is a document fix, a dated note
    as the section 9 note gives the three
    things it dates; the row's three families are closed by `0e79345`.
11. **Ruling F109's call (I-116; NEW-775, NEW-776).** Design 11 line 197 and design 10 line 333 cannot both hold at every
    maximum, and the code holds the first on the history alone. Dated, not built; the owner's call between the dated line
    and a cap that reaches the mention block. It needs 32 or more interventions of 2,000 characters queued for one turn at
    every other maximum, so it is no defect in a debate of ordinary length. With it one note of the same room: the recall
    block has no character bound of its own (`agents_debate/service/recall.py:202`).
12. **Two failures of the web unit suite that nobody reproduced (I-114; NEW-771, NEW-781).** The j8Room dismissal the
    coordinator's run met (`web/src/j8Room.test.ts:124`) and one failure in 148 runs on row O.3's tree, its log not kept.
    Kept so that a recurrence has a row; what a next row needs is the whole output of the failing run, and for the first
    the guards in `web/src/pages/room/follow.ts:63-132`.
13. **Two small notes of the web app (I-115; NEW-770, NEW-772).** `load()` on the Settings page goes on asking after the
    page is unmounted, harmless in production; and `pnpm -C web lint` prints two warnings, 0 errors, in
    `web/src/pages/room/MemoryTab.vue:29-30`.

**The findings the reviews left open:** none. Both recheck lists are empty and both lists of verdicts, so no skeptic read
any of the ten findings and no second reader read the fixes.

**The owner's to overrule rather than to give:** F104, taken by the coordinator in wave N; F108's four choices (wave N);
F109's call (wave O); and, as before, F79 to F82 and F84, F85 to F96, F97 to F103 and F105 to F107.

## What was not run

- **By the rows, by their accounts:** the gate (each row; it then ran, above); tier 2 beyond the golden two (row O.3);
  `pnpm -C web install` and `check:api` (row O.1); `pnpm -C web build` (row O.3); mypy (row O.2: no file under
  `agents_debate/` changed); Docker; any browser screen.
- **By the fixes, by the fixer's account:** the gate as a whole (it then ran on the tree that carries both); a real browser
  across a real sleep (WS-5); ruff, black and the web's checks as the fixer's own runs, which its answer does not name: the
  gate's are the ones that count, and they passed.
- **By the second pass:** `pnpm -C web install --frozen-lockfile`, for it writes `node_modules` (the gate's web step ran
  `install` whole); `tests/test_report_redaction.py`, which it did not run (the gate ran it); the three docs-gate cases
  under pytest, which it called directly.
- **By the reviews:** no skeptic's verdict on any of the ten findings (both lists of verdicts are empty); no second read of
  either fix (both recheck lists are empty).
- **By the gate:** `container-audit` (SKIPPED) and the runner image's test, for want of Docker's engine (I-089);
  `secrets-history` until the rotation (I-001). agents_memory's gate, on any tree of this day (nothing of it changed).
- **Still not run from before the wave:** the live proof on any tree after its script (`726ba45`; I-068); the live read
  canary of condition 3 (I-068); agents_memory's browser suite (I-090); the live Feishu group check (I-033); the two live
  checks of row 10.2 (I-037); a second machine (I-060); the recall index case on a platform with an index (I-086); the real
  Codex CLI as a debater (I-082); Python 3.13 and Linux.
- **By the records step:** the gate, every tier-2 test and live Check, the web unit tests and checks, the canaries, the
  recall index case, `scan_secrets.py --history`, the mutations and the random-history models the rows and the fixes
  name, and mypy over `tests/` (NEW-755's count is the fixer's on this tree and the records step's of wave N on that
  one), which rest on those accounts. It ran what "Checks run while writing these records" lists.

## The records this step wrote

- This entry; its line in [the changelogs' index](README.md).
- The plan's [Wave O section](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md): the table's three
  rows with the commits the review branch carries and what each row left; the Check in place of "to be recorded at the
  close", with what the whole-system review found and what the last wave for Low notes leaves; and a dated clause on the
  plan's status line.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): the Wave O step `done`,
  with its evidence; `main.status` (the wave closed, the review round's result, what stays open, condition 6 as it stands
  after this round), `main.next_evidence` (its closing sentences, which named I-106 to I-113 as the dev worker's eight rows)
  and `updated_at`; and one line in its history. Its other steps are as they were.
- The [board](../issues/README.md): as "The board" says, a paragraph naming where rows I-114 to I-116 come from, and the
  board's counts; and, in I-109's Issue cell, the spec is named at H13, so that the line numbers after it are read
  against the spec and not against the README named before it.
- The [handoff](../HANDOFF.md): its State block (the heading; condition 1's counts; condition 2's list of blocked Checks;
  condition 3's tree and counts; condition 6's count; condition 7's sentence; "Where the work is", with the wave's commits
  and the pushed head, which moved since wave N's records; "Done", with what the wave built; "The gate", with the new
  summary; "Blocked on the owner", with F109; "New findings while working"; and Next, with every open row, whose it is, and
  whether any waits on nobody), and one line of its Recent slices, the older rows byte for byte.
- The [plans board](../plans/README.md): the rescue plan's row (wave O, the counts, the next action).
- The register's data: twenty-five rows in the coordinator's `new_extra_wave_o.json` (NEW-759 to NEW-783) and ten statuses
  in its `status_override.json` (the five the rows closed, and dated clauses on five closed rows whose pointers moved:
  NEW-716, NEW-721, NEW-727, NEW-728 and NEW-737); `43-new-findings.md` was generated again, and only those rows and the
  count line changed, besides three lines named below.
- **The data behind three register rows, and three lines of the board, were wrong before this step, and are corrected.**
  The reviews' second fix (`576c5d0`) dated the statuses of NEW-622, NEW-712 and NEW-729 and of NEW-752 in the generated
  register file by hand, and no data file held them: a generator run on the data as it stood would have printed the four
  rows as they were before that fix. Their text is in `status_override.json` now, read from the committed file. And that
  fix, written in the lane, cited two commits of the lane's branch in the board (I-081, I-094, I-102) and in those three
  register rows, which resolve only there, as row O.2's note in F106's row cited a third (`design/README.md:252`): the six
  places now name the commits the review branch carries, `fc5e760` and `46f98fb` for the fixes, `4730f7f` for the row.
- Not changed then, but the one commit name in F106's row (above): the design files (the rows and the fixes wrote their
  rulings and dated notes there); `tests/README.md`;
  `web/README.md`; `docs/architecture.md`; the two READMEs; `docs/DEPLOYMENT.md`; the live proof's evidence folder; the
  changelogs of waves L, M and N, which speak of their time.

## The tally

- The generator prints `783 findings 34 open 26 Critical/High`, and the register's own line reads "783 new findings; 749
  fixed, 34 open". It counts every row whose status does not start with "open" as fixed.
- This step's twenty-five rows (NEW-759 to NEW-783) are twenty-four Low and one Medium (NEW-765, the whole-system review's
  WS-5): twelve are closed by a commit (NEW-759 to NEW-769 and NEW-783, the last by this records commit) and thirteen are
  open.
- Before this step: 758 rows, 26 open. Five of those twenty-six are closed now: NEW-749, NEW-750, NEW-752, NEW-756 and
  NEW-757. Thirteen more are open.
- Root causes: 47 of 48 closed; RC-01 (the credentials in git history) waits on the owner. Wave O closes none.
- Board: 36 rows in the Open table (35 that wait and I-032 with a closed status), 80 in the Closed table. Before: 34 and 79.
- Rulings: F1 to F109; F104 and F106 dated by the rows and the fixes, F109 written by row O.2 and dated by the fixes, each
  flagged RULING NEEDED by its author.
- The review round: the lane's review two Low; the whole-system review one Medium and seven Low; no Critical, no High, and
  none of the ten left open.
- The gate on the wave's tree: FAIL, for the owner's two items (I-001, I-089), as on every tree since `2f33031`; tests 1505
  passed, 203 skipped; tier2 200 passed, 1 failed; the web step's unit tests 407 passed in 56 files.

## Notes

- **The date.** These records are dated 2026-11-30 by the host's clock (CST, UTC+8), the wave's work and the gate's start
  being on 2026-11-29 by the same clock; the rows dated their notes 2026-11-29. The tracker's history line carries the UTC
  time, as its lines before it do.
- **The gate's `commit:` line.** The summary names the lane's head. A commit of the lane's branch is not written in a
  document of this repository (it resolves only on the lane's branch), so the line in "The Check" says where the tree is:
  the tree id is one for the lane's head and for `576c5d0`, and any reader can ask `git rev-parse 576c5d0^{tree}` for it.
  The full hash is in the coordinator's record.
- **Line numbers** are those of the tree at `576c5d0`, read by the records step, unless a line says the tree it names. Some
  of the rows' own numbers moved under the reviews' fixes: the Feishu page's focus listener is
  `web/src/pages/integrations/Feishu.vue:110` (107 in row O.3's account, and 107 on the tree before the row, which I-111's
  row and NEW-759 name); the bound time's case is `web/src/j9Feishu.test.ts:70-71` (49 on the row's trees, as this entry
  and NEW-752's status first said: the entry's last section); `_ASSIGNED` is
  `tests/report_redaction.py:127-131` (119 when the lane's review cited it); `help_of`'s typed line is
  `tests/test_docs_gate_and_env.py:217` (216 when the reviews cited it); `noteServerDate` is `web/src/serverClock.ts:53-60`
  (49 when the review cited it); `tests/test_docs_gate_and_env.py` is 261 lines (260 by the row's count, the fix's one line
  added).
- **A row that names no hash.** NEW-783 is closed by this records commit, which cannot hold its own hash. This entry, its
  line in the changelog index and the commit's subject are how a reader finds it.
- **The pushed head.** By the remote-tracking ref in this checkout and its reflog, the review branch was pushed twice more
  on 2026-11-29 after wave N's push at 18:09: at 18:11 by the host's clock, to `e21142b` (the record of that wave's push),
  and at 18:15, to `db953cb`, the plan's wave O section. The head on the remote is `db953cb`, so pull request #3 holds
  everything to it, and the nine commits of the wave and these records are not in it. The handoff said `82cb1e2`; it says
  `db953cb` now. This step pushed nothing, and installed no hook (`git config core.hooksPath` is unset in this checkout).
- **The push, dated 2026-11-30.** After these records and their two corrections were read, the review branch was pushed at
  02:18 by the host's clock on 2026-11-30, as a fast-forward from `db953cb` to `890c8fe`: the nine commits of the wave and
  the records with their two corrections; the remote-tracking ref and a `git ls-remote` of the branch name `890c8fe` after
  it. Before the push the coordinator read the range `db953cb..890c8fe` with the repository's scanner against the remote's
  heads: 79 blobs, all text, none skipped, no value flagged. The redaction scanner's patterns over the 2,368 added lines
  found one made-up database URL of the scrubber's own test (`tests/test_report_redaction_reach.py`).
  `scripts/scan_secrets.py` was clean on the tree. No hook is installed in the checkout (`git config core.hooksPath` is
  unset), so no gate ran at the push: the gate's result is the Check above, run on the lane's tree, which is the tree
  `576c5d0` carries; the three commits after it changed records only. Pull request #3 is open, not merged, and nobody has
  been asked to review it. It holds everything to `890c8fe`, and the commit that holds this line, which is pushed after it
  and names no hash of its own.
- **The wave's own hashes.** Each of the nine commits was cherry-picked from the lane, and a document of this repository
  names the commit the review branch carries, never the lane's. Six places where the fix's records and one row's note
  named a lane's commit are corrected here ("The records this step wrote").
- **The seven conditions** are restated in the handoff's State block as this wave leaves them. Condition 1 holds with the
  new counts; condition 2 holds but for the owner's items, which are the same as before the wave (no row of this wave adds a
  live part); condition 3 does not hold for the same three parts, on the new tree; condition 6 holds, this wave's
  whole-system review having found no Critical or High; condition 7 holds by these records, which independent readers
  have read twice since (eight errors of record, all Low, corrected in the two last sections; none moved a status, a
  count or a state).

## Checks run while writing these records

Run by the records step before this section was written, again after it was written, and once more after its timings
were put in (the tree this commit holds); the gates themselves were not run by it.

- From `<agents_debate checkout>`: `git log`, `git merge-base --is-ancestor` and `git patch-id --stable`, on `git
  diff-tree -p` of each, over the nine commits `c1873e2..576c5d0` and their nine sources in the lane, the latter read
  from this checkout's object store (no command was run in the lane)
  - each exists on the review branch, in the order of the table under "The commits", and each carries the same patch as
    its source: the same patch id, nine times; `git rev-parse <commit>^{tree}` gives
    `72906e4b4c03305c37e0a033a966c3e48115c8a7` for the lane's head the gate names and for `576c5d0`; `git log --oneline
    e3c4b3d..576c5d0` prints 14 commits and `e3c4b3d..b420678`, the range the review read, 12; `db953cb..576c5d0` is the
    wave's nine (38 files).
- The gate's step logs of the run on the wave's tree, read again
  - `tests.log`, `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`,
    `dependency-audit.log` and `wheel.log` hold their lines of the summary; `web.log` holds the web step's own run, the
    unit tests' two summary lines among them (56 files, 407 tests), and ends with both generated files matching;
    `tier2.log`, read whole, holds the dots, the one failure and its last line; the three setup logs end at the migrations
    named in "The Check"; `secrets-history.log` was counted (25 lines), not read; `container-audit` left no log file.
- From `<tmp>`: `python3 gen_new_findings.py`, each time after a data file changed, the last time after the last change
  - `783 findings 34 open 26 Critical/High` (exit 0). `git diff` of the generated file against the committed one: the
    thirteen rewritten rows, the twenty-five new rows and the count line, nothing else (39 insertions, 14 deletions; 769
    lines before, 794 after). A dry copy of the generator, writing outside the repository, run by the records step on the
    data as it stands, prints the same line and reproduces the file byte for byte. The generator was not run on the old
    data by this step.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`, after
  the plan file changed
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0);
    `01-findings-register.md`, `40-remediation-plan.md` and the two fix lists came out byte for byte as committed, the
    plan's numbered rows being the generator's input and none having changed.
- From `<tmp>`: `python3 redact_scan.py`, its whole output read
  - files 65 hits 766 (exit 0): 760 uuid (759 in the eight files of the live-proof bundle and one in design 40 line 178)
    and 6 ip (sample addresses in the evidence of three findings: one in `01-findings-register.md` line 328, and five in
    `43-new-findings.md`, in the lines of NEW-025 and NEW-125; their values are not repeated here); no other pattern.
    Every line of the output was matched by a script to one of its two shapes, and the three lines that hold the six ip
    were read. The scanner's own patterns, read from its source by that script and run on its five targets as the working
    tree holds them and as HEAD holds them: 766 and 766, so nothing this step added to the files it reads is flagged and
    no hit sits on a line this step added. The count is the one wave N's entry counted, and the six ip are in the same
    three lines.
- A script of the records step with the scanner's eight patterns and its own exemption for slugs and paths, over every
  line this step added to the five targets it reads (none of their hits sits on one) and whole over the three files of
  this step it does not read: this entry, `docs/changelogs/README.md` and `docs/plans/README.md`
  - no hit in any of the three; and over the added lines of all ten files and the two data files, no worktree's name, no
    local path, no user's name, no temporary folder of the host and no name of the coordinator's folder.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.33s before this section was written and in 0.42s after it (exit 0 both), the count of the last records
    step.
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with every file of this step staged
  - No credential-shaped strings in tracked files. (exit 0) Its two other modes, as extras: `--candidate`, No
    credential-shaped strings in candidate paths. (exit 0); `--self-test`, scan_secrets.py self-test passed (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_codex_scope.py`, an extra
  check, since this step edits `docs/HANDOFF.md`, which the guard reads line by line
  - 39 passed in 0.04s, before this section was written and after it (exit 0 both): each of the handoff's three lines that
    name the command holds its verdict on that line.
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 19 steps, the Wave O step the last); the Wave O step has `status`, `evidence` and
    `owner`, and no `blocked_on`, as before this step; its other 18 steps and the file's other keys are as committed but
    `main.status`, `main.next_evidence` and `updated_at`. The history's 48th line has the keys of the line before, is
    ASCII, in order of time, and its `at` is the tracker's `updated_at`; its first 47 lines are as committed.
- The board and the register
  - 36 open rows of six cells and 80 closed rows of three, no id in both tables and none twice; of the register's 34 open
    rows, 32 name a row of the Open table in their Status (I-060, I-065, I-076, I-078, I-081, I-082, I-086, I-094, I-102,
    I-103 and I-106 to I-110, I-112 to I-116) and the other two (NEW-582 and NEW-690, whose issue rows are in
    agents_memory) are named by the Source cells of I-090 and I-091. Every `NEW` id a board row names is a row of the
    register.
- A script of the records step over the added lines: every hex token of seven to forty characters, every relative link,
  and every citation of a path and a line
  - 34 distinct tokens are hex, seven to forty characters: 31 are commits on the review branch, none a commit of a lane's
    branch alone; `4a980994` and `c11abba5` are agents_memory's, which the handoff names, and no object of this
    repository; and one is a tree id, the one the lane's head the gate names and `576c5d0` share. 52 relative links on
    the added lines, each resolving to its file.
  - Every citation of a path and a line in this entry, in the register's twenty-five new rows and thirteen rewritten
    statuses and in the other documents' added lines was resolved by a script (from the root, as the one tracked file a
    path is the end of, or as a short form read against the file named before it in the same text) and checked in bounds:
    180 distinct citations in 66 files, none ambiguous, none unresolved, none out of bounds.

## Corrected after an independent reader read these records

An independent reader read these records on 2026-11-30, after they were committed (`c3f372c`), against the tree at
`576c5d0`, and found six errors (RV-1 to RV-6); the scans found nothing. Each was read again in the tree before it was
corrected, and RV-6's figures are a probe's now, run by the records step on the code of both trees. Searching its files
for every citation that points into a file the reviews' two fixes touched (130, each read beside the lines it names on
`576c5d0` and on the row's tree before the fixes), the records step found two more of the RV-1 kind; they are corrected
here and named under RV-1. No status, count or state moved: the register's count line is as it was, and its five rows
changed in their text alone. The lines above keep their words except where this section says a line was changed in place.
The errors of a records step get no `NEW` id.

**What the reader found, and what changed.**

- **RV-1. A line number that a fix had moved.** Under row O.3 this entry cited `web/src/j9Feishu.test.ts:49` as the bound
  time's case, and NEW-752's Status said the same. On `576c5d0` line 49 is the I-095 case's assertion; the bound time's
  `describe` and `it` are lines 70 and 71, the first fix having added a case above them (on the row's trees, `fc5e760` and
  `b420678`, they are at 49 and 50). The records step had checked that every citation was in bounds, not that each named
  the line its claim described. Changed in place: this entry, and the coordinator's `status_override.json` (NEW-752), the
  register regenerated. Two more of the kind, found by the search named above: board row I-111 cited
  `web/src/pages/integrations/Feishu.vue:107` for the page's focus listener without naming its tree (it is at 107 on every
  tree through the row's, and at 110 since the first fix), and the row names the tree before the row now; and NEW-764's
  Status read its guard's line as a bare short form (":273", in its words) after it had named
  `tests/protocol/test_stages.py`, so the form read against the wrong file, and it names
  `agents_debate/agents/provider_agent.py:273` now (the data file, the register regenerated).
- **RV-2. "Not changed: the design files" was untrue of the step's own commit.** The commit changed one commit name in
  F106's row (`design/README.md:252`), as the lines above it say. Changed in place: the line says "Not changed then, but
  the one commit name in F106's row"; and this correction dates F106's and F109's rows and design 11 line 197 (RV-6).
- **RV-3. A grep that prints three lines, not one.** Under WS-1 this entry said `git grep get_debate_history --
  agents_debate examples` "still prints the definition alone". Run on `576c5d0`, it prints three lines (a docstring of
  `agents_debate/core/state.py`, the definition, and a comment of `agents_debate/engine/judge.py`); the register's form,
  `git grep -n "get_debate_history(" -- agents_debate examples`, prints the definition alone
  (`agents_debate/core/state.py:291`). Changed in place: the entry gives the register's form and its line.
- **RV-4. The plan's row O.1 named `576c5d0` among its fixes.** That commit is records only (`git show --stat 576c5d0`:
  the board and the register): WS-6's three rows (I-081, I-094, I-102; NEW-622, NEW-712, NEW-729), whose lines row O.3's
  `fc5e760` moved, and WO-1's correction of I-111's row and of NEW-752's status; it touches nothing of O.1's. Changed in
  place: the plan's three rows name the fixes that are theirs. O.1's is `46f98fb` for WO-2, WS-3 and WS-7 (the
  scrubber's); O.2's is `46f98fb` for WS-4 (the cap's marker) and WS-8 (a typed line of the docs gate's tests); O.3's are
  `46f98fb` for WS-1, WS-2, WS-5 and WO-1's note, and `576c5d0` for WS-6 and WO-1's correction of I-111's row.
- **RV-5. NEW-774's Finding named three warnings as the run's two.** The gate's `tests.log` ends `2 warnings`, its
  summary naming `tests/test_debate_concurrency_limit.py::test_debate_slot_limit_is_process_local_not_aggregate` twice,
  and prints no SyntaxWarning, as the row's Evidence said. Changed: the coordinator's `new_extra_wave_o.json`, the register
  regenerated; the Finding says what the run prints and what it does not (the SyntaxWarning, shown when the file is
  compiled with every warning shown).
- **RV-6. F106's totals were 116 over its parts; the part is named now.** F106's dated note (`design/README.md:252`)
  gives its parts (4,728 + 2,215 + 20,434 + 12,869 = 40,246; 2,521 for the first waiting intervention, 2,093 for each
  further one) and totals of 120,324 at 38 and 145,440 at 50, which the parts make 120,208 and 145,324; the same totals
  stood in F109, design 11 line 197, this entry under row O.2, board rows I-113 and I-116 and register rows NEW-764 and
  NEW-775. A probe of the records step, in no commit, built the instruction by the tree's own builder on the path
  `generate_response` takes, with the parts at the maxima the note names (the topic and the brief at their bounds, a
  ledger section of the 12,869 characters the note names, a stand-in of that length since its text moves no difference,
  closing, round 20, the research guidance on, a footer reminder, notes of 2,000 characters by a sender of 80):
  - the parts reproduce to the character on both trees: 40,246 of fixed text, 2,521 and 2,093, and the room 79,754,
    77,233 with one note and 64,675 from the seventh;
  - on the tree of `4730f7f`, where the row measured, the instruction is 120,324 at 38 and 145,440 at 50: the note's
    totals. Where nothing of the newest entry stays, the history's place is the cut's marker, `the oldest part of the
    discussion history` with its newline, 116 characters on that tree, which the note's parts do not name;
  - on `576c5d0`, where that marker is `the whole of the discussion history` since WS-4's fix (`46f98fb`), 110 characters
    with its newline, the instruction is 120,318 at 38 and 145,434 at 50: the note's totals are six over;
  - in the opening with a recall block, "from 32" holds where the waiting notes are questions (`with_room` hands them
    to the ledger, and `blind` keeps the room's), and with comments alone from 39. This opening's figures were first
    given here from a stand-in ledger and comment-kind notes, inputs the entry did not name; through
    `generate_response` itself they are 120,083 at 32 and 157,775 at 50 with questions and 145,015 at 50 with comments
    on `576c5d0`, and on the tree of `4730f7f` 157,865 at 50 with questions, one character from the note's 157,864 (the
    section after this one).

  Every conclusion the note draws stands: the cap is not held from 38 waiting interventions in a stage that shows speeches,
  from 32 in the opening with questions waiting, and the longest entry is kept in part from 7. Changed in place: this
  entry under row O.2, board rows I-113 and I-116, the register's NEW-756, NEW-764 and NEW-775 (the two data files).
  Dated, not rewritten, being the row's own notes and true of the tree they measured on: F106's and F109's rows in the
  design README, and design 11 line 197.

The handoff's condition 7, the plan's status line and the tracker's `main.status` say that these records have been read
once by an independent reader; the tracker's history has one line more, its 49th, `records-corrected`, and its 48th keeps
its text, the file being append-only.

**Checks, run on the final text of this correction** (before this block was written and again after it):

- From `<tmp>`: `python3 gen_new_findings.py`, after the two data files changed: `783 findings 34 open 26 Critical/High`
  (exit 0); five rows changed against the committed file, NEW-752, NEW-756, NEW-764, NEW-774 and NEW-775, and the count
  line as it was.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`, after the
  plan file changed: the JSON line as before (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0,
  UNVERIFIED 0; exit 0), and its four files byte for byte as committed.
- From `<tmp>`: `python3 redact_scan.py`, its whole output read: files 65 hits 766 (760 uuid, 6 ip; exit 0), byte for byte
  the output the first commit's runs read; nothing this correction added is flagged, no hit sits on a line it added, and
  the scanner's own patterns find no hit in the three files it does not read.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.35s before this block was written (exit 0), the count of the first commit's runs.
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with the nine files staged
  - No credential-shaped strings in tracked files. (exit 0) Its two other modes, as extras: `--candidate`, No
    credential-shaped strings in candidate paths. (exit 0); `--self-test`, scan_secrets.py self-test passed (exit 0).
- Two extra runs of pytest, since this correction edits `docs/HANDOFF.md`, which the scope guard reads, and design 11 and
  the design README, which the docs gate's file reads: `tests/test_codex_scope.py`, 39 passed in 0.04s (exit 0);
  `tests/test_docs_gate_and_env.py`, 22 passed in 0.36s (exit 0).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history): it parses (version 2, 19 steps, no
  step's status or evidence changed, `main.status` and `updated_at` alone of it); the history's 49th line has the keys of
  the 48th and its `blocked_owner`, `new_findings` and `root_causes_closed`, is ASCII, in order of time, and its `at` is
  the tracker's `updated_at`; its first 48 lines are as committed.
- A script of the records step over the added lines of the nine files: 23 distinct hex tokens, each a commit on the
  review branch and none a commit of a lane's branch alone; no lane hash anywhere in the tree's tracked text; no
  worktree's name, no local path, no user's name; 7 relative links, each resolving; 155 distinct citations of a path and a
  line in 56 files, none ambiguous, none unresolved, none out of bounds.
- The probe, kept outside the repository, run with the review venv's python on each tree: the lines under RV-6 are its
  output; the tree of `4730f7f` was read from an export of the package at that commit, the checkout being untouched, and
  nothing was written in the checkout by it.

## Corrected after a second independent read

A second independent reader read these records and their first correction on 2026-11-30, after they were committed
(`95f8232`), and found two errors (RV2-1 and RV2-2), both made by the records step itself; the scans found nothing. Each
was measured or read again in the tree before it was corrected. No status, count or state moved: the register's count line
is as it was, and one row changed in its text alone. The lines above keep their words except where this section says a
line was changed in place. The errors of a records step get no `NEW` id.

**What the reader found, and what changed.**

- **RV2-1. The first correction's figures for the opening stood on inputs the entry did not name.** Under RV-6 the first
  correction said that the note's 157,864 at 50 in the opening "reproduces on neither tree", giving 157,797 on the tree
  of `4730f7f` and, on `576c5d0`, 157,707 at 50, 120,033 at 32 with questions and 144,893 with comments. Those were a
  probe's figures for an opening built from a stand-in ledger of 12,869 characters and notes of the kind `comment`, and
  the entry named neither; the same sentence stood in F106's and F109's dated notes, design 11 line 197, board row I-116
  and NEW-775's Finding. Measured again through `generate_response` itself, on the path the speaker node takes (`with_room`
  puts the room's notes into the ledger, then the call), with a blind opening and no entry, seat A, round 20, a
  `FOOTER_MISSING` reminder, the research guidance on, notes of 2,000 characters by a sender of 80, and a recall block of
  12,000 characters, a probe of the records step, in no commit, on both trees:
  - a question costs 2,094 characters in the mention block, its kind being one letter longer than `comment`, and becomes a
    duty in the ledger (`room_entries`), where its text is cut at 600 characters; the ledger section the path builds is
    12,765 characters with fifty questions and 55 with comments, which add nothing to it;
  - on `576c5d0`: with questions 117,989 at 31, 120,083 at 32 and 157,775 at 50, the cap being over from 32; with
    comments 119,899 at 38, 121,992 at 39 and 145,015 at 50, over from 39;
  - on the tree of `4730f7f`, whose caller still cut an opener with no entry (WS-4's departure, built since in
    `46f98fb`), 90 characters more at each count: 120,173 at 32 and 157,865 at 50 with questions, and 145,105 at 50
    with comments.

  So the note's figure for the opening stands within one character on the tree it measured, and the first correction's
  "on neither tree" was wrong; which input of the row's differs by that character I did not find. Changed in place: this
  entry under row O.2 and under RV-6, F106's and F109's dated notes in the design README, design 11 line 197, board row
  I-116, and the coordinator's `new_extra_wave_o.json` (NEW-775's Finding), the register regenerated. The tracker's history
  keeps its 49th line, which carries the withdrawn figures, the file being append-only; its 50th line says what is true.
- **RV2-2. The handoff dated wave O's reviews to two days.** Its condition 6 said "wave O's reviews (2026-11-29 and
  2026-11-30)". Every finding of both reviews is fixed in `46f98fb` and `576c5d0`, whose author dates are 2026-11-29
  23:35:52 and 23:36:50 by the host's clock (`git log --format='%h %ad' --date='format-local:%Y-%m-%d %H:%M:%S %z'
  c1873e2~1..576c5d0`; their dates of 2026-11-30 are the committer's, the cherry-pick), so both reviews ended on
  2026-11-29, as the board's and the design rows' notes date them. Changed in place: the handoff's condition 6 says
  2026-11-29 for both, and this entry's account of the wave says when its reviews ended.

The handoff's condition 7, the plan's status line and the tracker's `main.status` say that these records have been read
twice by independent readers; the tracker's history has one line more, its 50th, `records-corrected`.

**Checks, run on the final text of this correction** (before this block was written and again after it):

- From `<tmp>`: `python3 gen_new_findings.py`, after the data file changed: `783 findings 34 open 26 Critical/High`
  (exit 0); one row changed against the committed file, NEW-775, and the count line as it was.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`, after the
  plan file changed: the JSON line as before (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0,
  UNVERIFIED 0; exit 0), and its four files byte for byte as committed.
- From `<tmp>`: `python3 redact_scan.py`, its whole output read: files 65 hits 766 (760 uuid, 6 ip; exit 0), byte for byte
  the output the first commit's runs read; nothing this correction added is flagged, no hit sits on a line it added, and
  the scanner's own patterns find no hit in the three files it does not read.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.32s before this block was written (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with the nine files staged
  - No credential-shaped strings in tracked files. (exit 0) Its two other modes, as extras: `--candidate`, No
    credential-shaped strings in candidate paths. (exit 0); `--self-test`, scan_secrets.py self-test passed (exit 0).
- Two extra runs of pytest, since this correction edits the handoff, which the scope guard reads, and design 11 and the
  design README, which the docs gate's file reads: `tests/test_codex_scope.py`, 39 passed in 0.04s (exit 0);
  `tests/test_docs_gate_and_env.py`, 22 passed in 0.28s (exit 0).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history): it parses (version 2, 19 steps, no
  step's status or evidence changed, `main.status` and `updated_at` alone of it); the history's 50th line has the keys of
  the 49th and its `blocked_owner`, `new_findings` and `root_causes_closed`, is ASCII, in order of time, and its `at` is
  the tracker's `updated_at`; its first 49 lines are as committed.
- A script of the records step over the added lines of the nine files: 20 distinct hex tokens, each a commit on the review
  branch and none a commit of a lane's branch alone; no lane hash anywhere in the tree's tracked text; no worktree's name,
  no local path, no user's name; 7 relative links, each resolving; 147 distinct citations of a path and a line in 56
  files, none ambiguous, none unresolved, none out of bounds.
- The probe, kept outside the repository and run with the review venv's python on each tree: the lines under RV2-1 are its
  output; the tree of `4730f7f` was read from an export of the package at that commit, and nothing was written in the
  checkout by it.
- The dates under RV2-2: `git log --format='%h %ad' --date='format-local:%Y-%m-%d %H:%M:%S %z' c1873e2~1..576c5d0` prints
  the author dates of the nine commits, 2026-11-29 18:50:22 to 23:36:50 by the host's clock.

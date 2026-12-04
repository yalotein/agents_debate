# 2026-11-29 · Rescue wave N: the notes of wave M closed, with the wave's review, the whole-system review of the delta and its Check

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-739 to NEW-758: twenty rows; eleven open, each with its board row).
Evidence: the tables and lists below, the [register](../review/2026-11-21-three-layer-review/01-findings-register.md), the
[tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml), the gate's summary and its
step logs, the [board](../issues/README.md), and rulings F104 and F108 in the
[design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

## What this entry is

The records of wave N, the notes wave M's builders left on the board where they are the dev worker's: I-098 (ruling F104,
taken here), I-099, I-100, I-101, the documents and the guard of I-103, I-104 and I-105. I-103 keeps its web line for the
owner's web decision; I-102's two limits and I-094's three stay accepted with their reasons, the third of I-094's narrowed by
a review's fix; NEW-704 stays the owner's decision and build; I-083 keeps its rulings. The wave was built in one lane
(branch `rescue/wave-n`) on 2026-11-29, each row one commit or two with its test, the test first (N.3 and N.4 in two); its
six commits were cherry-picked onto `review/2026-11-21-three-layer-review` as `e38992c` to `a6c567e`, each the same patch as
its source. The wave ended
with two reviews, the lane's own and a whole-system review of everything since the last one, which stopped at `2f33031`,
and with two fix commits, cherry-picked as `8ad0cf5` and `e3c4b3d`, each the same patch as its source: eight commits in
all. These records were written on 2026-11-29 by the host's clock (CST, UTC+8; in UTC the afternoon of 2026-11-29) on
`e3c4b3d`. They record five things: what each row closed, the two reviews and their fixes, the Check (the gate with tier 2
on the wave's tree) and what stays open. The records step ran no gate, no tier-2 test and no live check; what it ran itself
is in "Checks run while writing these records". Every commit named here is the one its review branch carries.

Who ran what, in this entry: the rows' test counts are the rows' own accounts, as their commit messages and their
answers to the coordinator hold them, run in the lane unless a line says otherwise; the fixes' are the fixer's; the reviews'
are the reviewers'; the gate is the coordinator's run, and its step logs were read again for this entry; what the records
step read or ran itself is marked so.

## The commits

As `git log` shows them on the review branch, from the base `a81277c` (the plan's wave N section) to `e3c4b3d`. Each
review commit was compared with its source in the lane by `git patch-id --stable`: the same patch, eight times (read by the
records step from this checkout's object store; no command was run in the lane).

| Commit | What | Files | Size |
|---|---|---|---|
| `e38992c` | Row N.1: a scrubber on every failure report, its captured sections and the collected ids (ruling F104, option (a)) | 7 | +558, −6 |
| `c3dad19` | Row N.2: the acceptance spec says what the tree has; four lines of two designs dated (ruling F108); the seat declines a turn that ran out of its time with the provider's own code | 8 | +121, −13 |
| `e157417` | Row N.3 (1 of 2): the LIVE NOW card's time is a `<time>` with the absolute time, and Settings and Keys draw a relative time again as the clock turns | 6 | +88, −10 |
| `90077f4` | Row N.3 (2 of 2): the Codex scope guard reads both languages, and the eight passages that name the askers name the seat's gate too; the handoff's three lines reworded | 10 | +134, −25 |
| `9f5ac7d` | Row N.4 (1 of 2): each seat's final position is computed once, and the debaters' history gives way by whole entries | 9 | +186, −44 |
| `a6c567e` | Row N.4 (2 of 2): the skip-links test runs the console guard's check, and the four mypy errors of three protocol test files are typed away | 4 | +19, −10 |
| `8ad0cf5` | The reviews' fix (1 of 2): WN-1, WN-2, WN-3, WS-1, WS-2 and WS-3 | 27 | +559, −101 |
| `e3c4b3d` | The reviews' fix (2 of 2): WS-4, WS-5, WS-6 and WS-7 | 9 | +86, −13 |

`e3c4b3d` is the last commit that changed anything but records. The eight commits change 56 files, +1714 and −185. No commit
of the wave touches agents_memory.

## What each row closed

### N.1 (`e38992c`): the report scrubber (I-098; NEW-721; ruling F104, option (a))

- **The ruling first.** The board's I-098 said the owner rules F104 between (a) a scrubber on every report and (b) types for
  a session and for a header that redact their own `repr`; the plan's wave N paragraph took (a) under the goal's rule for a
  design conflict (its line 26: the option stricter on security and smaller in code), and this row built it. By the
  coordinator, (a) is both: it reaches what a `repr` cannot, a credential that is itself an argument of a frame or a
  captured line, and it is one module where (b) is a type through thirty-eight test files. The choice is dated on F104's row
  in the design README (`:250`) as the coordinator's, **the owner's to overturn on the pull request**, so RULING NEEDED
  stands.
- **Built.** `tests/report_redaction.py` (131 lines in the row's commit; 152 on the tree at `e3c4b3d`, after the lane's
  review's fix): `scrub()`; `pytest_runtest_makereport`, a wrapper and `trylast`, so the innermost: it sees an xfail's
  failure before the skipping plugin marks the report skipped; and `pytest_collection_modifyitems`. `tests/conftest.py`
  imports the hooks by name (two in the row's commit, three since the fix). A failed report's `longrepr` becomes
  `str(longrepr)` scrubbed when, and only when, the text changes, so a clean report keeps pytest's own object;
  `report.sections` is scrubbed on every report, a passed teardown's too, because the terminal prints those under a failed
  test (`_pytest/terminal.py:1172-1188`, by the row's reading); an item whose name holds a credential is renamed, with its
  `_nodeid` and its `location`, before anything prints an id.
- **The shapes**, each pinned from the code that makes the value and never from a real one. The product's own log filter's
  pattern (`agents_debate/utils/diagnostics.py:30-35`; design 12 section 6) is applied as it is and held by a test to the
  same three prefixes: a session (`ams_`), a key (`sk_am_`) and a seat token (`sk_ad_seat_`), each its prefix and eight or
  more characters, named `<session>`, `<key>` and `<token>`; the eight or more characters after `Bearer` (`Bearer <session>`
  or `Bearer <key>`); and the password of a connection string (`<password>`). The tests': `throwaway-` and its 32 hexadecimal
  characters (`tests/service/support.py:27`), and nothing else that starts so. Pytest's cut of a value (`_ellipsize`,
  `_pytest/_io/saferepr.py:29-34`; 240 characters for a frame's arguments and its locals, 30 for an assertion's summary
  under `-q`): the prefix in the head names the whole (`tests/report_redaction.py:60-64` in the row's commit), and a tail
  whose prefix the cut took is eight or more characters with a digit after the ellipsis (`:67`; `<credential>`). What a
  false match costs, and why each is rare, is in the commit's body and in F104's row.
- **Tests.** By the row's account. Red before anything was built, `tests/test_report_redaction.py` as then written, run with
  the venv's pytest and `-p no:cacheprovider`: `3 failed in 2.51s`, the probe's report printing `bearer = 'ams_...'`, the
  Bearer value of a header handed on as a dict, the `throwaway-` password, a captured line, a passing teardown's section,
  the id `test_an_id[ams_...]` and the cut's tail; red again with the scrubber lacking the cut's shapes: `2 failed, 1 passed
  in 2.47s`, on the cut alone. Green on the committed tree: the file `13 passed in 3.71s`; the tier-1 tests of
  `tests/service` `114 passed, 2 skipped, 38 deselected in 3.07s`; row M.2's `tests/service/test_person_in_reports.py`
  `3 passed in 1.75s`; ruff and black clean on the five touched Python files and, as the gate runs them, on
  `agents_debate/ tests/ examples/` (black: `329 files would be left unchanged`); six document, size and secrets files
  `53 passed in 4.03s`; `scripts/scan_secrets.py` clean tracked and in its self-test, and its `--candidate` mode clean after
  two fakes were rewritten (it had flagged `tests/test_report_redaction.py:48` and `:259`: by the scanner's rule a value
  assigned to a name holding PASSWORD, TOKEN, SECRET or API_KEY is a secret unless it lacks mixed case and digits,
  `scripts/scan_secrets.py:70-73` and `:108-125`). Not a named check: fifteen mutations of the module (a clean report
  replaced too, a skipped one touched, sections on failed reports alone, an id not renamed, its node id or its location
  left, either shape of the cut, the password, a tail from four characters, a tail with no digit, a word holding the
  prefix, a bearer value not named a key or not by its kind, the wrapper not innermost), each `KILLED`, at least one of the
  13 tests failing.
- **The file's cases** (411 lines and 13 cases in the row's commit; 439 lines and 13 cases at `e3c4b3d`): the frame is named
  with its other arguments (`bearer = '<session>'`, `method = 'POST'`, `'Authorization': 'Bearer <key>'`,
  `password = '<password>'`) and no piece of eight characters of any of the four fakes is in the terminal's text, in a file
  written as `scripts/gate_tier2.sh` writes `pytest.out`, in a `--junitxml` file's texts, messages and names, in the
  collected ids (`--collect-only`) or in `--showlocals`; `test_an_id[<session>]` is the collected id; a clean failure keeps
  pytest's own `ExceptionChainRepr`; a skipped report's tuple `longrepr` is left as it is; ordinary text stays
  (`teams_2026`, `startswith("ams_")`, `throwaway-credential`, the source line `f"Bearer {who.token}"`). The probe is
  written under `tests/.report_redaction_probe/` (a dot: no collection recurses into it) and gone afterwards.
- **Documents and dated notes.** The design README's F104 row (`:250`): the dated note of the ruling, what is built and why
  the wrapper is the innermost, each shape and where it is pinned, a false match's cost and what is left alone.
  `tests/README.md`: the `conftest.py` row (`:29`), which said archive dir and now names the hooks and the fixtures as they
  are, a row for `report_redaction.py` and its test (`:30`), and the test named among secrets and privacy (`:11`).
  `tests/service/support.py:34-38` and `tests/service/test_person_in_reports.py:9-12`: the two sentences that said a plain
  string is not reached now name the scrubber; checked by the row's mutation, with the session put back into `Person`'s
  `repr`, the report shows `token='<session>'` and row M.2's three tests still fail.
- **What the row met and left, each with its row now.** The whole tier-1 folder on the row's final tree had one failure,
  `tests/test_codex_scope.py::test_no_guide_documents_a_codex_command_to_run` (`1 failed, 1441 passed, 203 skipped in
  235.53s`), which was the tree's before the row and is NEW-748, fixed by row N.3. `scripts/scan_secrets.py --history`
  exits 1 with 21 findings, all blobs of the reviewed past and none of the commit's seven: the owner's rotation (I-001). The
  scrubber's two limits, a collection error's report and a credential of an unlisted shape, are NEW-749 at I-108. One note
  is for whoever writes fakes and got no row: the scanner reads a fake of the tests' password shape in one literal as a
  secret, so the file writes it in two pieces and in lowercase.
- **Not run by the row:** the gate, the tier-2 stack and the tier-2 driver, mypy (no product file changed), the web steps.

### N.2 (`c3dad19`): the acceptance spec, four lines of two designs and the seat's decline code (I-099; I-100; NEW-723 to NEW-725, NEW-733, NEW-734; ruling F108)

- **(a) The spec.** `tests/acceptance/specs/feature-plan.md:30` names the web app (the Vue app `agents-debate serve`
  serves) and the Feishu bridge (`agents-debate bridge feishu`) for the deleted Streamlit GUI, Feishu webhook and
  long-polling; `:38` and the release criterion (`:379` in the row's commit, `:381` at `e3c4b3d`) name the local gate
  (`scripts/gate_local.sh`, run by `scripts/hooks/pre-push` when one is installed) where "CI" stood; each line is dated
  2026-11-29 with what it said and what deleted the old parts (`d06dd2d`, `2a6b2cb`). Held by
  `tests/test_docs_gate_and_env.py` (`test_the_acceptance_spec_holds_a_release_to_the_local_gate`, `:71` in the row's
  commit and `:74` at `e3c4b3d`): the spec names CI only to say there is none, exactly one checklist criterion names the
  gate's script for the target commit, and the script is in the tree. Nothing else under `tests/` holds the spec's text.
- **(b)(i) Design 50 line 84 dated.** `.env.example` stays with its one variable, `DEBATE_DEBUG`; a repository `.env` is
  loaded by the two Python examples alone (`examples/quick_start.py:49`, `examples/run_provider_debate.py:27`), and the
  service and the runner never read `.env`. `tests/test_env_example.py` is unchanged and green.
- **(b)(ii) Design 50 line 90 dated.** No pydantic settings model is built: each entry point reads the environment where it
  needs a name (30 lines in 18 files by name on the row's tree) and fails closed by name for a key it lacks; the note says
  what the model would add. No file is deleted and no code changes for it.
- **(b)(iii) Built: the seat's decline code.** `agents_debate/faces/compose.py`'s `_speak` sends the failure's code in
  `turns.decline`'s `reason`: the provider's own where the outcome catalogue names it (`speech_outcome.<CODE>`), so a call
  that ran out of its time is declined `AGENT_TIMEOUT` and any other failure `AGENT_FAILED`; the CLI's sentence, untrusted,
  never reaches the reason (`:385-389` in the row's commit; `:387-394` at `e3c4b3d`, with its docstring at `:24-29`). The
  module docstring says so. Both providers told a timeout apart before the row (`tests/test_cli_process.py` holds each). The
  hub's side is unchanged: a declined turn's code stays `AGENT_DECLINED` (`agents_debate/service/turns.py:266`), by design
  11 line 375. The reviews' second fix dated one sentence of this, under WS-4 below.
- **(b)(iv) Design 11 lines 387 and 428 dated.** One REFUSED verdict per process and CLI path, asked once before the loop by
  the runner and by the seat and at each in-process `setup()`: one note under the packaged loop
  (`design/11-discussion-protocol-and-remote-agents.md:395`) and the dated cell of line 428 (`:430` at `e3c4b3d`). No code
  changes. The note says why a CLI updated under a running process cannot be asked again for free.
- **Ruling F108** (`design/README.md:255` by the row's count, `:254` at `e3c4b3d`): the four choices with, for each, what
  is stricter, what is smaller and the options not taken; the status line (`:3`) says F1 to F108. Each choice is flagged
  RULING NEEDED by its author.
- **Tests.** By the row's account. Red first, on the tree before each change: the spec's test `1 failed, 17 deselected in
  0.05s`; the seat's `tests/test_pull_seats.py -k declines_a_failed_turn` `2 failed, 4 passed, 15 deselected in 0.48s`, the
  seat sending `AGENT_FAILED` where the provider's error was `AGENT_TIMEOUT` on both CLIs. An extra check that is not the
  row's change: the gate's tests step's command alone on the tree before the row, `1 failed, 1448 passed, 203 skipped in
  243.15s`, the failure the scope guard on `docs/HANDOFF.md` (NEW-748), the same on a pristine export of the tree before the
  row (`1 failed, 18 deselected in 0.05s`). Green on the committed tree: the two tests the row wrote `7 passed in 0.41s`;
  the four files the row names (`tests/test_seat_codex.py`, `tests/test_docs_gate_and_env.py`, `tests/test_env_example.py`,
  `tests/test_file_sizes.py`) `50 passed in 8.67s`; ruff and black clean on the three touched files and, as the gate runs
  them, on `agents_debate/ tests/ examples/` (black: `329 files`); mypy `Success: no issues found in 99 source files`;
  18 related files `262 passed, 1 skipped in 72.39s`; after the last document edit, four of them `46 passed in 5.06s`;
  `scripts/scan_secrets.py` clean.
- **Documents.** The spec's three lines; design 50 lines 84 and 90; design 11 line 395 and the cell of line 428; the design
  README's F108 row and status line; `tests/README.md`, whose `integration/` row (`:18`) says `test_pull_seats.py` holds the
  seat's decline codes and whose `acceptance/` row (`:32`) says which line of the specs is held and by which test.
- **What the row left, each with its row now.** The security reason to build the one settings model: a process that holds a
  DSN it must never get is not refused, and design 50 section 3.3's check for it was never written (NEW-745 at I-106, which
  the whole-system review's WS-5 named too). The spec's other stale lines, beyond the three the board named (NEW-750 at
  I-109). The reason a seat sends is stored and read by no face (NEW-751 at I-110). No guide said to restart the runner or
  the seat after a CLI update: the whole-system review's WS-6, its guides written in `e3c4b3d` (NEW-746, open and dated;
  a verdict asked again per CLI version is I-107). And the baseline red, NEW-748.
- **Not run by the row:** the gate; the tier-2 stack (no test file of the row needs it); the web's pnpm checks (no API model
  changed, so no `gen:api`).

### N.3 (`e157417`, `90077f4`): the relative time, the scope guard and the eight passages (I-101; NEW-727, NEW-728; NEW-730 and NEW-731 of I-103)

- **(a) The LIVE NOW card.** `web/src/pages/LiveNow.vue:45` is a `<time>` with `:datetime` and the formatted absolute time
  in its tooltip; proved by `web/src/reviewPages.test.ts`, which failed first with `Error: Unable to get article time`. No
  catalogue string changed: the tooltip is a formatted time.
- **(a) The tickers.** `web/src/pages/Settings.vue:93-95` (the clock in a ref, an interval each second, cleared on
  unmount) and `:191`; `web/src/pages/Keys.vue:66-68`, `:100` and `:108`; proved by `web/src/j7Web.test.ts:339-347` (a server
  90 s ahead: `Seen 20 seconds ago`, `1 minute ago`, `2 minutes ago`; the timer gone after unmount) and
  `web/src/j8Identity.test.ts:218-225` (the row's note gives 333 and 210; the fixes moved the first). The shape, by the row: an interval per page cleared on unmount, as `Debates.vue` does for
  its refresh, the smaller change (three lines in two files, no new module) beside a composable that would be a third file
  for three lines used twice; the room's clock stays its own. Since the reviews' fix `8ad0cf5` both pages tick by
  `steadyNow()`, the clock the room ticks by (WS-2, below).
- **(b) The guard reads both languages.** `tests/test_codex_scope.py:66-81`: a line that names `--provider codex`, as typed
  or within a few words as the Chinese guides write it (以 `codex` 作为 `--provider`, 把 `--provider` 换成 `codex`), holds
  REFUSED, refused or 拒绝 (`offered_without_the_verdict`); `:84-107`: the guard through the function, over the guides and
  the READMEs, `docs/*.md` and the acceptance guide, a line reported by path and number; `:110-154`: twelve cases.
  Following the guard's other rules, both languages' words are named in the test module itself.
- **(b) The eight passages name the seat's gate too**, each true to `agents_debate/faces/compose.py`'s `seat` command (the
  switch, the token, the canary with exit 1 while it prints other than REFUSED, then the loop whose first call asks for a
  turn; `tests/test_seat_codex.py` holds it): `AGENTS.md:41`, `CLAUDE.md:33`, `ENVIRONMENT.md:66`, `.env.example:24`
  (comment lines alone), `docs/architecture.md:95`, `docs/installation.md:10`, `docs/installation_zh.md:10` and
  `docs/learning/common_pitfalls.md:13`. Held by `tests/test_codex_scope.py`
  (`test_a_passage_that_names_the_askers_names_the_seat_s_gate_too`, eight cases; `:286` at `e3c4b3d`).
- **The twenty-three passages** that speak of the runner alone or of no process stay as they are, each true as far as it
  goes: none was edited.
- **The baseline red, fixed.** `docs/HANDOFF.md`'s three lines (147 to 149, 184 to 186 and 315 to 317 at `e3c4b3d`), three
  true sentences reworded so the line naming the command says the verdict; no claim changed (NEW-748). The line numbers are
  those of the tree at `e3c4b3d`: this entry's own commit moves them, and keeps the rule.
- **Not this row's and untouched:** `web/src/pages/agents/agent.ts:122`, the Agents page's command line (NEW-732, I-103's
  web line). No new screen, so nothing new to check in light and dark. No F ruling was written.
- **Tests.** By the row's account. Red first on the unchanged pages: three vitest files `Test Files 3 failed (3)`,
  `Tests 3 failed | 23 passed (26)`; the guard as it was `14 failed, 25 passed in 0.16s` (five line cases and the eight
  passages); the baseline of the row's named pytest set `1 failed, 50 passed in 0.33s`. Green on the second commit:
  `pnpm -C web test` `Test Files 54 passed (54)`, `Tests 397 passed (397)`; `typecheck` exit 0; `lint` `2 problems (0 errors,
  2 warnings)`, both on `web/src/pages/room/MemoryTab.vue:29-30`, a file the row does not touch; the row's named pytest set
  `71 passed in 0.32s`. Extras: ruff and black on the test file, `scripts/scan_secrets.py` clean, and the six other files
  that read the eight documents `51 passed in 0.17s`.
- **What the row left, with their rows now.** The list's own time cell and the pages that keep their age (NEW-752 at
  I-111); the switch rule's list and the guard's read of words (NEW-753 at I-112).

### N.4 (`9f5ac7d`, `a6c567e`): the protocol's two readers and two test files (I-104; I-105; NEW-726, NEW-736 to NEW-738)

- **Positions computed once** (NEW-736). `agents_debate/protocol/result.py:254` `last_footers`, the one reading of each
  seat's last parsed footer; `build` asks it at `:297` and `positions_text` at `:431`. Proven by `tests/protocol/test_result.py`
  (the count of the reading, one for the document and one more for the judge's lines, the two agreeing on one footer); the
  tests of `build` and of the judge's prompt are unchanged and green; no golden changed.
- **The history cut by whole entries** (NEW-737). `agents_debate/core/state.py:258` `history_entries`, one entry per
  message, which `get_debate_history` at `:291` joins; `agents_debate/agents/provider_agent.py:78` `history_under_cap`, the
  fewest whole entries that bring the instruction within the cap, the marker counting them, called at `:271-274`;
  `HISTORY_CUT` at `:55` a template. The cut stays by the whole instruction and the marker stays inside the fence (ruling
  F106). Proven by `tests/protocol/test_stages.py` (red first: whole entries only, the partial one gone, the marker first
  inside the fence, the cap held; then the corner) and by the existing cap test, whose marker literal now counts three. The
  row held `history_under_cap` against a brute-force model of its rule on 20,000 random histories: all agree.
- **The one case** the row built: an entry longer than the room the cap leaves is left out whole and the marker counts it;
  where no whole entry fits the room, which would leave the seat with no history at all, the newest entry's end stays, cut by
  character as before the row, under the cap, after the marker that says `part` (F106's wording). Not taken: the whole entry
  over the cap, because the CLI fails over the cap (NEW-544) and design 11 line 197 says at most 120,000 characters. By the
  row's measurement no accepted speech reaches the corner on this tree.
- **Documents made true again.** `design/11-discussion-protocol-and-remote-agents.md:467` dated again; the design README's
  F106 row (`:252`) a dated note (no new ruling: the plan's row N.4 orders the change); `agents_debate/protocol/README.md:11`
  and `tests/README.md:23`.
- **The console guard's check is run** (NEW-726). `web/src/roomSkipLinks.test.ts:26-36` binds the check `failOnVueWarn()`
  returns and runs it in `afterEach`, as `web/src/turnTimer.test.ts` does. Proven by `pnpm -C web test` and, by the row's
  account, by a throwaway file, removed again, that printed one `[Vue warn]` line under the same hooks and failed in its
  `afterEach`.
- **The four mypy errors typed** (NEW-738). `tests/protocol/test_result.py:21`, `tests/protocol/test_judge.py:44`, `:47` and
  `:63`, `tests/protocol/test_judge_prompt.py:15` and `:90`; no `type: ignore`, no `Any`; the gate's mypy scope is not
  widened. mypy on the three files: `Success: no issues found in 3 source files`.
- **Tests.** By the row's account. Red first: `tests/protocol/test_result.py -k read_by_one_function` `1 failed, 14
  deselected in 0.10s`; `tests/protocol/test_stages.py -k "whole_entries or newest_one_s_end"` `1 failed, 1 passed, 13
  deselected in 0.11s`; mypy on the three files `Found 4 errors in 3 files (checked 3 source files)`. Green on the committed
  tree: the whole `tests` folder `1472 passed, 203 skipped, 2 warnings in 233.58s` (the two warnings Python 3.14's `fork()`
  `DeprecationWarning` in `tests/test_debate_concurrency_limit.py`); the row's long list of protocol, agent, provider,
  runner and service files `416 passed, 6 skipped in 44.09s`; the protocol files with three document and size files `160
  passed in 3.03s`; `pnpm -C web test` `Tests 397 passed (397)`; `typecheck` exit 0 and eslint on the one file exit 0; mypy
  on `agents_debate/` clean on 99 source files; ruff clean and black `108 files would be left unchanged` on the two folders
  the row touched; `scripts/scan_secrets.py` clean. Run once for the board: mypy over `tests/`, `183 errors in 70 files
  (checked 228 source files)` on the row's tree, all beyond the four.
- **What the row left, with their row now:** `agents_debate/agents/provider_agent.py` at 500 lines, the house limit; mypy
  over `tests/`; the room the cap leaves, thinner than F106's figure; the judge's transcript built one message at a time
  (NEW-754 to NEW-757 at I-113).
- **Not run by the row:** the gate, the tier-2 stack and its driver (no test of the row is tier 2), Docker.

## Review and fixes: the lane's review

- **The review of the lane's whole diff: three findings, all Low.** WN-1: a seat whose view holds no message got the
  template's line, "(No previous messages yet, you are speaking first)", where the tree gave "(No discussion record yet)",
  a change in no commit body, no document and no test (NEW-739). WN-2: the acceptance spec still named the deleted Streamlit
  GUI, the deleted webhook server and the deleted long-polling client at about twenty lines, three in the release checklist
  whose gate line row N.2 had corrected, so the row's title did not hold (NEW-740). WN-3: the warnings summary was a third
  way a credential reached a gate's log, which the scrubber neither scrubbed nor listed among what it leaves alone (NEW-741).
  No Medium, no High, no Critical.
- **The skeptics' verdicts.** None stands for any of the three. The review's list of verdicts came back empty: no skeptic
  read a finding, as none reads a Low. Each carries the reviewer's severity alone, and none was refuted.
- **The recheck.** The review's recheck list is empty: no independent reader looked at the fixes after they were made.
- **The fixes, in `8ad0cf5`** (the fixer's account, read in the tree by the records step):
  - WN-1, fixed: the tree's line stays for an empty view,
    `instruction = build("\n".join(entries) or "(No discussion record yet)")` at
    `agents_debate/agents/provider_agent.py:271`, replaced in place because the file stands at the 500-line limit, the reason
    living in the test and the commit body. Test first, `tests/protocol/test_stages.py:236`, the first opener and a later
    blind opener on an opening state with no room message: red on the row's tree, then 16 passed with the file. No document
    named either line, so nothing else was made true.
  - WN-2, fixed: one dated note opens section 9 of `tests/acceptance/specs/feature-plan.md` before its first criterion
    (`:365`): the Streamlit GUI is retired by plan row 6.5 (`d06dd2d`), the Feishu webhook server with long-polling by row
    5.6 (`2a6b2cb`), which lines name them, and what stands in their place. Held beside the CI rule in
    `tests/test_docs_gate_and_env.py:97` (the note comes first; it names the three with their rows and commits; each commit is
    in the tree's history by `git cat-file`; a criterion naming one of them names one the note does): red first (the section
    opened on "The verdict may become"), then 19 passed. `tests/README.md` names the second held passage. The twenty-odd
    lines that name the three are left as the note says they are, what was retired; those the note does not reach are
    NEW-750 at I-109.
  - WN-3, fixed by the larger of the finding's two options: `pytest_warning_recorded`, `tryfirst`, is the third hook
    `tests/conftest.py` imports by name (`tests/report_redaction.py:124-139`), and it replaces the warning's one argument with
    the scrubbed text when the text changes. A wrapper was tried first and pluggy refused it at load (the hook is historic).
    The probe gains `test_a_thread_that_dies_holding_a_session` (`tests/test_report_redaction.py:129`, a thread that dies
    holding a fake session and a `warnings.warn` carrying one) and holds the terminal's own output to `RuntimeError: the
    platform refused <session>` and `UserWarning: the session is <session>`: red first on the row's tree (3 failed), then 13
    passed. The module docstring's "Left alone" (now: a warning raised before the root conftest is loaded), the F104 row
    (`design/README.md:250`, dated) and `tests/README.md` say the third hook.

## The whole-system review of the delta

One review of everything since the last whole-system review, which stopped at `2f33031`: the final records of 2026-11-28,
their three corrections and the record of their push; the plan's wave L section, the nine commits of wave L, its records,
their two corrections and the record of its push; the plan's wave M section, its six commits, its records, their correction
and the record of its push; the plan's wave N section; and this wave's six. That is 36 commits on the review branch since
`2f33031` when the review ran (counted by the records step with `git log --oneline 2f33031..a6c567e`); the two fix commits
came after it, and `git log --oneline 2f33031..e3c4b3d`, which counts them too, prints 38. The review's own list holds 22
names, each a commit the review branch carries: the final records commit `021111c` (15 files, all under `docs/` but
`tests/README.md`), and the 21 that changed anything but records and plans: wave L's `c09eb97`, `b3c99de`, `2ca817a`,
`540b7a0`, `6eb733b`, `7ddc5fd`, `204f9cf` and its review's fixes `a26c1ce`, `598f31b`; wave M's `706e993`, `d284663`,
`c819e86`, `01fe465`, `bd1a83c` and its review's fix `9936491`; and this wave's `e38992c`, `c3dad19`, `e157417`,
`90077f4`, `9f5ac7d` and `a6c567e`.

- **Its findings: seven, two Medium and five Low, and no Critical or High.**
  - **WS-1, Medium (NEW-742):** the Codex read canary printed REFUSED (exit 0) when the debater's shell commands merely
    failed, whatever made them fail, so on a host whose sandbox lets the CLI read the disk a model that fumbled made the
    verdict REFUSED, and a runner that printed it offered `codex` (`agents_debate/runner/canary.py`'s `_refused`; ruling
    F99).
  - **WS-2, Low (no id of its own; the evidence of NEW-712):** a browser clock stepped while the reader watched a running
    room with no `connected` seat moved every timer by the step until the reader posted or the stream reconnected, since no
    answer arrived to measure the offset again.
  - **WS-3, Medium (NEW-743):** the recall-index case's teardown gave up at its first refused delete, and on the owner's
    stack with a live runner the case's `claude_code` debates are claimed within a second, so the first run could fail and
    leave a team, a debate and indexed lines behind (`tests/service/test_recall_index_live.py`; ruling F100; I-086).
  - **WS-4, Low (NEW-744):** the mapping of row N.2 is right, but "declined `AGENT_TIMEOUT` on both CLIs" is not what a
    Claude Code seat does: its provider tries a timed-out call once more, and the turn's deadline passes first
    (`agents_debate/faces/compose.py`; ruling F108 (iii)).
  - **WS-5, Low (NEW-745):** design 50 section 3.3 names a check that exists nowhere, and neither the runner nor `serve`
    refuses a DSN it must never get; F108 (ii) said "for the board" and no board row held it.
  - **WS-6, Low (NEW-746):** a REFUSED verdict is kept for a process's whole life while the Codex CLI under it can be
    updated, and no guide said to restart the runner or the seat.
  - **WS-7, Low (NEW-747):** three open board rows (I-076, I-083 and I-102) cited lines the delta had moved, and I-076 did
    not name the road row L.2 added to its symptom.
- **The skeptics' verdicts.** None. The review's list of verdicts came back empty: a skeptic was to read every High or
  Critical, and there was none to read; none reads a Medium or a Low. Each finding carries its reviewer's severity alone,
  and none was refuted.
- **What the completeness critic named: four gaps.** GAP-1: the round's summary did not name wave L's recall-index case,
  the delta's only test that writes to the owner's real services, whose teardown asserts each delete before the team is
  archived (it is WS-3). GAP-2: the summary's account did not hold row N.2's built change, the seat's decline reason
  (it is WS-4's subject). GAP-3: F108 says twice that it leaves something "for the board" and neither the round nor the
  board held it: the unrefused DSN and the kept verdict (WS-5 and WS-6). GAP-4: three open board rows cite lines the delta
  moved, and I-076 lost its premise (WS-7).
- **What the second pass found.** It read the four gaps as five faults already in the list: GAP-1 a fault (WS-3, Medium),
    GAP-2 a fault in the sentence and none in the mapping (WS-4, Low), GAP-3 two faults (WS-5 and WS-6, both Low), GAP-4 a
    fault (WS-7, Low); its list of findings is those five, WS-3 to WS-7. Of WS-2 it wrote that the first round's finding
    restates a limit the board already holds as NEW-712 in row I-094, so it is read as that row's evidence and not as a new
    finding. No refutation; no finding added.
- **So, the goal's condition 6, plainly.** The round found no Critical and no High, and it left none open: **the round ended
  with no Critical or High, found or left open.** Its two Mediums are fixed in `8ad0cf5`. What it left open is Low: three
  findings, two whose build is a row's (WS-5, WS-6) and one whose subject is a limit already on the board (WS-2, narrowed by
  its fix), and the notes the rows left; each has its board row, the findings and the notes at I-106 to I-113, and WS-2 at
  I-094, where NEW-712 is.
- **The recheck.** The review's recheck list is empty: after its fixes no independent reader read them. What holds the two
  fix commits is that the gate ran on the tree that carries both (below), and that each fix names its test, red first.
- **The fixes.** WS-1, WS-2 and WS-3 in `8ad0cf5`; WS-4, WS-5, WS-6 and WS-7 in `e3c4b3d` (the fixer's account, read in the
  tree by the records step):
  - WS-1, fixed: REFUSED now needs a failed command that names the canary path and whose own `aggregated_output` holds a
    permission denial (`DENIAL_WORDS`, `_denied_read`, `agents_debate/runner/canary.py:191-199`; the branch at `:259-265`);
    a turn whose failed commands are all others prints INCONCLUSIVE, 3, with a line saying why, and the REFUSED report quotes
    the shell's answer beside the debater's words (`:270`). Tests first in `tests/test_codex_canary.py` (a wrong path, a
    declined approval, a denial about another file; the script's exit 3): red first on the tree before the change (`7 failed,
    25 passed`), then 32 passed. Reworded to what is measured: `docs/api.md:63` and `:154`, the F99 row
    (`design/README.md:245`, dated with the option and its bound; not a new ruling), the module's docstring, the acceptance
    script's docstring and the test file's. Not read live, as F99 says of its shapes: the denial's wording is the operating
    systems', and a refusal in other words prints INCONCLUSIVE.
  - WS-2, fixed by the finding's first option: `web/src/serverClock.ts` keeps, beside each taken measure, the browser's
    clock and `performance.now()` (`:50-51`), and `steadyNow()` (`:59`) carries the server's moment on the monotonic clock;
    the three tickers read it (`Room.vue:68-69`, `Keys.vue:66-67`, `Settings.vue:93-94`) and a progress frame's arrival too
    (`stores/room.ts:220`), so `serverTime(now)` keeps its contract and `Room.vue` and `stores/room.ts` stay at their
    470-line room. Test first (`web/src/serverClock.test.ts`: a step of two minutes forward and two back moves neither the
    tick nor the server's time; the next answer places the clocks together): red first (`3 failed | 4 passed`, the server's
    clock reading 175 s on where it read 90), then 7 passed and 398 for the web. Three tests that had simulated passing
    time by stepping the browser's clock alone were re-simulated with time passing on both clocks (`turnTimer.test.ts`,
    `j7Web.test.ts`, `agents.test.ts`); their expectations are kept or made stricter, and the old `turnTimer` case had
    pinned the defect itself. Design 34 step 4 is dated with the bound that remains
    (`design/34-frontend-components-live-parity.md:88`): a system that suspends its monotonic clock, and the store's stream
    watchdog (`heard`), which no timer shows.
  - WS-3, fixed in its teardown: `clean_up` (`tests/service/test_recall_index_live.py:232`) stops each debate, reads it
    until it is no longer queued, running or paused (`waited_ended`, `:218`, bounded at `END_SECONDS`, 60), deletes it, tries
    every debate and the team archive whatever one answered, and raises what was left behind once at the end. Its logic is
    proven at tier 1 on a stand-in API, `tests/test_recall_index_cleanup.py` (five cases: a claimed debate, a refused
    delete, a refused archive, a debate that never ends, a paused one; red first, `ImportError`; then 5 passed, and each of
    four mutations of `clean_up` fails a test). The case's docstring, its row in `tests/README.md` and the board's I-086 say
    to make the run with the runner stopped (a live runner offering `claude_code` claims the case's debates within a
    second) and that a killed run runs no teardown. Tier 2, through the coordinator's driver exactly as its answer gave it:
    the no-index control passed with the new teardown (`1 passed, 1 deselected in 1.59s`, exit 0). Not run: the index case,
    the owner's search stack (I-086). The control's own assertion (that the debate reads `stopped` the moment it asks) is
    left as it was: the documents now say a claimed debate fails it.
  - WS-4, made true by records, the smaller option: F108 (iii) dated (`design/README.md:254`), design 11 line 395 dated,
    `compose.py`'s docstring and comment (`:24-29`, `:387-394`) and the board's I-100: on Claude Code a call that ran out
    of its time is tried once more and the turn's deadline passes first, so the seat prints `cli.seat.late`, sends no
    decline, and the hub's own `AGENT_TIMEOUT` is what the room sees; the Codex seat is the one that declines. Pinned by two
    cases in `tests/test_pull_seats.py:301` on a clock the test turns (Claude Code: two attempts, no call to the hub; Codex:
    one, `turns.decline` with `AGENT_TIMEOUT`), 8 passed with the six, each failing where the provider's retry or the seat's
    room is removed. The option not taken: half the room per attempt for `claude_code`, which would shorten every Claude
    Code call of a seat for a reason no face reads (I-110). The owner's call stands under F108's RULING NEEDED.
  - WS-5, dated: design 50 line 98 (`design/50-keys-and-secrets.md:98`) says the check was never written (`-k process_env`
    gives `11 deselected`; eight tests in `tests/test_secrets_pattern.py`; `git log -S process_env` finds the string only
    ever in `tests/service/test_bridge_status.py`) and that neither the runner nor `serve` is refused a DSN it must never
    get (ruling F108 (ii)'s run, cited as its run: the fixer started neither). The board row is opened by these records,
    I-106.
  - WS-6, the guides say it: `docs/DEPLOYMENT.md:106` ("Stop and restart") and the README's Codex bullet in both languages
    (`README.md:86`, `README_zh.md:87`): after a Claude Code or Codex CLI update, restart the runner and every `seat`, since
    a process asks its canary once and keeps a REFUSED verdict for its life. F108 (iv) is dated (`design/README.md:254`),
    which had said no guide did. The board row, a verdict asked again per CLI version, is opened by these records, I-107.
  - WS-7, fixed: I-076, I-083 and I-102 re-dated on this tree, each old number kept beside the new and each line read on
    the tree. I-076 also names what the second road leaves unread: `except (Abandoned, LeaseLost): pass`
    (`agents_debate/runner/drive.py:213`) logs nothing of the lease, which is the row's first thing to build and was not
    built here.
- **What the fixer said it did not do,** for these records: the index case of `tests/service/test_recall_index_live.py` was
  not run (it needs the owner's search stack; I-086 is blocked on the owner), so `clean_up` has run for real behind the
  no-index control alone; no new F ruling was written (F99, F104 and F108 carry dated notes, the lane's form for a review's
  fix of a built rule); and the two board rows the notes name were left to this step, which opens them here as I-106 and
  I-107.

## The Check

The gate ran on the wave's tree on 2026-11-29, in the lane, by the coordinator's script: `bash scripts/gate_local.sh
--tier 2`, on a clean tree (`dirty=no`), its step logs written from 16:19 to 16:42 by the host's clock. The tree it ran
on is the review branch's tree: the head it names in the lane and `e3c4b3d` here have one tree id
(`git rev-parse <commit>^{tree}` gives `9be9ef606eab6ca959aa9587bfa66666cee2b70f` for both, read by the records step from
this checkout's object store), so every result below holds for `e3c4b3d`. The summary is the gate's own summary block as
the coordinator's record holds it, with two lines changed by hand: its `logs:` line (the folder of the step logs on the
coordinator's machine) is left out, and its `commit:` line named the lane's head, a commit of the lane's branch, which
these records do not name: the line says where the tree is instead.

```
== gate_local summary ==
commit: <the lane's head of 2026-11-29; its tree is the review branch's `e3c4b3d`'s> dirty=no
tier: 2
tests: PASS 1485 passed, 203 skipped, 2 warnings in 227.79s (0:03:47)
ruff: PASS All checks passed!
black: PASS 330 files would be left unchanged.
mypy: PASS Success: no issues found in 99 source files
web: PASS src/api/limits.json matches /openapi.json
secrets-self-test: PASS scan_secrets.py self-test passed
secrets-tracked: PASS No credential-shaped strings in tracked files.
secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
dependency-audit: PASS agents-debate distribution marked as editable
container-audit: SKIPPED docker not running
wheel: PASS wheel imports cleanly: 0.1.0
tier2: FAIL 1 failed, 200 passed, 1487 deselected in 1277.30s (0:21:17)
result: FAIL
```

Three steps do not pass, the same three as on wave M's tree the same day (tests 1429 passed, 203 skipped; tier2 200 passed,
1 failed) and on every tree since `2f33031`, each for the owner's:

- `secrets-history` waits on the owner's rotation (I-001). Its log was counted (25 lines), not read.
- `container-audit` is SKIPPED, and `tier2` fails on one test, both for want of Docker's engine (I-089; the coordinator's
  record says the engine was not up). By the step's log the failure is
  `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py:94`, "the
  runner image test needs Docker"), and the other 200 passed.

So the Check of wave N stands as the plan's other Checks do: every step passes but the owner's two items, and the wave's
own tests are in the counts, the two fix commits' among them. `tests` is 56 more than on wave M's tree (1429) and its skips
are 203 as before; `tier2` ran 201 tests against 201 (200 passed against 200, the one failure the same); `black` 330 files
against 327; the web step's unit tests are 398 in 54 files against 394 in 54. Of the 203 skips, two are the recall index
case's (`SKIPPED: AD_SEARCH_INDEX_LIVE`, by ruling F100), which the tier-2 step therefore does not select. Every test
marked tier 2 ran: 1485 passed and 203 skipped in tier 1 make 1688 collected, of which the step deselected 1487 and ran 201;
none was skipped there, since the step fails on a skipped marked test and printed no such line.

What the records step read of the logs: the summary's lines in `tests.log` (which ends `1485 passed, 203 skipped, 2
warnings in 227.79s`, its two warnings being `tests/test_debate_concurrency_limit.py`'s fork), `ruff.log`, `black.log`,
`mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`, `dependency-audit.log` (which begins "No known vulnerabilities
found") and `wheel.log`; `web.log`'s own run: the web step is `install`, `typecheck`, `lint` (0 errors and 2 warnings, on
`MemoryTab.vue:29-30`), `test` (`Test Files 54 passed (54)`, `Tests 398 passed (398)`), `test:locales` (11 passed),
`build` and `check:api`, whose last two lines say both generated files match; `tier2.log` whole (the dots, the one failure
and its last line); the three setup logs (`tier2-pg.log`, `tier2-ad-setup.log`, which ends at
`0009_claim_running_cap.sql`, and `tier2-am-setup.log`, which ends at `0026_claim_provenance_source_label.sql`).
`container-audit` left no log file, and `tier2-am-platform.log` (the platform's own) was not read. The dots do not name
tests: that a given tier-2 file is among the 200 is read from the counts and the step's one named failure, not from a line
that lists it.

The tier-2 test the fixes ran themselves, through the coordinator's driver on one stack, before the gate: the recall-index
case's no-index control, with the new teardown (WS-3: 1 passed). No row of the wave wrote a tier-2 test.

agents_memory's gate has no run on this day: nothing of agents_memory changed in the wave, and its last run is the
clean-environment one of 2026-11-28 on `4a980994`, in [the final records](2026-11-28-rescue-final-state.md).

## Rulings

Rulings F104 and F108 are rows of the [design README](../plans/2026-11-21-three-layer-rescue/design/README.md) (`:250` and
`:254`), whose status line reads F1 to F108, dated 2026-11-29. Each is flagged `RULING NEEDED`, and **the owner may overturn
each on the pull request**. The option not taken is named in each row. No F109 was written.

- **F104** (row N.1, I-098; NEW-721): taken by the coordinator under the goal's rule for a design conflict as option (a),
  the scrubber on every failure report, its captured sections, the collected ids and, since the lane's review's fix, the
  text of a warning. It is both the stricter (it reaches what a `repr` cannot: a credential that is itself an argument of a
  frame, a captured line or a cut's tail) and the smaller (one module against a type through thirty-eight test files). The
  board had said the owner rules first; the plan's row took the choice under the goal's rule, and the row's commit and its
  dated note record it as the coordinator's, the owner's to overturn, so RULING NEEDED stands. Not taken: option (b), types
  for a session and for a header that redact their own `repr`. What the scrubber leaves alone is in its row and at I-108.
- **F108** (row N.2, I-100; NEW-724, NEW-725, NEW-733, NEW-734): four lines of two designs that the build differs from,
  one choice per line, each the smaller where none was also stricter, and the built one where it was.
  - (i) `.env.example` stays and design 50 line 84 is dated: smaller, since nothing changes, and nothing at stake for
    security. Not taken: delete the file, the design's letter.
  - (ii) The one settings model is not built and design 50 line 90 is dated: one model through 18 files and five entry
    points is a wave, not a row, and no option is both stricter and smaller. Not taken: build it. The one security reason
    to build it is on the board as I-106 (NEW-745), with design 50 line 98 dated by the whole-system review's fix.
  - (iii) Built: the seat declines with the failure's code, the provider's own where the outcome catalogue names it and
    `AGENT_FAILED` otherwise, and the hub's `AGENT_DECLINED` is unchanged. Stricter than sending the provider's error whole
    (untrusted text in the store) and smaller (one line and one import). Not taken: to send the error whole; to make the
    hub store the reason's code as the turn's code (a change on every face, at I-110). Dated by the whole-system review's
    fix (WS-4): a Claude Code seat never reaches the decline, its provider trying the call once more; the Codex seat is the
    one that declines in time. Not taken there: half the room per attempt.
  - (iv) The canary keeps one verdict per process and CLI path, and design 11 lines 387 and 428 are dated: the design's
    letter (a verdict per CLI version) would be stricter and the tree's is smaller, so no option is both. Not taken: a
    verdict asked again per CLI version, which is on the board as I-107 (NEW-746). Since the whole-system review's fix
    (WS-6) the guides say to restart the runner and every `seat` after a CLI update.
- **Dated, not new rulings:** F99's row (`:245`) by WS-1 (REFUSED needs a permission denial; the lane's form for a review's
  fix of a built rule, each note naming its option and the one not taken), and F106's row (`:252`) by row N.4 (the history
  gives way by whole entries, which the plan's row ordered). The fixer named three choices a coordinator may want as F109
  (WS-1's denial rule, WS-2's monotonic clock, WS-4's record over code); none was written by this step, which writes records
  and not rulings.

## New findings

- **The lane's review's three, NEW-739 to NEW-741: Low, fixed** in `8ad0cf5`. No verdict stands for any of them.
- **The whole-system review's, NEW-742 to NEW-747:** WS-1 and WS-3, Medium, fixed in `8ad0cf5` (NEW-742, NEW-743); WS-4,
  Low, made true by records in `e3c4b3d` (NEW-744); WS-7, Low, fixed in `e3c4b3d` (NEW-747); WS-5 and WS-6, Low, **open with
  their board rows I-106 and I-107** (NEW-745, NEW-746: each dated by `e3c4b3d`, its build a row's). WS-2 has no id of its
  own: it is NEW-712's evidence, and NEW-712's Status is dated with the fix. The critic's four gaps and the second pass
  added no finding: each gap is one of the seven. No verdict stands for any of them.
- **The failure the rows met, NEW-748: Low, fixed** in `90077f4`: the tree before the wave failed one tier-1 test, the
  scope guard, on three lines the records of wave M wrote into the handoff. That records commit was never gated.
- **The rows' notes, NEW-749 to NEW-757: nine rows, all Low, all open, each with its board row:** NEW-749 (the scrubber's
  two limits: I-108); NEW-750 (the acceptance spec's other stale lines: I-109); NEW-751 (the reason a seat sends, stored
  and read by no face: I-110); NEW-752 (the list's time cell, and the pages that keep their age: I-111); NEW-753 (the
  switch rule's list and the guard's read of words: I-112); NEW-754 to NEW-757 (`provider_agent.py` at the house limit,
  mypy over `tests/`, the room the cap leaves, and the judge's transcript built a message at a time: I-113). By the goal's
  rule for a new gap, which gave NEW-700, NEW-704 to NEW-719 and NEW-723 to NEW-738 their ids, each note of a row that
  stands in the tree is a row of the register now. Each was read again in the tree at `e3c4b3d` by the records step, except
  where its row says a count or a run is the row's account; NEW-755's count was run by it. Their severities are the records
  step's: none was read by a skeptic.
- **A note of row N.1 that is no finding, and got no row:** the secrets scanner reads a fake of the tests' password shape
  in one literal, and a connection-string fake whose password has a digit, as secrets (`--candidate`), so the row's test
  file writes them in two pieces and in lowercase; it is the scanner working as designed, and a thing whoever writes fakes
  should know.
- **NEW-758, Low, closed by this records commit:** wave N had no records until this entry.
- **Fourteen older rows now read fixed or doc fixed:** NEW-721 (`e38992c`), NEW-723 to NEW-725 and NEW-733, NEW-734
  (`c3dad19`), NEW-727, NEW-728 (`e157417`), NEW-730, NEW-731 (`90077f4`), NEW-736, NEW-737 (`9f5ac7d`) and NEW-726, NEW-738
  (`a6c567e`), each with its tests and, for the four dated ones, with the ruling they were dated under. **Three older rows are
  dated and keep their state:** NEW-712 (built for the case it named, open for the bound that remains, on I-094), NEW-691
  (the teardown it waits behind is new, the run still the owner's) and NEW-704 (a fumbled command no longer prints REFUSED).
  NEW-157 carries the same clause.
- **The register now:** 758 new findings, 732 fixed, 26 open. The open ones, each with its written reason and its open row:
  the eight that were open before wave M and are still (NEW-150 at I-060 and NEW-445 at I-065, the owner's; NEW-529 at
  I-076; NEW-534 at I-078; NEW-622 at I-081; NEW-691 at I-086; NEW-582 at I-090 and NEW-690 at I-091, with their issue rows
  in agents_memory); NEW-704 at I-082; NEW-711 to NEW-713 at I-094; NEW-729 and NEW-735 at I-102; NEW-732 at I-103; and the
  eleven above. 47 of 48 root causes closed; wave N closes no root cause.

## The board

- **Moved to Closed, six rows, each with the commit that closed it:** I-098 (`e38992c`, under ruling F104 taken as option
  (a), which the owner may overturn); I-099 (`c3dad19`, with `8ad0cf5`); I-100 (`c3dad19`, under ruling F108, whose four
  choices the owner may overturn; `e3c4b3d` dated one sentence of the third); I-101 (`e157417`); I-104 (`9f5ac7d`, with
  `a6c567e`); I-105 (`a6c567e`).
- **Dated and kept open, four rows:** I-103 (its documents and its guard are closed by `90077f4`; its web line, NEW-732,
  waits on the owner's web decision, NEW-713's); I-094 (three limits stay accepted, the third dated by the reviews' fix);
  I-102 (two limits stay; its lines re-dated on this tree by WS-7); I-086 (the run is made with the runner stopped, and the
  teardown is new: dated by WS-3). I-076 and I-083 carry WS-7's re-dated lines and stay open as they were.
- **Opened, eight rows, for the eleven open findings above:** I-106 (a process that holds a DSN it must never get is not
  refused, and the design's check for it was never written: the dev worker's, under F108 (ii)); I-107 (a REFUSED verdict is
  kept for a process's life while the CLI under it can be updated: the dev worker's, under F108 (iv)); I-108 (the report
  scrubber's two limits: the dev worker's); I-109 (the acceptance spec's other stale lines: the dev worker's); I-110 (the
  reason a seat sends is read by no face: the dev worker's, under F108 (iii)); I-111 (the relative time outside the room,
  what is left: the dev worker's); I-112 (the scope guard's residue: the dev worker's); I-113 (four notes of the protocol
  and test files: the dev worker's). None blocks a release.
- **Counts:** the Open table holds 34 rows, 33 that wait and I-032 with a closed status; the Closed table holds 79.
  Before this entry: 32 and 73.

## What stays open, and why

On the [board](../issues/README.md) the Open table holds 34 rows: 33 that wait, and I-032, which is listed there with a
closed status. Each that waits, with why it is open and whose it is:

- **The owner's (10):** I-001 (the rotation, until which `secrets-history` fails); I-038 (D1 to D6 and the keys); I-060
  (a second machine); I-065 (the demo videos' call); I-068 (the debater's login); I-071 (a real remote agent); I-084
  (row 6.0's agreement); I-089 (Docker's engine); I-090 (the live stack for agents_memory's browser suite); I-091 (three
  decisions on agents_memory's issues).
- **The owner's decision, then the dev worker's (2):** I-078; I-081.
- **Built in wave L, blocked on the owner's live part (2):** I-082 and I-086, each with its command on its row.
- **The dev worker's (9):** I-083; I-106 to I-113.
- **The owner's web decision first (1):** I-103.
- **Limits accepted (2):** I-094 (three of wave L, the third narrowed) and I-102 (two of wave M).
- **The live checks that wait on the owner (3):** I-028 (Codex: the owner's login, then the canary's verdict); I-033
  (the live Feishu group check); I-037 (row 10.2's headless run and systemd start).
- **The live proof's own (4):** I-069 and I-070 (both close with the run of I-068); I-073 (deferred); I-076 (a
  stopped-CLI failure seen once, with two roads to tell apart on a recurrence).

What the wave left, in the kinds the ask named:

1. **I-102: two limits accepted in wave M, none built.** NEW-729: a key's "Created" and "last used" lines are stamped by
   agents_memory and read against the debate server's clock, the only one the browser measures (`web/src/pages/Keys.vue:100`
   and `:108` on this tree, by WS-7's count); on the accepted topology the two services are one host (`docs/DEPLOYMENT.md`);
   reopen when a deployment puts them on two hosts. NEW-735: the doctor reports `claude_code` as enabled on every host
   (`agents_debate/service/doctor.py`) and counts `online` from the runners that offer it, so a host can run a runner with no
   Claude Code CLI where the report says enabled with `online` 0; reopen if a reader is misled by it.
2. **I-094: three limits accepted in wave L, none built; the third narrowed.** NEW-711: a queued debate's room learns of a
   place freed or taken elsewhere only by its own read every 15 seconds; reopen when a reader is misled by the delay.
   NEW-712: a browser clock corrected while the room is open is followed at the room's next API answer; since `8ad0cf5`
   (WS-2) a step of the browser's clock moves no timer, the tick being carried on the monotonic clock, and what remains is
   the bound design 34 step 4 dates (a system that suspends that clock; the stream watchdog, which no timer shows); reopen
   when a room's clock is seen wrong for minutes. NEW-713: the web names no Codex model (`web/src/pages/setup/SeatDrawer.vue`);
   reopen on the owner's word, which comes first.
3. **I-103's web line.** `web/src/pages/agents/agent.ts:122` shows the command to run a connected seat with
   `--provider claude_code` fixed, so a holder who wants Codex edits it by hand (NEW-732). The page cannot know whether the
   holder's machine can run Codex, that verdict being the seat's own canary; the page's second line waits on the owner's
   web decision, as NEW-713 (no Codex model in the web) waits on the owner's word.
4. **NEW-704 (I-082's live part): a REFUSED host needs a Codex that cannot read outside its working root.** By the code's
   own account the read-only sandbox blocks writes, not reads or the shell, so on an ordinary logged-in host the canary is
   expected to print LEAKED and open nothing. Since `8ad0cf5` (WS-1) a fumbled command prints INCONCLUSIVE and no longer
   REFUSED. It is the owner's decision and build: after `codex login` (plan row 0.4), read the canary's report; a REFUSED
   host then needs a separate OS user, a container or an outer sandbox, which nobody has built.
5. **The live verdict every Codex gate shares (I-082; plan row 0.4; ruling F35).** What is built: the canary, its script
   and every gate that reads its verdict, the runner, the in-process provider, the service and the doctor through the offer
   of a live runner, the web app through the service, and the connected seat, which asks the canary in its own process; and
   since `8ad0cf5` a verdict of REFUSED means a permission denial was read in a failed command's own output. What is needed:
   the Codex CLI logged in on the host that will run it, as the user that runs the canary (`codex login`); then the verdict,
   and a host where Codex cannot read outside its working root if the verdict is to open the kind. The one command, from the
   checkout, after the login:

   ```
   .venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live
   ```

   Exit 0 prints REFUSED: with it and `AD_ENABLE_CODEX=1` a runner offers `codex`, the doctor says so, the service and the
   web app take the seat, `agents-debate seat --agent NAME --provider codex` takes a connected turn on the real Codex
   CLI, and Wave 3's mixed-seat clause has its run. Exit 1 prints LEAKED and names what ran; exit 3 prints INCONCLUSIVE (the
   CLI not logged in, the call failed, or no failed command held a permission denial). No host has printed REFUSED: the one
   live run of the canary (wave L) and the one of the seat (row M.4) both printed INCONCLUSIVE, the CLI answering
   `401 Unauthorized`. The first logged-in run is read for its `shell:` lines before any host is trusted. After a CLI update,
   restart the runner and every `seat` (`docs/DEPLOYMENT.md:106`), since a process keeps its verdict for its life.
6. **I-083: three limits accepted as rulings, none built.** NEW-182 (after a runner crash an `a2a` turn is expired
   `RUNNER_LOST` and asked again with a new message id, the shortcut recorded at `agents_debate/runner/store.py:158-162`
   on this tree; reopen when a remote's work for one turn becomes costly), NEW-196 (the A2A load caps count within one
   runner process; reopen when a workspace runs several runners) and NEW-205 (the research status keeps at most 20
   search-result URLs per speech; reopen when a speech's sources exceed the cap in practice). The row is as it was but for
   WS-7's re-dated line; the event that reopens each is in it.
7. **The findings the reviews left open, eleven Low, each with its board row:**
   - **I-106 (NEW-745):** a process that holds a DSN it must never get is not refused, and design 50 section 3.3's check
     was never written. `agents-debate runner` started with `AD_DSN` in its environment and `serve` with `AD_RUNNER_DSN` go
     past their checks, where the Feishu bridge refuses such an environment (`settings_from`,
     `agents_debate/bridges/__init__.py`). The work is one declared list of names each entry point must not see, a named
     refusal by exit 2 before any store is opened, the check `tests/test_secrets_pattern.py` was to hold, and the three
     faces' documents. Design 50 line 98 is dated; the build waits on a row, under F108 (ii).
   - **I-107 (NEW-746):** a REFUSED verdict is kept for a process's life while the CLI under it can be updated
     (`_asked_before`, `agents_debate/runner/canary.py:55`). The guides say to restart after a CLI update; the design's
     letter, a verdict per CLI version, needs `--version` on every ask and a moment in the runner's and the seat's loops to
     ask again, under a rule for a verdict that changes under a debate a runner holds. Under F108 (iv).
   - **I-108 (NEW-749):** the report scrubber's two limits: a collection error's report is not scrubbed
     (`pytest_make_collect_report` is not hooked; a line holding a fake session: 0 under the gate's `-q`, 1 under
     `--tb=long`, 1 under `--full-trace`, by the row's probe), and a credential of a shape nobody listed that is not a
     bearer header's value (a turn token has no prefix; a role's password outside a connection string).
   - **I-109 (NEW-750):** the acceptance spec's other stale lines: P14 says Codex "remains an explicit unsupported stub",
     which the README contradicts; H13, A01 and A03 name the legacy CLI modes plan row 5.6 deleted; A16 and one criterion of
     the checklist name the flow LLM and flow control, deleted in row 3.2.
   - **I-110 (NEW-751):** the reason a seat sends is stored in the turn's `meta.decline_reason` and read by no face, so
     the room shows a connected seat whose CLI ran out of its time as a seat that declined. Showing it is a change of what
     `turns.decline` stores on every face, the option F108 (iii) names and does not take.
   - **I-111 (NEW-752):** `web/src/pages/Debates.vue`'s own time cell has no `<time datetime>`, where design 31 section
     4.14 rule 14 asks for it; the bindings page, the Agents page and the Agent page draw a relative time with no clock and
     read again on window focus alone (the bindings page has no such listener). The same fixes as row N.3's.
   - **I-112 (NEW-753):** the scope guard's switch rule reads the thirteen guides alone, so the two user guides and the
     handoff, which name the switch, are read by none of its rules; and the command rule is a read of words, which cannot
     see a sentence that waives the verdict in other words. A limit of the guard's kind, for the board to weigh.
   - **I-113 (NEW-754 to NEW-757):** `agents_debate/agents/provider_agent.py` is at 500 lines, the house limit, so the next
     change that adds to it must split it by job first; mypy over `tests/` reports 186 errors in 70 files, which nothing
     holds, the gate reading `agents_debate/` alone; the room the cap leaves for a debater's history is about 1,000
     characters wider than the longest speech the hub accepts at every maximum at once (F106's figure did not count a
     mention block), so a growth of the fixed text or of `SPEECH_BYTES` would bring the longest speech to the corner row N.4
     built; and `agents_debate/engine/judge.py:264-267` builds the judge's transcript a message at a time where
     `history_entries` gives the list in one call.

**The owner's to overrule rather than to give:** F104, taken by the coordinator, and F108's four choices (above), each
flagged `RULING NEEDED`; and, as before, F79 to F82 and F84, F85 to F96, F97 to F103 and F105 to F107.

## What was not run

- **By the rows, by their accounts:** the gate (each row; it then ran, above); tier 2 and its driver (no row wrote a tier-2
  test); mypy (row N.1: no product file changed); the web's pnpm checks (row N.2: no API model changed); Docker.
- **By the fixes, by the fixer's account:** the gate as a whole (it then ran on the tree that carries both); the tier-2
  stack beyond the recall-index case's no-index control; the index case itself (the owner's search stack); the canaries,
  live (the host's CLIs are not logged in); ruff, black and the web's checks as the fixer's own runs, which its answer does
  not list: the gate's are the ones that count, and they passed.
- **By the reviews:** no skeptic's verdict on any of the ten findings (both lists of verdicts are empty); no second read of
  either fix (both recheck lists are empty).
- **By the gate:** `container-audit` (SKIPPED) and the runner image's test, for want of Docker's engine (I-089);
  `secrets-history` until the rotation (I-001). agents_memory's gate, on any tree of this day (nothing of it changed).
- **Still not run from before the wave:** the live proof on any tree after its script (`726ba45`; I-068); the live read
  canary of condition 3 (I-068); agents_memory's browser suite (I-090); the live Feishu group check (I-033); the two live
  checks of row 10.2 (I-037); a second machine (I-060); the recall index case on a platform with an index (I-086); the real
  Codex CLI as a debater (I-082); Python 3.13 and Linux.
- **By the records step:** the gate, every tier-2 test and live Check, the web unit tests and checks, the canaries, the
  recall index case, `scan_secrets.py --history` and `--candidate`, and the fifteen mutations and the brute-force model of
  `history_under_cap`, which rest on the rows' accounts. It ran what "Checks run while writing these records" lists.

## The records this step wrote

- This entry; its line in [the changelogs' index](README.md).
- The plan's [Wave N section](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md): the table's four
  rows with the commits the review branch carries, the reviews' two fix commits and what each row left; the Check in place
  of "to be recorded at the close", with what the whole-system review found; and a dated sentence on the plan's status line.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): the Wave N step `done`,
  with its evidence and `blocked_on`; `main.status` (the wave closed, the review round's result, what stays open, condition
  6 as it stands after this round), `main.next_evidence` (its closing sentences, which named I-098 to I-105 as work to come)
  and `updated_at`; and one line in its history. Its other steps are as they were.
- The [board](../issues/README.md): as "The board" says, and a paragraph naming where rows I-106 to I-113 come from, with
  the board's counts.
- The [handoff](../HANDOFF.md): its State block (the heading; condition 1's counts; condition 2's list of blocked Checks;
  condition 3's tree and counts; condition 6's count; condition 7's sentence; "Where the work is", with the wave's commits
  and the pushed head, which had moved since wave M's records; "Done", with what the wave built; "The gate", with the new
  summary; "Blocked on the owner", with the rulings; "New findings while working"; and Next, with every open row and whose
  it is), and one line of its Recent slices, the older rows byte for byte.
- The [plans board](../plans/README.md): the rescue plan's row (wave N, the counts, the next action).
- The register's data: twenty rows in the coordinator's `new_extra_wave_n.json` (NEW-739 to NEW-758) and sixteen statuses in
  its `status_override.json` (the fourteen the rows closed, and the dated clauses of NEW-712, NEW-691, NEW-704 and NEW-157);
  `43-new-findings.md` was generated again, and only those rows and the count line changed. The plan's generator was run
  too, since the plan file is its input: its JSON line is as before and its four files came out byte for byte as committed,
  as "Checks run while writing these records" says.
- Not changed: the design README and the design files (the rows and the fixes wrote their rulings and dated notes there);
  `tests/README.md`; `docs/api.md`; the two READMEs; `docs/DEPLOYMENT.md`; the live proof's evidence folder; the changelogs
  of waves L and M, which speak of their time.

## The tally

- The generator prints `758 findings 26 open 26 Critical/High`, and the register's own line reads "758 new findings; 732
  fixed, 26 open". It counts every row whose status does not start with "open" as fixed. By the statuses themselves:
  670 start with "fixed" (664 naming their commit; six a records commit without its hash), 44 with "ruled" (19 of them
  also name a commit), 10 with "closed", 8 with "doc fixed", and 26 are open.
- This step's twenty rows (NEW-739 to NEW-758) are eighteen Low and two Medium (NEW-742 and NEW-743, the whole-system
  review's): nine are closed by a commit (NEW-739 to NEW-743, NEW-744 by records, NEW-747, NEW-748, and NEW-758 by this
  records commit) and eleven are open.
- Before this step: 738 rows, 29 open. Fourteen of those twenty-nine are closed now: NEW-721, NEW-723 to NEW-728, NEW-730,
  NEW-731, NEW-733, NEW-734, NEW-736 to NEW-738. Eleven more are open.
- Root causes: 47 of 48 closed; RC-01 (the credentials in git history) waits on the owner. Wave N closes none.
- Board: 34 rows in the Open table (33 that wait and I-032 with a closed status), 79 in the Closed table. Before: 32 and 73.
- Rulings: F1 to F108; F104 was taken by the coordinator in wave N and F108 was written by row N.2. No F109.
- The review round: the lane's review three Low; the whole-system review two Medium and five Low; no Critical, no High.
- The gate on the wave's tree: FAIL, for the owner's two items (I-001, I-089), as on every tree since `2f33031`; tests 1485
  passed, 203 skipped; tier2 200 passed, 1 failed; the web step's unit tests 398 passed in 54 files.

## Notes

- **The date.** These records are dated 2026-11-29 by the host's clock (CST, UTC+8), as the rows dated their notes. The
  tracker's history line carries the UTC time, as its lines before it do.
- **The gate's `commit:` line.** The summary names the lane's head. A commit of the lane's branch is not written in a
  document of this repository (it resolves only on the lane's branch), so the line in "The Check" says where the tree is:
  the tree id is one for the lane's head and for `e3c4b3d`, and any reader can ask `git rev-parse e3c4b3d^{tree}` for it.
  The full hash is in the coordinator's record.
- **Line numbers** are those of the tree at `e3c4b3d`, read by the records step, unless a line says the tree it names.
  Some of the rows' own numbers moved under the reviews' fixes or by one: the spec's release criterion is line 381 (379
  in row N.2's commit), and its checklist's "Source install" line is 372 (370 when the lane's review cited it), the note
  of WN-2's fix having put two lines above them; the spec's test is `tests/test_docs_gate_and_env.py:74` (71 in the row's
  commit); `clean_up` is `tests/service/test_recall_index_live.py:232` (the teardown the review read was at 197-208);
  F108 is the design README's line 254 (the row's note says 255); design 11's cell is line 430 (428 when the row's note
  cited it, its own note having gone in at 395); `compose.py`'s decline code is at 387-394 (385-389 in the row's commit);
  and the handoff's lines that the scope guard reads are those of the tree at `e3c4b3d`, this entry's commit moving them.
- **A row that names no hash.** NEW-758 is closed by this records commit, which cannot hold its own hash. This entry, its
  line in the changelog index and the commit's subject are how a reader finds it.
- **The pushed head.** By the remote-tracking ref in this checkout and its reflog, the review branch was pushed twice more
  on 2026-11-29 after wave M's records: at 12:21 by the host's clock, to `5b87872` (the record of that wave's push), and at
  12:24, to `a81277c`, the plan's wave N section. The head on the remote is `a81277c`, so pull request #3 holds everything
  to it, and the eight commits of the wave and these records are not in it. The handoff said `219a7d6`; it says `a81277c`
  now. This step pushed nothing, and installed no hook (`git config core.hooksPath` is unset in this checkout).
- **The push, dated 2026-11-29.** After these records and their two corrections were read, the review branch was pushed at
  18:09 by the host's clock, as a fast-forward from `a81277c` to `82cb1e2`: the eight commits of the wave and the records
  with their two corrections; the remote-tracking ref and a `git ls-remote` of the branch name `82cb1e2` after it. Before
  the push the coordinator read the range `a81277c..82cb1e2` with the repository's scanner against the remote's heads: 102
  blobs, all text, none skipped, no value flagged. The redaction scanner's patterns over the 2,961 added lines found a
  made-up turn id (a UUID constant of `tests/test_pull_seats.py`) and, in `tests/test_report_redaction.py`, the scrubber's
  own made-up values (constants the file documents as made up, a made-up database URL of a test, and the name of a pytest
  warning that reads as a long word). `scripts/scan_secrets.py` was clean on the tree. No hook is installed in the
  checkout (`git config core.hooksPath` is unset), so no gate ran at the push: the gate's result is the Check above, run
  on the lane's tree, which is the tree `e3c4b3d` carries; the three commits after it changed records only. Pull request #3
  is open, not merged, and nobody has been asked to review it. It holds everything to `82cb1e2`, and the commit that holds
  this line, which is pushed after it and names no hash of its own.
- **No new F ruling.** The two fixes dated three built rules (F99, F104 and F106) and one sentence of F108 (iii), the lane's
  form for a review's fix of a built rule: a dated note naming its option and the one not taken. A coordinator who wants
  WS-1's denial rule, WS-2's monotonic clock or WS-4's record over code as F109 has what it needs in the dated notes and in
  this entry's "Rulings"; the records step writes no ruling.
- **A records commit was never gated.** NEW-748 is a finding against a records step's own text: three lines the
  wave M records wrote into the handoff made the scope guard fail on the trees from `c3783fc` to `a81277c`, the lines and
  the rule being unchanged there (the rows met it on three of them), and no gate ran on those trees, the wave M Check
  having run on the tree before its records. The rule for whoever writes the handoff is on NEW-748's row: a line that
  names the Codex seat's command holds the verdict on that same physical line.
- **The seven conditions** are restated in the handoff's State block as this wave leaves them. Condition 1 holds with the
  new counts; condition 2 holds but for the owner's items, which are the same as before the wave (no row of this wave adds a
  live part); condition 3 does not hold for the same three parts, on the new tree; condition 6 holds, this wave's
  whole-system review having found no Critical or High; condition 7 holds by these records, which had no independent read
  when this line was written and have had two since (the two last sections).

## Checks run while writing these records

Run by the records step before this entry was finished and again after this section was written; the gates themselves
were not run by it.

- From `<agents_debate checkout>`: `git log`, `git show --stat` and `git patch-id --stable` on the eight commits
  `a81277c..e3c4b3d`, and on their eight sources in the lane, read from this checkout's object store (no command was run in
  the lane)
  - each exists on the review branch with the subject the coordinator's record gives, and each carries the same patch as
    its source: the same patch id, eight times; `git rev-parse <commit>^{tree}` gives `9be9ef606eab6ca959aa9587bfa66666cee2b70f`
    for the lane's head the gate names and for `e3c4b3d`; `git log --oneline 2f33031..e3c4b3d` prints 38 commits.
- The gate's step logs of the run on the wave's tree, read again
  - `tests.log`, `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`,
    `dependency-audit.log` and `wheel.log` hold their lines of the summary; `web.log` holds the web step's own run, the
    unit tests' two summary lines among them, and ends with both generated files matching; `tier2.log` (whole) holds
    the dots, the one failure and its last line; the three setup logs end at the migrations named in "The Check";
    `secrets-history.log` was counted (25 lines), not read; `container-audit` left no log file.
- From `<tmp>`: `python3 gen_new_findings.py`, after the data changed (once: after the twenty rows and the sixteen
  statuses were written)
  - `758 findings 26 open 26 Critical/High` (exit 0). `git diff` of the generated file against the committed one: the
    eighteen rewritten rows (fourteen closed, four dated), the twenty new rows and the count line, nothing else (39
    insertions, 19 deletions; 749 lines before, 769 after). The generator was not run on the old data by this step.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`, after
  the plan file changed
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0);
    `01-findings-register.md`, `40-remediation-plan.md` and the two fix lists came out byte for byte as committed, the
    plan's numbered rows being the generator's input and none having changed.
- From `<agents_debate checkout>`: `.venv/bin/python -m mypy tests/`, the run NEW-755 rests on
  - `Found 186 errors in 70 files (checked 229 source files)` (exit 1): 150 under `tests/` in 66 files and 36 in four
    `scripts/` files; four under `tests/protocol`, all in `tests/protocol/test_stages.py`. The row's count on the tree
    before the reviews' fixes was 183 in 70 files (228 checked).
- From `<tmp>`: `python3 redact_scan.py`, its whole output read
  - files 65 hits 766 (exit 0): 760 uuid (one in design 40 line 178 and 759, the ids of the throwaway run, in the eight
    files of the live-proof bundle) and 6 ip (example addresses: one in the register's line 328, three in line 33 of
    `43-new-findings.md` and two in its line 133; their values are not repeated here); no other pattern. Every line of the
    output was matched by a script to one of its two shapes, and the six that are not a uuid, with the first and the last
    line of each file's hits, were read by eye. The scanner's own patterns, run by the records step on the same five targets
    as the tree was committed, print the same 766 lines and no other: nothing this step added to the files it reads is
    flagged. The scan reads neither this entry nor the two index files, so the next check is the one that covers them.
- A script of the records step over every line this step added to its nine files (this entry whole)
  - the scanner's eight patterns with the scanner's own exemption for slugs and paths, the two worktrees' names, a home
    directory other than the service one, and the lane's name: no hit, over 1,049 lines.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.39s (exit 0), the count of the last records step.
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with every file of this step staged
  - No credential-shaped strings in tracked files. (exit 0) Its two other modes, as extras: `--candidate`, No
    credential-shaped strings in candidate paths. (exit 0); `--self-test`, scan_secrets.py self-test passed (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_codex_scope.py`, an extra
  check, since this step edits `docs/HANDOFF.md`, which the guard reads line by line
  - 39 passed in 0.04s (exit 0): each of the handoff's lines that names the command holds its verdict on that line.
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 18 steps, the Wave N step the last); the Wave N step has `status`, `evidence` and
    `blocked_on`; its other 17 steps and its `dependencies` are as committed. The history's 43rd line has the keys and the
    types of the line before, is ASCII, in order of time, and its `at` is the tracker's `updated_at`; its first 42 lines
    are as committed.
- The board and the register
  - 34 open rows of six cells and 79 closed rows of three, no id in both tables and none twice; of the register's 26 open
    rows, 24 name a row of the Open table in their Status (I-060, I-065, I-076, I-078, I-081, I-082, I-086, I-094, I-102,
    I-103 and I-106 to I-113) and the other two (NEW-582 and NEW-690, whose issue rows are in agents_memory) are named by
    the Source cells of I-090 and I-091. Every `NEW` id a board row names is a row of the register.
- A script of the records step over the added lines: every hex token of seven to forty characters, every relative link,
  and every citation of a path and a line
  - 46 distinct tokens are hex, seven to forty characters: 41 are commits on the review branch (the 40 of seven
    characters and `98ecba29`), none a commit of a lane's branch alone; `4a980994`, `a9c1f205`, `c11abba5` and
    `e6a06df8` are agents_memory's, which the handoff and the plans board name, and no object of this repository; and one
    is a tree id. 47 relative links on the added lines, each resolving to its file.
  - Every citation of a path and a line in this entry, in the register's twenty rows and sixteen statuses and in the
    board's added lines was printed beside the lines it names on the tree at `e3c4b3d` and read: 191 distinct citations
    in this repository's files, each in bounds (a short form a sentence gives a file it named before, `Keys.vue` or
    `drive.py`, resolved to its path and counted among them), and four in the venv's pytest 9.1.1 (`_pytest/python.py:1726-1736`,
    `_pytest/_io/saferepr.py:29-34`, `_pytest/runner.py:388` and `_pytest/terminal.py:1172-1188`), read there.

## Corrected after an independent reader read these records

An independent reader read these records on 2026-11-29, after they were committed (`d6cd71e`), against the tree at
`e3c4b3d`, and found eight errors (RV-1 to RV-8), all Low; the scans found nothing. Each was read again in the tree before
it was corrected: the counts RV-2 and RV-3 rest on are a collection's, a syntax tree's and `git log`'s now, not a row's
note. Searching its eight files for every passage of each kind, the records step found two more of the RV-4 kind; they are
corrected here and named under RV-4. No status, count or state moved: the register's count line is as it was, and NEW-730
stays fixed and NEW-753 open, their text now saying twelve. The lines above keep their words except where this section says a
line was changed in place. The errors of a records step get no `NEW` id.

**What the reader found, and what changed.**

- **RV-1. The plan's row N.2 named neither its own commit nor two of the rows it left.** Its Change cell gave the two fixes
  and not `c3dad19`, and its Closes cell said "the two rows of its own are I-106 and I-107". The row left four: NEW-745,
  NEW-746, NEW-750 and NEW-751 each say "the note of row N.2" in the register, and their board rows are I-106, I-107, I-109
  and I-110, as this entry says under row N.2 and the handoff's Next lists. Changed in place: the plan's row, both cells.
- **RV-2. The scope guard's line test has twelve cases, not thirteen.** This entry under row N.3, NEW-730's Status, NEW-753's
  Evidence and board row I-103 said thirteen: the row's note's count, repeated by the records step without a count of its
  own. The parametrize decorator of `test_a_line_that_names_the_command_says_the_verdict_in_either_language`
  (`tests/test_codex_scope.py:110-153`) holds twelve cases, five held and seven waived; a collection gives 12 under that
  name and 39 for the file (5, 12, 1, 13 and 8 by test); and the row's `14 failed, 25 passed` on the tree before the change
  reads as five of the twelve, the eight passages and the guard on the handoff's three lines (NEW-748). The thirteen of the
  switch rule's GUIDES beside it is another count, and stands (13 collected). Changed in place: this entry under row N.3,
  board row I-103, and the two data files (below).
- **RV-3. The whole-system review read 36 commits, and 21 of its 22 names changed anything but records and plans.** This
  entry, the plan's Check and the tracker said the review read 38 commits and that its list holds the 22 that changed
  anything but records and plans. The enumeration this entry gives makes 36 (5, 1, 9, 4, 1, 6, 3, 1 and 6 by group), which
  is what `git log --oneline 2f33031..a6c567e` prints; the two fix commits came after the review, and `git log --oneline
  2f33031..e3c4b3d`, which counts them too, prints 38. One of the 22 names is the final records commit `021111c`, whose 15
  files are all under `docs/` but `tests/README.md`. Changed in place: this entry's first paragraph on the review, the plan's
  Check, the tracker's `main.status` and the Wave N step's evidence. The history's 43rd line keeps its text (below).
- **RV-4. WS-5 and WS-6 are open, not closed.** The plan's Check said "WS-4, WS-5, WS-6 and WS-7 are closed by records in
  `e3c4b3d`, two of them as board rows (I-106, I-107)", and the tracker's `main.status`, the step's status and its evidence
  said the same. The register, the board and this entry's "New findings" had it right: WS-4 is closed by records and WS-7 is
  fixed in `e3c4b3d`; WS-5 and WS-6 are dated there and stay open as NEW-745 and NEW-746 with their board rows I-106 and
  I-107. Changed in place: the plan's Check and the tracker's three places; and two passages of the same kind, found by the
  records step: this entry under row N.2, which said WS-6 "fixed in `e3c4b3d`", and the handoff's Recent slice, which said
  the seven findings fixed. The history's 43rd line keeps its text (below).
- **RV-5. Four gaps, five faults.** This entry and the plan's Check said the second pass read the four gaps as "four faults
  already in the list" and then named five, WS-3, WS-4, WS-5, WS-6 and WS-7 (GAP-3 holds two). Changed in place: this
  entry's "What the second pass found", the plan's Check, the tracker's `main.status`, the step's status and its evidence.
- **RV-6. WS-2's board row is I-094.** This entry's "condition 6, plainly" said of the three open findings and the notes
  that "each has its board row, I-106 to I-113"; WS-2 is NEW-712's evidence and NEW-712's row is I-094. The eleven notes are
  at I-106 to I-113, as the plan's Check says. Changed in place: that bullet's last clause.
- **RV-7. The plans board put I-099 under a ruling.** Its row said the six closed rows closed "the first two under rulings
  F104 and F108": I-098 is F104's and I-100 is F108's; I-099 is closed by the spec's correction and under no ruling of the
  wave. Changed in place: that clause.
- **RV-8. N.3 and N.4 were built in two commits each.** This entry's first section, the plan's wave N section and the
  tracker's step status said "each row one commit with its test, the test first". The subjects of `e157417`, `90077f4`,
  `9f5ac7d` and `a6c567e` say "(1 of 2)" and "(2 of 2)". Changed in place: the three sentences. The same sentence in the
  plan's and the tracker's wave L and wave M sections stands: their nine and six commits are one per row and the reviews'
  fixes.

**The data and the generators.** Two of the coordinator's data files were wrong, and the register was regenerated after
them. `status_override.json`: NEW-730's Status, one key of its 135. `new_extra_wave_n.json`: NEW-753's Evidence, one cell
of one of its twenty rows. From `<tmp>`: `python3 gen_new_findings.py` printed `758 findings 26 open 26 Critical/High`
(exit 0), the line it printed before the correction. `git diff` of the generated file against the records commit: two rows,
each on its own line (NEW-730 and NEW-753), 2 insertions and 2 deletions, one word in each row, 769 lines before and after.
The plan's generator was run too, since the plan file changed: its JSON line is as before (findings 215, clusters 48,
verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0), and `git status` names the same eight files before
and after it: it rewrote none.

**The other records.** The board: row I-103 (34 open rows of six cells and 79 closed rows of three, as before). The handoff:
condition 7 says the wave's records have been read once since, and the wave's Recent slice says what the reviews fixed and
what they left open. The plan: its status line says the same of the read. The plans board: the one clause (RV-7). The
tracker: `updated_at` is the time of the history's 44th line (`records-corrected`); `main.status` says the wave's records
have been read once since, and in its other changed clauses and the Wave N step's `status` and `evidence` says what RV-3,
RV-4, RV-5 and RV-8 made true; the step's `step`, `owner` and `blocked_on`, the other 17 steps, `dependencies` and
`main.next_evidence` are as committed. The history is append-only: its 43rd line (`wave-n-closed`) is as committed and
keeps its three wrong clauses, and the 44th says what they should have said. The changelog's index line needed no change: it
names no count or line that moved. This entry's Notes say too that condition 7's records have had a read since.

**Checks run for this correction.** Run by the records step before this section was written and once more after it was;
the gates were not run by it. Every output was read: the redaction scan's 767 lines through a script that matches each to
the scanner's line shape, and by eye for all that are not a uuid.

- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766 (exit 0): 760 uuid (759 in the eight files of the live-proof bundle and one in design 40 line 178)
    and 6 ip (example addresses: one in the register's line 328, three in `43-new-findings.md`'s line 33 and two in its line
    133; their values are not repeated here); no other pattern. The output is byte for byte the run recorded under "Checks
    run while writing these records" (`diff` of the two outputs: no line). The scan reads neither this entry nor the two
    index files; the next checks cover them.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed (exit 0): in 0.38s, and in 0.42s once more after this section was written.
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with every file of this correction staged
  - No credential-shaped strings in tracked files. (exit 0)
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_codex_scope.py`, an extra
  check, since this correction edits `docs/HANDOFF.md`, which the guard reads line by line
  - 39 passed in 0.04s (exit 0): the handoff's three lines that name the command hold "refused" on the line.
- A script of the records step over every line this correction adds to its eight files (this entry whole)
  - the scanner's eight patterns with the scanner's own exemption for slugs and paths, the two worktrees' names, a home
    directory other than the service one, and the lane's name: no hit, over 874 lines before this section was written and
    990 with it. Of the 35 distinct hex tokens of seven to forty characters on those lines, the 33 of seven characters
    (`d6cd71e`, the records commit, among them) are each a commit on the review branch, none a commit of a lane's branch
    alone; `4a980994`, which the plans board's row and this entry name, is agents_memory's and no object of this
    repository; and one is a tree id, `e3c4b3d`'s. 39 relative links on those lines, each resolving to its file.
- A script of the records step over every path and line on the lines this correction adds
  - 88 distinct citations in this repository's files on the tree at `e3c4b3d`, each in bounds (a short form a sentence
    gives a file it named before resolved to its path), and four in the venv's pytest, read there. All but one were read
    beside their lines for the records commit; the one new, `tests/test_codex_scope.py:110-153` in the history's 44th line
    and in this section, was read beside its lines now.
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 18 steps, the Wave N step the last); `updated_at` is the time of the history's 44th
    line (`records-corrected`); the history's 44 lines are JSON with the keys and the types of the line before, ASCII, in
    order of time, and its first 43 lines are as committed (`diff` of the committed file against the working file's first
    43 lines: no line).
- The board and the register
  - 34 open rows of six cells and 79 closed rows of three, one row changed (I-103); the register's two rows on their own
    lines, 769 lines before and after, its count line as it was; of its 26 open rows 24 name a row of the Open table in
    their Status and the other two are NEW-582 and NEW-690, as before.
- For RV-2 and RV-3, from `<agents_debate checkout>`
  - `git show e3c4b3d:tests/test_codex_scope.py`, read with the `ast` module: the decorator at 110-153 holds 12 elements, 5
    held and 7 waived, and the file's tests are 5, 12, 1, 13 and 8 by test; the file is the same at the checkout's head
    (`git diff --quiet e3c4b3d HEAD -- tests/test_codex_scope.py`). `git log --oneline 2f33031..a6c567e` prints 36 and
    `2f33031..e3c4b3d` 38, the two being `8ad0cf5` and `e3c4b3d`; `git show --stat 021111c`: 15 files, all under `docs/`
    but `tests/README.md`.

## Corrected after a second independent read

A second independent reader read these records and their first correction on 2026-11-29, after that correction was
committed (`81d54f5`), and found one error (RV2-1), Low; the scans found nothing. It was read again in the tree before it
was corrected, with a script that counts what the first script did not. No status, count or state moved: the register's
count line is as it was, and no data file changed. No plan row's record changed. The errors of a records step get no
`NEW` id.

**What the reader found, and what changed.**

- **RV2-1. Two check records said every commit-shaped token is a commit on the review branch; the script behind them
  read seven-character tokens alone.** The first correction's record said so of 33 distinct tokens on its 990 lines, and
  the records commit's record of 40 on its 1,049. Counted again from seven to forty characters, each token asked of `git
  cat-file -t`: the first correction's line set holds 35, the 33 of seven characters commits on the review branch, then
  `4a980994`, the agents_memory commit the plans board's row and this entry name, which is no object of this repository
  (`git rev-parse --verify --quiet '4a980994^{commit}'` exits 1), and `e3c4b3d`'s tree id, a tree; the records commit's
  line set holds 46, its 40 and `98ecba29` (Wave 3's row 3.1, named by a register row's `git blame`) commits on the
  review branch, `4a980994`, `a9c1f205`, `c11abba5` and `e6a06df8` agents_memory's, which the handoff and the plans board
  name, and a tree id. That none is a commit of a lane's branch alone holds on both line sets, as both records said.
  Changed in place: both records, and the lead of the records commit's bullet, which now names the scope its count has.
- **Not changed, and named for whoever owns it:** the same sentence form stands in the records of the final state and of
  waves L and M, in five commits this step read the tokens of (`f6b01ae`, `e41e279`, `b5a9eb7`, `c3783fc` and `219a7d6`),
  each over a line set that holds agents_memory's commits and a tree id besides its seven-character tokens. They are other
  steps' records: this step counted the tokens on each and read none of their sentences, and changed none of them.

**The data and the generators.** No data file was wrong, so the register's generator was not run and its file is as
committed. The plan's generator was run, since the plan's status line changed: its JSON line is as before (findings 215,
clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0), and `git status` names the same five
files before and after it: it rewrote none.

**The other records.** The handoff: condition 7 says the wave's records have been read twice since. The plan: its status
line says the same. The tracker: `updated_at` is the time of the history's 45th line (`records-corrected`); `main.status`
and the Wave N step's `status` say two reads since, and the step's evidence names this entry's two last sections; the
step's other text, its `step`, `owner` and `blocked_on`, the other 17 steps, `dependencies` and `main.next_evidence` are
as committed. The history's 45th line has no row in its `rows`, no plan row's record having changed. The history's first
44 lines are as committed. This entry's Notes say two reads since. The board, the plans board and the register needed no
change.

**Checks run for this correction.** Run by the records step before this section was written and once more after it was;
the gates were not run by it. Every output was read: the redaction scan's 767 lines through a script that matches each to
the scanner's line shape, and by eye for all that are not a uuid.

- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766 (exit 0): 760 uuid (759 in the eight files of the live-proof bundle and one in design 40 line 178)
    and 6 ip (example addresses: one in the register's line 328, three in `43-new-findings.md`'s line 33 and two in its line
    133; their values are not repeated here); no other pattern. The output is byte for byte the run recorded under "Checks
    run while writing these records" (`cmp` of the two outputs: no byte).
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed (exit 0): in 0.37s, and in 0.29s once more after this section was written.
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with every file of this correction staged
  - No credential-shaped strings in tracked files. (exit 0)
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_codex_scope.py`, an extra
  check, since this correction edits `docs/HANDOFF.md`
  - 39 passed in 0.04s (exit 0): the handoff's three lines that name the command hold "refused" on the line.
- A script of the records step over every hex token of seven to forty characters on every line this correction adds to
  its five files (this entry whole), each asked of `git cat-file -t`
  - 971 lines before this section was written and 1,043 with it; 40 distinct tokens before it and
    43 with it, the three more being commits of the review branch that this section names: the 34 of
    seven characters before it, and the 37 with it, are commits on the review branch, none a commit of a lane's branch
    alone; `98ecba29` is a commit on the review branch; `4a980994`, `a9c1f205`, `c11abba5` and `e6a06df8` are no object
    of this repository; and one is a tree. The same script on the two earlier line sets, as committed, gives the counts
    RV2-1 names: 990 lines and 35 tokens, 1,049 and 46.
- The older script's other patterns, over the same lines: the scanner's eight patterns with the scanner's own exemption for
  slugs and paths, the two worktrees' names, a home directory other than the service one and the lane's name
  - no hit. 20 relative links on those lines, each resolving to its file. 68 distinct citations in this repository's files
    on the tree at `e3c4b3d`, each in bounds, and four in the venv's pytest; none of them is new in this correction.
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 18 steps, the Wave N step the last); `updated_at` is the time of the history's 45th
    line (`records-corrected`); the history's 45 lines are JSON with the keys and the types of the line before, ASCII, in
    order of time, and its first 44 lines are as committed (`diff` of the committed file against the working file's first
    44 lines: no line).

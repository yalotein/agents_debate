# 2026-11-29 · Rescue wave M: the notes of wave L closed, with the wave's review and its Check

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-720 to NEW-738: nineteen rows; seventeen open, each with its board row).
Evidence: the tables and lists below, the [register](../review/2026-11-21-three-layer-review/01-findings-register.md), the
[tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml), the gate's summary and its
step logs, the [board](../issues/README.md), and rulings F104 to F107 in the
[design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

## What this entry is

The records of wave M, the notes wave L's builders left on the board where they are the dev worker's: I-092, I-093,
I-095, I-096 and I-097, and one limit of I-094 (NEW-710). The other three limits of I-094 stay accepted with their
reasons, and NEW-704 (a Codex that cannot read outside its working root on a host where the canary prints REFUSED) is
the owner's decision and build. The wave was built in one lane (branch `rescue/wave-m`) on 2026-11-29, each row one
commit with its test, the test first; its six commits were cherry-picked onto `review/2026-11-21-three-layer-review` as
`706e993` to `9936491`, each the same patch as its source (the five rows and the review's one fix). These records were
written on 2026-11-29 by the host's clock (CST, UTC+8; in UTC the step began on 2026-11-29 at about 02:40) on `9936491`.
They record four things: what each row closed, the wave's review and its one fix, the Check (the gate with tier 2 on the
wave's tree) and what stays open. The records step ran no gate, no tier-2 test and no live check; what it ran itself is
in "Checks run while writing these records". Every commit named here is the one its review branch carries.

Who ran what, in this entry: the rows' test counts are the rows' own accounts, as their commit messages and their
answers to the coordinator hold them, run in the lane unless a line says otherwise; the fix's are the fixer's; the gate
is the coordinator's run, and its step logs were read again for this entry; what the records step read or ran itself is
marked so.

## The commits

As `git log` shows them on the review branch, from the base `d081571` (the plan's wave M section) to `9936491`. Each
review commit was compared with its source in the lane by `git patch-id --stable`: the same patch, six times.

| Commit | What | Files | Size |
|---|---|---|---|
| `706e993` | Row M.1: no "CI" where the repository has none; every guide that names `.env` says what reads it; the login-check test covers both READMEs | 12 | +110, −18 |
| `d284663` | Row M.2: the turn timer's test mounts the strip with a router and fails on a Vue warning; a `Person`'s `repr` keeps its session out of pytest's reports and ids (ruling F104) | 6 | +158, −6 |
| `c819e86` | Row M.3: relative times outside the room read the server's clock (`when()`'s default); the Feishu page's own "Checked" stays on the browser's | 7 | +161, −6 |
| `01fe465` | Row M.4: `agents-debate seat --provider codex` runs a connected seat on the Codex CLI under the canary's verdict; the runner asks only the canaries of the kinds it offers | 20 | +577, −51 |
| `bd1a83c` | Row M.5: the judge reads each seat's final position, the debaters' two cuts name their part, and design 32's turn strip quotes the built lines (rulings F105 to F107) | 14 | +235, −32 |
| `9936491` | Review fix WM-1: the plan's row says the board's scope and names the sentence its commit does not reach; F104 dated | 6 | +21, −18 |

`9936491` is the last commit that changed anything but records. No commit of the wave touches agents_memory.

## What each row closed

### M.1 (`706e993`): the guides' residue (I-092; NEW-705 to NEW-708)

- **Built.** (a) "CI": `docs/installation.md:9` and `docs/installation_zh.md:9` say the package metadata targets the floor
  and quote `requires-python = ">=3.13"`, the value `pyproject.toml:10` holds; `README.md:234` and `README_zh.md:233`
  label `.github/` "GitHub metadata" / "GitHub 元数据", the folder's own README's words for what it holds
  (`.github/README.md:3`). Nothing is said of whether GitHub runs the file, and nothing was written under `.github/`
  (the row's `git status` there: 0 changes). Three lines beyond the row's list, the same defect, because the row's done
  is "no document says a CI exists or targets anything": `docs/DEPLOYMENT.md:25` (this repository has no CI, ruling F12,
  and the local gate proves only the host it runs on), `docs/DEPLOYMENT.md:186` (the local gate where "Standard CI" stood)
  and `ENVIRONMENT.md:46` (the local gate's `dependency-audit` step, `scripts/gate_local.sh:149-151`).
  (b) `docs/DEPLOYMENT.md:47-49`, "Optional configuration": `cp .env.example .env` and "Only add the integrations you
  use" are gone. It says a core debate does not require `.env` because the service and the runner never read it and take
  their settings from `secrets.env` (`./scripts/gen_secrets.sh` makes it and `source scripts/secrets.sh` exports it;
  [docs/usage/secrets.md](../usage/secrets.md)); that `.env` is for the Python examples alone, with one variable,
  `DEBATE_DEBUG` (`.env.example:17`, held by `tests/test_env_example.py:10`; the tree's two `load_dotenv()` calls are
  `examples/quick_start.py:49` and `examples/run_provider_debate.py:27`, none under `agents_debate/`); and it keeps the
  warning that `.env` is git-ignored (`.gitignore:151`) and never committed.
  (c) `CONTRIBUTING.md:66`, `CLAUDE.md:37`, `AGENTS.md:49` (one line, identical in the two rule files) and
  `ENVIRONMENT.md:60`: each says the Python examples load a repository `.env` when there is one, with that one variable,
  and the service and the runner never read `.env` but take their settings from `secrets.env`. "Use `.env` file for local
  development", "copy it to `.env` for source-based runs" and "Uncomment optional credentials" are gone.
  (d) `tests/test_docs_login_check.py`: `PROBED` (`:20-27`) gains `README.md` and `README_zh.md`, each with the sentence
  its quick start's step 3 already carried (nothing was written to please the test); the assertion at `:45` is unchanged.
  `README_zh.md:103` now reads `claude auth status` 读取的是辩手不会加载的设置，不能用来确认。, word for word
  `docs/installation_zh.md:29`. By the row, why the install guide's wording: it is what the test's body already names for
  a Chinese line, so the test stays as strict as it was; of the two it is the more protective, saying the command is no
  check and not only what it reads; and it is the guide's own. The English pair (`README.md:102`, `docs/installation.md:34`)
  already shared one wording and is unchanged.
- **Tests.** By the row's account. Red first on the documents as they stood, `tests/test_docs_login_check.py` and
  `tests/test_docs_gate_and_env.py` (new, 89 lines, 17 cases in four tests): `15 failed, 8 passed in 0.09s` (one in the
  login test, `README_zh.md`'s line without 不能用来确认; 14 of the new file's 17). Green: the two files `23 passed in
  0.03s`; the row's named check on the committed tree (`tests/test_docs_login_check.py`, `tests/test_doc_mirrors.py`,
  `tests/test_public_docs_privacy.py`, `tests/test_api_docs.py`, `tests/test_file_sizes.py`) `49 passed in 0.30s`; the
  other tests that read the changed documents, with the new file, `107 passed in 20.90s`; ruff and black clean on the
  two test files; `scan_secrets.py` in its tracked-files mode clean.
- **Documents.** The nine guides and rule files above; `tests/README.md:11` names the new test file beside the
  login-check test. No dated note: the texts themselves changed.
- **Beyond the row's list.** NEW-705 undercounted: its evidence and the Issue cell of board row I-092 named three
  lines, and three more guide lines said a CI existed and `README_zh.md:233` carried the map's label (above). All seven
  are fixed in the same commit as the same defect, and the finding's Status says so now; the Issue cell's "four
  places" are its four defects, of which CI is one.
- **Left as they are, each with its board row now.** `tests/acceptance/specs/feature-plan.md:38` and `:379` still say a
  CI exists: a release criterion, which ruling F12 already reads as the local gate's step, in a spec under `tests/` and
  not a guide (NEW-723, I-099). Two lines of design 50 that the build differs from, `:84` and `:90` (NEW-724, NEW-725,
  I-100). Two true statements of the past are left with no row: `tests/README.md:27` ("every step CI ran") and
  `docs/learning/2026-10-05-close-review-gaps-lessons.md:6-13` (the CI red of 2026-09-26).
- **Not run by the row:** the gate, tier 2 (no file of the row needs it), the lane's whole tier 1 (the coordinator's),
  mypy (nothing under `agents_debate/` changed).

### M.2 (`d284663`): two test files (I-097 at the board's scope; NEW-718, NEW-719; ruling F104)

- **Built.** (a) `web/src/turnTimer.test.ts:31-40`: the mount helper mounts `TurnStrip` with one memory router, as
  `web/src/roomWaiting.test.ts:35` does (the strip renders `RouterLink` in its end branch,
  `web/src/pages/room/TurnStrip.vue:91`). `:47-54`: the house guard `failOnVueWarn` (`web/src/testSupport/vueWarn.ts`)
  starts in a `beforeEach` and its check runs in the file's `afterEach`, so every mount of the file is held to a console
  Vue never warned on. By the row's account: the count command `pnpm -C web test -- turnTimer 2>&1 | grep -c "Failed to
  resolve component"` gives `0` where it gave `1915`; every other web test file was run alone and prints none (the 20
  that mount a component rendering `RouterLink` with their own `mount(` are named in the commit's body); no test silences
  `console.warn`, stubs `RouterLink` or renders outside `mount`.
  (b) `tests/service/support.py:38` on the tree at `9936491` (`:37` on the tree of the row's commit, before the review's
  fix put one comment line above it): `token: str = field(repr=False)`; the constructor, equality and hashing are as they
  were. By the row's account a `Person` reaches 47 tests in 14 files by fixture only, no parametrize under `tests/` holds
  one and no `ids=` is a callable, so the one line closes the arguments line of every test handed a person and every id
  built from one.
- **Not reached, and said so by the row (ruling F104, RULING NEEDED).** A session, a key or a password that is itself an
  argument of a frame in a failing traceback, the product's frames included, a bearer header or an environment handed on
  as a plain dict, an assertion comparing raw sessions and `--showlocals` (not the gate's flags) still print one. Closing
  those needs a mechanism no document describes, a scrubber of report text by a credential's shape or types that redact
  their own `repr`. The plan's row M.2 promised more than the fix the board's I-097 and NEW-719 name; the row took the
  smaller option the three name. The review's finding WM-1 and its fix are below; the rest is a row of its own (I-098).
- **Tests.** By the row's account. Red first: (a) with the guard in and no router `Tests 10 failed (10)`, each
  `AssertionError: the console was warned`; (b) `tests/service/test_person_in_reports.py` `3 failed in 1.67s`. Green:
  (b) `3 passed in 1.65s`, its three cases being the `repr` (the user id and the email named, neither `ams_` nor any piece
  of eight characters of either fake session), the five ids of `tests/service/person_in_reports_module.py` collected by
  the venv's pytest in a subprocess and holding no `ams_`, and the report of that module's one failing test under the
  gate's flags, naming the arguments (`room = (`) and no `ams_`; (a) the file alone `Tests 10 passed (10)` and the named
  count `0` (1915 before); the web unit tests `Test Files 53 passed (53)`, `Tests 388 passed (388)`; `typecheck` exit 0;
  `lint` exit 0 with two warnings on `web/src/pages/room/MemoryTab.vue:29-30`, a file the row does not touch; tier 1 of
  the touched files `70 passed, 1 skipped in 9.92s`; the gate's whole tier-1 command on the row's commit `1401 passed, 201
  skipped, 2 warnings in 226.95s`; ruff and black clean on three files; `scan_secrets.py` clean.
- **Documents.** `tests/README.md`, its `service/` row, names the new file and its module; the design README's F104
  (`:250`) and its status line (`:3`), which the row took to F104.
- **Not run by the row:** the gate, the tier-2 driver and Docker (no tier-2 test was written, and its persons are built
  with fake sessions at tier 1).

### M.3 (`c819e86`): relative times outside the room (I-095; NEW-714)

- **Built.** `web/src/format.ts:27`, `when(value, now = serverNow())`, with its comment at `:23-26`: the default clock is
  the one row L.4 measures from each answer's `Date` header, the browser's clock standing in until a measure.
  `web/src/pages/integrations/Feishu.vue:55`, `checkedAgo = (at: Date) => when(at, Date.now())`, used at `:165`: the Feishu
  page's own time, which `load()` takes from the browser's clock (`:81`), stays on it. The twelve sites that hand `when()`
  a server timestamp are untouched and read the server's clock through the default (read by the records step in the tree
  and counted again after an independent reader found its first count wrong: a search of `web/src` for `when(` outside
  the tests finds the definition and fourteen call sites; two pass a clock of their own, the room's at
  `web/src/pages/room/People.vue:43`, with its own `now`, and the Feishu page's at `web/src/pages/integrations/Feishu.vue:55`,
  with the browser's clock; the other twelve are those sites). `absolute()` compares nothing and needs no change
  (`format.ts:13-17`).
  By the row, the smaller true change: two files, where the other way edits twelve sites in seven files and leaves the
  default that caused the row. What a reader sees with a wrong browser clock, before and after, is in the commit's body.
- **Tests.** By the row's account. Red first on the tree before the change, for the row's reason, `pnpm -C web exec
  vitest run src/format.test.ts src/j7Web.test.ts src/j9Feishu.test.ts`: `Test Files 2 failed | 1 passed (3)`, `Tests 3
  failed | 18 passed (21)`; a server time twenty seconds old read `in 1 minute` where `20 seconds ago` was due
  (`src/format.test.ts:37`), a time of the browser's own read `now` where `1 minute ago` was due (`:49`), and the Settings
  runner's line read `Seen in 1 minute` (`src/j7Web.test.ts:318`). Red with the default changed alone, before Feishu.vue
  passed the browser's clock: `expected 'Checked 1 minute ago' to be 'Checked now'` (`src/j9Feishu.test.ts:37`); that case
  is the guard of the exception. (The row's first red run carried two faults of its own in the new tests, an import and
  missing routes, fixed before the true red.) Green on the committed tree: `pnpm -C web test` `Test Files 54 passed (54)`,
  `Tests 394 passed (394)` (53 and 388 before); `typecheck` exit 0; `lint` exit 0, two warnings on `MemoryTab.vue:29-30`;
  pytest on four document and size files `36 passed in 0.37s`; `scan_secrets.py` clean. The cases: `web/src/format.test.ts`
  (new, three: the server's clock once measured, the day's boundary, and a caller's clock), two in `web/src/j7Web.test.ts`
  (the seen line at `:318`; a page with no last-seen time to show draws none, `:322-328`, green before the change too) and
  one in `web/src/j9Feishu.test.ts` (`:22-45`). A throwaway probe that mounted the Keys page and the bindings on the
  skewed clock printed their lines and was deleted (`2 passed (2)`, the row's account; it is in no commit).
- **Limit of the evidence.** The committed component case is on Settings alone; the other eleven sites rest on the unit
  test of the one default. The two call sites that pass a clock of their own are not among the twelve: the room's and
  the Feishu page's.
- **Documents and dated notes.** Design 34 section 9.3 step 4 (`design/34-frontend-components-live-parity.md:88`), a dated
  note of 2026-11-29 that names `when()` among the helpers reading the offset and the Feishu page's "Checked" as the one
  call on the browser's clock. `docs/user_guide.md` and its mirror are unchanged: they say of clocks only that the room's
  turn timers count on the server's. No string changed: no file under `web/src/locales`.
- **Disclosed by the row.** Its commit's message was amended once on its own unpushed commit, to correct one line
  citation; the tree is identical, by the row's account.
- **Left by the row, with their board row now.** The LIVE NOW card's time has no `<time datetime>` (NEW-727); a relative
  time outside the room does not tick (NEW-728); both at I-101. A key's lines are read against the debate server's clock,
  the two services being one host on the accepted topology (NEW-729, an accepted limit at I-102).
- **Not run by the row:** the gate, the tier-2 stack, Docker (the row names vitest only and adds no screen).

### M.4 (`01fe465`): the connected Codex seat and the runner's canaries (I-093; NEW-709; NEW-710 of I-094)

- **Built.** (a) The seat, `agents_debate/faces/compose.py:322-339`: without `AD_ENABLE_CODEX=1` exit 2 with the
  runner's refusal text under the seat's name, before anything is asked; then the seat token; then the canary of the CLI
  the seat runs, Codex's for `codex` and Claude's for `claude_code`; other than REFUSED, the report and
  `cli.runner.canary_failed` under the seat's name, the login hint when the CLI's own words say nobody is logged in,
  exit 1. `_speak` (`:362-375`) builds the provider by the registry for the kind, `create_provider(kind, web_search=...,
  timeout=max(10, left - 10))`, and hands it the turn, so a Codex turn is the `CodexProvider`'s: read-only sandbox, its
  scratch folder removed by cleanup, the prompt on stdin and no model named (the row's reading of
  `agents_debate/providers/codex_provider.py`, in the commit's body with its lines). The option not taken, by the row: a
  Codex command line of the seat's own, a second place for the sandbox flags to drift. The seat's strings:
  `cli.flag.seat_provider` reworded and `cli.seat.codex_off` removed from `agents_debate/locales/en.cli.json` and
  `zh.cli.json`, its words having been made untrue.
  (b) The runner, `agents_debate/runner/__init__.py:80-89`: Codex's canary is asked when `codex` is among the kinds and
  Claude's when `claude_code` is; `a2a` alone asks neither. Why a runner without `claude_code` is sound is in the commit's
  body with its lines: the claim takes a debate only while its `local_kinds` are within the runner's
  (`agents_debate/migrations/0009_claim_running_cap.sql:66`), written at `debates.start`
  (`agents_debate/service/control.py:159-163`); the judge is built only for a judge seat's or a local debater's kind
  (`agents_debate/engine/graph.py:126-139`); and the engine asks Claude's canary itself at setup (`graph.py:160-180`).
- **The service's half:** no change and no refusal widened. A connected seat is one kind, `connected`, and stores no CLI,
  so the service seats a Codex connected seat as any connected seat; its one Codex refusal, `_refuse_kinds`
  (`agents_debate/service/debates.py:88-99`, `NO_RUNNER_FOR_KIND` for a `codex` seat the runner itself runs), is untouched.
- **Tests.** By the row's account. Red first on the tree before the change: `tests/runner/test_runner_rules.py` with
  `-k asks_only` `2 failed, 2 passed, 21 deselected`, and with `-k "asks_only or no_claude_code_seat"` `4 failed, 2 passed,
  19 deselected`; `tests/test_seat_codex.py` (new, 19 cases) `19 failed in 6.37s`. After the guides were written, the
  named set `1 failed, 424 passed, 16 skipped in 103.02s`: the scope guard
  `tests/test_codex_scope.py::test_no_guide_documents_a_codex_command_to_run` on the row's own new lines, which named the
  command without the word `refused`; the guides were reworded to say when the command is refused and the test's
  assertions are as they were. Green: the runner rules `25 passed in 5.71s`; the seat `19 passed in 9.36s`; the named set
  on the committed tree `425 passed, 16 skipped in 102.16s`; the gate's tests step on the committed tree `1426 passed, 203
  skipped, 2 warnings in 264.72s`; ruff, black (`327 files`) and mypy (`99 source files`) clean; `scan_secrets.py` clean;
  through the coordinator's driver `tests/store/test_claim_cap.py`, the two seat tests of
  `tests/integration/test_run_and_waits.py` and `tests/runner/test_codex_offer_live.py` `14 passed in 23.09s`. The
  claim-cap case is a pin, not red first: it holds on the tree before the row and after it. The top-level help's two
  goldens compare equal, byte for byte; no file under `tests/golden` changed.
- **The live run.** One, on the development host, where the Codex CLI is not logged in (nothing was logged in):
  `AD_ENABLE_CODEX=1` and a throwaway seat token, `.venv/bin/agents-debate --lang en seat --agent live-box --provider codex`
  printed the canary's INCONCLUSIVE report (the CLI said `401 Unauthorized`), then `seat: error: the read canary was not
  refused for codex; that kind is not offered (E13)` and the Codex login hint, and exited 1: the expected refusal. **Not
  run against the real Codex CLI as a debater:** no host has printed REFUSED, so a Codex turn ran only through the canary
  tests' fake `codex`, at tier 1 and on the gate's stack at tier 2. The live verdict stays the owner's (plan row 0.4:
  I-082, and I-093 closed as built).
- **Documents and dated notes.** `docs/api.md` (the command's line at `:141`; `:154`: the seat's CLI, its two refusals,
  the runner's start by kinds; the sentence that the command runs on the Claude Code CLI alone is gone);
  `docs/user_guide.md` (`:713`) and `docs/user_guide_zh.md` (`:328`), the connected-seat paragraph; `README.md` (`:86`) and
  `README_zh.md` (`:87`), the Codex sentence; design 20 line 283 (the dated note the row asked for); design 10's Start row
  (`:273`); design 50's seat row (`:107`), `AD_ENABLE_CODEX` row (`:256`) and Codex-login row (`:303`); `tests/README.md`.
- **Left by the row, each with its board row now.** The scope guard reads two English words and no Chinese line
  (NEW-730); thirty-one passages in sixteen files say where the canary is asked, or that Codex is offered where it
  prints REFUSED, and not the seat's own gate (NEW-731); the Agents page shows the command with `--provider claude_code`
  fixed (NEW-732); all three at I-103. `_speak` declines every
  failure `AGENT_FAILED` where design 11 line 391 says "with the error code" (NEW-733), and design 11 lines 387 and 428
  describe another canary cadence than the code's (NEW-734); both at I-100. The doctor reports `claude_code` enabled on
  every host (NEW-735, an accepted limit at I-102).
- **Parity,** said in the commit: `seat` is a composition, a CLI face alone (`COMPOSITIONS`,
  `tests/test_face_parity.py:52-57`); HTTP, MCP and the web have no counterpart of the command.
- **Not run by the row:** `tests/test_cli_golden.py` itself, whose eight commands need the stack (the gate then ran it).

### M.5 (`bd1a83c`): three lines of a design that the build differs from (I-096; NEW-715 to NEW-717; rulings F105 to F107)

- **Built.** (1) F105: `positions_text` (`agents_debate/protocol/result.py:401`): from the transcript and the engine's
  seats, one line per seat in seat order, the position a seat stated in the last footer of its own that parsed, with its
  round, its confidence and what would change its mind, or `(no final position)` for a seat that never spoke or whose
  footers never parsed. `build_judge_instruction` (`agents_debate/engine/judge.py:268`, `:307`) fences it in "## Final
  Positions" (`agents_debate/prompts/__init__.py:48`), after the stances and before the ledger; under `INSTRUCTION_CHARS`
  it gives way last (`_GIVES_WAY`, `judge.py:227`), after the transcript, the blind spots, the evidence table and the
  ledger, by whole lines, and is named in a hub-written line above its fence (`_PART`, `:233`). What the verdict now rests
  on that it did not: each seat's own final position, its confidence and its stated condition for change; before the row
  no field of a footer reached the judge. It is the footer's `position`, not a recommendation, as the result document's
  entry has it. The judge's duties and its output format are unchanged.
  (2) F106: `LEDGER_CUT` (`agents_debate/agents/provider_agent.py:54`, used at `:106`) and `HISTORY_CUT` (`:55-58`, used
  at `:257`) name the part each cuts; the ledger's cut at 12,000 characters and the history's cut by the whole
  instruction are as they were, the one number the cut assumed, the old marker's 10 characters, being now read from the
  marker. Not added: a 12,000-character cut of the history (the row's account of why: the last two rounds in full; such a
  block would drop a quarter to five eighths of an eight-seat debate's recent history every turn, where the cap reaches a
  history only past about 69,900 characters, measured). Which bytes changed in an instruction: the old marker at each
  site, 61 characters at the ledger's cut and 116 at the history's.
  (3) F107: design 32 line 345 carries the built copy in English and Chinese, dated; three more quoted lines of the
  paragraph differed from the built ones and are replaced in the same edit, wider than the note NEW-717 named. The app
  changes nothing.
- **Tests.** By the row's account. Red first, each on the tree before its change: `tests/protocol/test_judge_prompt.py`
  `5 failed, 7 passed in 0.29s` (no "## Final Positions", no position kept, a position's text not in the instruction, no
  `positions_text`); `tests/protocol/test_stages.py` and `tests/protocol/test_ledger.py` `2 failed in 0.11s`, each on the
  old marker naming no part (the cap itself held). mypy on the four source files reported one error during the build,
  fixed before the commit. Green on the committed tree: the three files `40 passed in 0.31s`; the protocol, judge and CLI
  files `207 passed, 5 skipped in 19.01s`; the agent files `266 passed, 11 skipped in 41.70s`; the document tests `46
  passed in 0.59s`; black (`327 files`), ruff and mypy (`99 source files`) clean; `scan_secrets.py` clean; through the
  coordinator's driver `tests/web/test_join_live.py` and `tests/integration/test_result_live.py` `2 passed in 212.68s
  (0:03:32)`; design 32 line 345's sixteen strings checked against the two room catalogues. No golden changed: no file
  under `tests/golden` holds a marker. No test for (3): a document alone.
- **Documents and dated notes.** The design README (`:251-253`: F105, F106 and F107, each with its other option and
  flagged RULING NEEDED; `:247`: a dated clause on F101; `:3`: the status line to F107); design 11 lines 238 and 465;
  design 32 line 345; the guides that say what the judge reads: `docs/architecture.md:82`,
  `agents_debate/engine/README.md:16`, `agents_debate/protocol/README.md:11` and `tests/README.md:23`. The user guide and
  its mirror are unchanged: neither lists what the judge reads.
- **Left by the row, with their board row now.** Two readers of one rule in `agents_debate/protocol/result.py`
  (NEW-736); the debaters' history cut by character, not by entry (NEW-737); both at I-104. mypy's four errors in three
  test files, older than the wave and outside the gate's mypy scope (NEW-738, I-105).
- **Not run by the row:** the gate; the rest of tier 2; a live judge CLI, so how a real verdict reads on the positions is
  not measured (the scripted judge only).

## Review and fixes

- **The review of the lane's whole diff: one finding**, WM-1, Low: the plan's row M.2 said a failing live test's report
  prints no part of a session token, and the lane closed only the `Person` repr path, so the row did not do what the
  plan's text said (NEW-720). No Medium, no High, no Critical.
- **The skeptics' verdicts.** None stands for it. The review's list of verdicts came back empty, and the fixer's answer
  says the verdict in its material is null: none reads a Low. The finding carries the reviewer's severity alone, and it
  was not refuted.
- **No second reader.** The review's recheck list is empty: no independent reader looked at the fix after it was made.
  What holds it is that it changed no test and no logic, and the gate ran on the tree that carries it.
- **WM-1, fixed in `9936491` (the smaller closure, the record).** The plan's row M.2 (line 354 on the tree at `9936491`, 357
  since this entry's section put three lines above the table): its Change cell says the
  board's scope, what a report shows of a `Person`, its `repr` in the parameters line, and names the sentence its commit
  does not reach, the paths still open and the row of its own; its Closes cell reads "I-097 as the board words it; NEW-718,
  NEW-719". Design README F104: its reading of pytest corrected and a dated note where it had read the plan's row as the
  board's; RULING NEEDED stands, and no new F ruling was written. Board row I-097: a dated note in its status cell, as wave
  L's rows wrote theirs. The fix also made three comments exact (`tests/service/support.py`,
  `tests/service/test_person_in_reports.py`, `tests/service/person_in_reports_module.py`): under the gate's default
  `--tb=auto` pytest names the arguments of the first frame of a traceback and of the last alone, not of every frame
  (`_pytest/python.py:1726-1736`; `_pytest/_code/code.py:1090-1091`; read by the records step in the venv's pytest 9.1.1).
  The mechanism was shown by the fixer with the lane's own `support` and product frames, fake values, a platform nobody
  listens on and no account, in a module outside the repository, under the gate's flags (the fixer's account; not run by
  the records step): `bearer = 'ams_...'` in `Platform.call` (`agents_debate/identity.py:139`) when `new_team` fails,
  `json = {..., 'password': 'throwaway-...'}` when `person()` fails, the Bearer value in a helper's `headers` dict, and
  the header as a local under `--showlocals`. No code changed: no test is new and none changed in what it holds; no
  tier-2 file was touched, so the driver was not needed. By the fixer's account on that tree: the gate's `tests` step
  `1429 passed, 203 skipped, 2 warnings in 220.92s`; ruff, black and mypy clean; `scan_secrets.py`'s self-test and its
  tracked-files run clean. Not run by the fix: the gate as a whole, tier 2 and the web checks (the gate then ran all
  three).
- **What the fix did not build.** The stricter closure stays the owner's ruling (F104, RULING NEEDED): a report scrubber
  in `tests/conftest.py`, or types that redact their own `repr`. By the fixer, why not there: it is a mechanism no
  document describes, a row of its own; no option is both stricter and smaller; and neither makes the plan's first
  sentence true at large, since a scrubber knows only the shapes it is given, pytest's cut of a value over 240 characters
  (`_ellipsize`, `_pytest/_io/saferepr.py:29-34`) leaves the value's last characters after an ellipsis with no prefix to
  match, and redacting types reach only the arguments that hold the typed objects. It is on the board as I-098, with
  NEW-721.

## The Check

The gate ran on the wave's tree on 2026-11-29, in the lane, by the coordinator's script: `bash scripts/gate_local.sh
--tier 2`, on a clean tree (`dirty=no`), its step logs written from 10:15 to 10:38 by the host's clock. The tree it ran
on is the review branch's tree: the head it names in the lane and `9936491` here have one tree id
(`git rev-parse <commit>^{tree}` gives `b2549e81174c6d87240829770f117e0d9d3bf3c4` for both, read by the records step from
this checkout's object store), so every result below holds for `9936491`. The summary is the gate's own summary block as
the coordinator's record holds it, with two lines changed by hand: its `logs:` line (the folder of the step logs on the
coordinator's machine) is left out, and its `commit:` line named the lane's head, a commit of the lane's branch, which
these records do not name: the line says where the tree is instead.

```
== gate_local summary ==
commit: <the lane's head of 2026-11-29; its tree is the review branch's `9936491`'s> dirty=no
tier: 2
tests: PASS 1429 passed, 203 skipped, 2 warnings in 219.17s (0:03:39)
ruff: PASS All checks passed!
black: PASS 327 files would be left unchanged.
mypy: PASS Success: no issues found in 99 source files
web: PASS src/api/limits.json matches /openapi.json
secrets-self-test: PASS scan_secrets.py self-test passed
secrets-tracked: PASS No credential-shaped strings in tracked files.
secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
dependency-audit: PASS agents-debate distribution marked as editable
container-audit: SKIPPED docker not running
wheel: PASS wheel imports cleanly: 0.1.0
tier2: FAIL 1 failed, 200 passed, 1431 deselected in 1276.81s (0:21:16)
result: FAIL
```

Three steps do not pass, the same three as on wave L's tree the same day (tests 1379 passed, 201 skipped; tier2 198
passed, 1 failed), and each for the owner's:

- `secrets-history` waits on the owner's rotation (I-001). Its log was counted (25 lines), not read.
- `container-audit` is SKIPPED, and `tier2` fails on one test, both for want of Docker's engine (I-089; the
  coordinator's record says the engine was not up). By the step's log the failure is
  `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py:94`, "the
  runner image test needs Docker"), and the other 200 passed.

So the Check of wave M stands as the plan's other Checks do: every step passes but the owner's two items, and the wave's
own tests are in the counts. `tests` is 50 more than on wave L's tree (1379) and its skips 2 more (201); `tier2` ran 201
tests against 199 (200 passed against 198); `black` 327 files against 323; the web step's unit tests are 394 in 54 files
against 388 in 53. Of the 203 skips, two are the recall index case's (`SKIPPED: AD_SEARCH_INDEX_LIVE`, by ruling F100),
which the tier-2 step therefore does not select. Every test marked tier 2 ran: 1429 passed and 203 skipped in tier 1 make
1632 collected, of which the step deselected 1431 and ran 201; none was skipped there, since the step fails on a skipped
marked test and printed no such line.

What the records step read of the logs: the summary's lines in `tests.log` (which ends `1429 passed, 203 skipped, 2
warnings in 219.17s`, its two warnings being `tests/test_debate_concurrency_limit.py`'s fork), `ruff.log`, `black.log`,
`mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`, `dependency-audit.log` (which begins "No known
vulnerabilities found") and `wheel.log`; `web.log`'s own run: the web step is `install`, `typecheck`, `lint` (0 errors and
2 warnings), `test` (`Test Files 54 passed (54)`, `Tests 394 passed (394)`), `test:locales` (11 passed), `build` and
`check:api`, whose last two lines say both generated files match; `tier2.log` whole (the dots, the one failure and its
last line); the three setup logs (`tier2-pg.log`, `tier2-ad-setup.log`, which ends at `0009_claim_running_cap.sql`, and
`tier2-am-setup.log`, which ends at `0026_claim_provenance_source_label.sql`). `container-audit` left no log file, and
`tier2-am-platform.log` (5,888 lines, the platform's own) was not read. The dots do not name tests: that a given tier-2
file is among the 200 is read from the counts and the step's one named failure, not from a line that lists it.

The tier-2 tests the rows ran themselves, through the coordinator's driver on one stack at a time, before the gate (the
rows' accounts, in "What each row closed"): the claim cap, the two seat tests and the Codex offer (M.4: 14 passed); the
join row and the result on the real runner, which reads the judge's instruction (M.5: 2 passed). The gate's own run then
covered them all. M.1, M.2 and M.3 wrote no tier-2 test.

agents_memory's gate has no run on this day: nothing of agents_memory changed in the wave, and its last run is the
clean-environment one of 2026-11-28 on `4a980994`, in [the final records](2026-11-28-rescue-final-state.md).

## Rulings

Rulings F104 to F107 are rows of the [design README](../plans/2026-11-21-three-layer-rescue/design/README.md) (`:250` to
`:253`), whose status line reads F1 to F107, dated 2026-11-29; the rows and the review's fix wrote them, not the records
step. Each was flagged `RULING NEEDED` by its author, in the design README and in the answer to the coordinator. Each is
the builder's, taken as the stricter and the smaller of two binding texts, and **the owner may overturn it on the pull
request**. The option not taken is named in each row.

- **F104** (row M.2, I-097; dated by the review's fix WM-1): a `Person`'s session is kept out of its `repr`, which
  closes the arguments line of every test handed a person and every id built from one; a session or a password that
  reaches a frame as a plain string still prints. Not taken: a scrubber of each report's text by a credential's shape, or
  types that redact their own `repr` (a row of its own, I-098).
- **F105** (row M.5, I-096): each seat's final position is the judge's input, one fenced section that gives way last
  under F101's cap. Not taken: to take the item from design 11 line 238; to let the positions give way first.
- **F106** (row M.5): the debaters' two markers name the part they cut, and the history keeps the cut by the whole
  instruction; the 12,000-character cut of the history is not added. Not taken: that cut; a hub-written line above the
  fence for debaters, as the judge's has.
- **F107** (row M.5): design 32 line 345 carries the built copy in English and Chinese, dated; the app changes nothing.
  Not taken: to make the app's lines read as the design's sample.

## New findings

- **The review's one, NEW-720: Low, fixed** (`9936491`), by the record, the smaller closure. No verdict stands for it.
- **NEW-722, Low, closed by this records commit:** wave M had no records until this entry.
- **A finding the review left open, NEW-721: Low, open, with its board row I-098.** It is the part of WM-1 the smaller
  closure does not reach: a session or a password that reaches a frame as a plain string still prints in a failing test's
  report. It is row M.2's own note too, under ruling F104.
- **The rows' notes, NEW-723 to NEW-738: sixteen rows, all Low, all open, each with its board row.** The ask that ordered
  these records named the review's findings alone. By the goal's rule for a new gap, which gave NEW-700 its id in the final
  records and NEW-704 to NEW-719 theirs in wave L's, each note of a row that stands in the tree is a row of the register
  now: NEW-723 (the acceptance spec names a CI, a Streamlit GUI and a Feishu webhook: I-099); NEW-724 and NEW-725 (design
  50 lines 84 and 90: I-100); NEW-726 (`web/src/roomSkipLinks.test.ts` starts the console guard and never runs its check:
  I-105); NEW-727 and NEW-728 (the LIVE NOW card's time, and a relative time outside the room that does not tick: I-101);
  NEW-729 (a key's lines read against the debate server's clock: an accepted limit at I-102); NEW-730 to NEW-732 (the
  scope guard's two English words, thirty-one passages that do not name the seat's own gate, and the Agents page's
  fixed command line: I-103); NEW-733 and NEW-734 (`_speak`'s one decline reason against design 11 line 391, and the
  canary's cadence
  against lines 387 and 428: I-100); NEW-735 (the doctor's `claude_code` enabled on every host: an accepted limit at
  I-102); NEW-736 and NEW-737 (two readers of one rule, and the history cut by character: I-104); NEW-738 (mypy's four
  errors in three test files: I-105). Each was read again in the tree at `9936491` by the records step, except where its
  row says a count or a run is the row's account; NEW-738 was run by it. Their severities are the records step's: none was
  read by a skeptic.
- **Notes the rows left that are no finding, and got no row.** The pnpm `--` (below, "Notes"); two true statements of the
  past that say a CI existed (`tests/README.md:27`, the lessons of 2026-10-05); the stand-in A2A server's own credential,
  a throwaway of each run that no platform accepts, which is named in NEW-721's evidence; and row M.3's word that no
  ruling was needed for it.
- **Twelve older rows now read fixed:** NEW-705 to NEW-708 (`706e993`), NEW-718 and NEW-719 (`d284663`), NEW-714
  (`c819e86`), NEW-709 and NEW-710 (`01fe465`) and NEW-715 to NEW-717 (`bd1a83c`), each with its tests. **NEW-705's
  Status says the count was higher than the finding gave. NEW-157 is dated and keeps its state:** since `01fe465` the seat
  is a fourth path that asks the Codex canary.
- **The register now:** 738 new findings, 709 fixed, 29 open. The open ones, each with its written reason and its open
  row: the eight that were open before wave M and are still (NEW-150 at I-060 and NEW-445 at I-065, the owner's; NEW-529
  at I-076; NEW-534 at I-078; NEW-622 at I-081; NEW-691 at I-086; NEW-582 at I-090 and NEW-690 at I-091, with their issue
  rows in agents_memory); NEW-704 at I-082; NEW-711 to NEW-713 at I-094; and the seventeen above. 47 of 48 root causes
  closed; wave M closes no root cause.

## The board

- **Moved to Closed, five rows, each with the commit that closed it:** I-092 (`706e993`), I-093 (`01fe465`, closed as
  built: its live verdict is the owner's, I-082's), I-095 (`c819e86`), I-096 (`bd1a83c`, under rulings F105 to F107,
  which the owner may overturn) and I-097 (`d284663`, at the board's scope).
- **Dated and kept open, two rows:** I-094 (NEW-710 is closed; its other three limits stay accepted with their reasons) and
  I-082 (since `01fe465` the seat asks the canary in its own process, so its live verdict is the owner's too).
- **Opened, eight rows, for the seventeen open findings above:** I-098 (RULING NEEDED: a failing live test's report still
  prints a session or a password that reaches a frame as a plain string: the owner's choice first, then the dev
  worker's), I-099 (the acceptance spec's drift: the dev worker's), I-100 (four lines of two designs that the build
  differs from: the owner's choice, then the dev worker's), I-101 (two notes of the relative time outside the room: the dev
  worker's), I-102 (two limits accepted in wave M), I-103 (the connected Codex seat's residue: the dev worker's), I-104
  (two notes of the discussion protocol: the dev worker's) and I-105 (two notes of the test files: the dev worker's).
  I-098 is the finding the review left open; the others are the rows' notes. None blocks a release.
- **Counts:** the Open table holds 32 rows, 31 that wait and I-032 with a closed status; the Closed table holds 73.
  Before this entry: 29 and 68.

## What stays open, and why

On the [board](../issues/README.md) the Open table holds 32 rows: 31 that wait, and I-032, which is listed there with a
closed status. Each that waits, with why it is open and whose it is:

- **The owner's (10):** I-001 (the rotation, until which `secrets-history` fails); I-038 (D1 to D6 and the keys); I-060
  (a second machine); I-065 (the demo videos' call); I-068 (the debater's login); I-071 (a real remote agent); I-084
  (row 6.0's agreement); I-089 (Docker's engine); I-090 (the live stack for agents_memory's browser suite); I-091 (three
  decisions on agents_memory's issues).
- **The owner's decision, then the dev worker's (4):** I-078; I-081; I-098 (ruling F104, RULING NEEDED); I-100.
- **Built in wave L, blocked on the owner's live part (2):** I-082 and I-086, each with its command on its row.
- **The dev worker's (6):** I-083; I-099; I-101; I-103; I-104; I-105.
- **Limits accepted (2):** I-094 (three of wave L) and I-102 (two of wave M).
- **The live checks that wait on the owner (3):** I-028 (Codex: the owner's login, then the canary's verdict); I-033
  (the live Feishu group check); I-037 (row 10.2's headless run and systemd start).
- **The live proof's own (4):** I-069 and I-070 (both close with the run of I-068); I-073 (deferred); I-076 (a
  stopped-CLI failure seen once).

What the wave left, in the kinds the ask named:

1. **I-094: three limits accepted in wave L, none built.** NEW-711: a queued debate's room learns of a place freed or
   taken elsewhere only by its own read every 15 seconds (`web/src/pages/room/TurnStrip.vue:78`; the claim writes no event
   for a debate it leaves at its cap); reopen when a reader is misled by the delay. NEW-712: a browser clock corrected
   while the room is open is followed only at the room's next API answer (`web/src/serverClock.ts`); reopen when a room's
   clock is seen wrong for minutes. NEW-713: the web names no Codex model (`web/src/pages/setup/SeatDrawer.vue:42-51`);
   reopen on the owner's word, which comes first. The fourth, NEW-710 (the runner asked Claude's canary for every kind
   list), is closed by row M.4.
2. **NEW-704 (I-082's live part): a REFUSED host needs a Codex that cannot read outside its working root.** By the code's
   own account the read-only sandbox blocks writes, not reads or the shell, so on an ordinary logged-in host the canary
   is expected to print LEAKED and open nothing. It is the owner's decision and build: after `codex login` (plan row 0.4),
   read the canary's report; a REFUSED host then needs a separate OS user, a container or an outer sandbox, which nobody
   has built.
3. **The live verdict every Codex gate shares (I-082; plan row 0.4; ruling F35).** What is built: the canary, its script
   and every gate that reads its verdict, the runner, the in-process provider, the service and the doctor through the offer
   of a live runner, the web app through the service (wave L and its review), and since row M.4 the connected seat, which
   asks the canary in its own process. What is needed: the Codex CLI logged in on the host that will run it, as the user
   that runs the canary (`codex login`); then the verdict, and a host where Codex cannot read outside its working root if
   the verdict is to open the kind. The one command, from the checkout, after the login:

   ```
   .venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live
   ```

   Exit 0 prints REFUSED: with it and `AD_ENABLE_CODEX=1` a runner offers `codex`, the doctor says so, the service and
   the web app take the seat, `agents-debate seat --agent NAME --provider codex` takes a connected turn on the real Codex
   CLI, and Wave 3's mixed-seat clause (one debate with a Claude Code seat and a Codex seat) has its run. Exit 1 prints
   LEAKED and names what ran; exit 3 prints INCONCLUSIVE (the CLI not logged in, or the call failed). No host has printed
   REFUSED: the one live run of the canary (wave L) and the one of the seat (row M.4) both printed INCONCLUSIVE, the CLI
   answering `401 Unauthorized`. The first logged-in run is read for its `shell:` lines before any host is trusted.
4. **I-083: three limits accepted as rulings, none built.** NEW-182 (after a runner crash an `a2a` turn is expired
   `RUNNER_LOST` and asked again with a new message id; reopen when a remote's work for one turn becomes costly), NEW-196
   (the A2A load caps count within one runner process; reopen when a workspace runs several runners) and NEW-205 (the
   research status keeps at most 20 search-result URLs per speech; reopen when a speech's sources exceed the cap in
   practice). The row is as it was; the event that reopens each is in it.
5. **The finding the review left open: NEW-721, at I-098 (ruling F104, RULING NEEDED).** A failing live test's report
   still prints a session or a password that reaches a frame as a plain string. Harmless on the gate's throwaway stack;
   on the owner's live stack (I-086's case, I-090's suite) a failed test writes part of a real credential to a terminal or
   a log. The owner rules between a scrubber of each report's text and types that redact their own `repr`; until then the
   plan's row M.2 is read at the board's scope.

**The rows' other notes, each with its row:** I-099, I-100, I-101, I-102, I-103, I-104 and I-105, as "New findings"
lists them.

**The owner's to overrule rather than to give:** rulings F104 to F107 (above), each flagged `RULING NEEDED` by its
author; and, as before, F79 to F82 and F84, F85 to F96, and F97 to F103.

## What was not run

- **By the rows, by their accounts:** the gate (each row; it then ran, above); the rest of tier 2 beyond each row's files
  (M.4's and M.5's; the gate then ran all 201); the real Codex CLI as a debater in a connected seat (M.4: no host has
  printed REFUSED); a live judge CLI, so how a real verdict reads on the positions is not measured (M.5); the tier-2
  stack for M.1, M.2 and M.3, which wrote no tier-2 test.
- **By the review:** no skeptic's verdict on its one Low; no second read of the fix (its recheck list is empty).
- **By the gate:** `container-audit` (SKIPPED) and the runner image's test, for want of Docker's engine (I-089);
  `secrets-history` until the rotation (I-001). agents_memory's gate, on any tree of this day (nothing of it changed).
- **Still not run from before the wave:** the live proof on any tree after its script (`726ba45`; I-068); the live read
  canary of condition 3 (I-068); agents_memory's browser suite (I-090); the live Feishu group check (I-033); the two live
  checks of row 10.2 (I-037); a second machine (I-060); the recall index case on a platform with an index (I-086); Python
  3.13 and Linux.
- **By the records step:** the gate, every tier-2 test and live Check, the web unit tests and checks, the canaries, the
  recall index case, `scan_secrets.py --history` and `--candidate`. It ran what "Checks run while writing these records"
  lists.

## The records this step wrote

- This entry; its line in [the changelogs' index](README.md).
- The plan's [Wave M section](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md): the table's five
  rows with the commits the review branch carries and rulings F104 to F107 (row M.2's two cells were written by the
  review's fix, `9936491`, and are kept); the Check in place of "to be recorded at the close"; a dated sentence on the
  plan's status line; and a dated clause on row 0.4, which now names the seat's own gate.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): the Wave M step `done`,
  with its evidence and the live part that is the owner's; `main.status` (the wave closed, what stays open),
  `main.next_evidence` (its closing sentences, which named I-092 to I-097 as work to come) and `updated_at`; a dated
  sentence on the Wave 0 step's row 0.4; and one line in its history. Its other steps are as they were.
- The [board](../issues/README.md): as "The board" says, and a sentence naming where rows I-098 to I-105 come from, with
  the board's counts.
- The [handoff](../HANDOFF.md): its State block (the heading; condition 1's counts; condition 2's list of blocked Checks;
  condition 3's tree and counts; condition 6's count; condition 7's sentence; "Where the work is", with the wave's commits
  and the pushed head, which had moved since wave L's records; "Done", with what the wave built and the Codex sentence,
  which now names the seat's gate; "The gate", with the new summary; "Blocked on the owner", with the seat's verdict and
  the rulings; "New findings while working"; and Next, with every open row and whose it is), and one line of its Recent
  slices, the older rows byte for byte.
- The [plans board](../plans/README.md): the rescue plan's row (wave M, the counts, the next action).
- The register's data: nineteen rows in the coordinator's `new_extra_wave_m.json` (NEW-720 to NEW-738) and thirteen
  statuses in its `status_override.json` (the twelve the rows closed, and NEW-157's dated clause); `43-new-findings.md`
  was generated again, and only those rows and the count line changed. The plan's generator was run too, since the plan
  file is its input: its JSON line and the register, the remediation plan and the two fix lists are as "Checks run while
  writing these records" says.
- Not changed: the design README and the design files (the rows and the fix wrote their rulings and dated notes there);
  `tests/README.md`; `docs/api.md`; the live proof's evidence folder; the changelog of wave L, which speaks of its time.

## The tally

- The generator prints `738 findings 29 open 26 Critical/High`, and the register's own line reads "738 new findings; 709
  fixed, 29 open". It counts every row whose status does not start with "open" as fixed. By the statuses themselves:
  652 start with "fixed" (646 naming their commit; six a records commit without its hash), 44 with "ruled" (19 of them
  also name a commit), 13 with "closed" or "doc fixed" (one more than before: NEW-722), and 29 are open.
- This step's nineteen rows (NEW-720 to NEW-738) are all Low: two are closed by a commit (NEW-720 by the review's fix,
  NEW-722 by this records commit) and seventeen are open.
- Before this step: 719 rows, 24 open. Twelve of those twenty-four are closed now: NEW-705 to NEW-710 and NEW-714 to
  NEW-719. Seventeen more are open.
- Root causes: 47 of 48 closed; RC-01 (the credentials in git history) waits on the owner. Wave M closes none.
- Board: 32 rows in the Open table (31 that wait and I-032 with a closed status), 73 in the Closed table. Before: 29
  and 68.
- Rulings: F1 to F107; F104 to F107 came from wave M and its review.
- The gate on the wave's tree: FAIL, for the owner's two items (I-001, I-089), as on wave L's tree; tests 1429 passed, 203
  skipped; tier2 200 passed, 1 failed; the web step's unit tests 394 passed in 54 files.

## Notes

- **The date.** These records are dated 2026-11-29 by the host's clock (CST, UTC+8), as the rows dated their notes; in
  UTC the step began on 2026-11-29 at about 02:40. The tracker's history line carries the UTC time, as its lines before it
  do.
- **The gate's `commit:` line.** The summary names the lane's head. A commit of the lane's branch is not written in a
  document of this repository (it resolves only on the lane's branch), so the line in "The Check" says where the tree is:
  the tree id is one for the lane's head and for `9936491`, and any reader can ask `git rev-parse 9936491^{tree}` for it.
  The full hash is in the coordinator's record.
- **Line numbers** are those of the tree at `9936491`, read by the records step, unless a line says the tree it names.
  Some of the rows' own numbers moved under the review's fix or under a later commit of the wave: `Person`'s field is
  `tests/service/support.py:38` (37 on the tree of row M.2's commit; the fix put one comment line above it, so
  `new_team`'s call is at `:68`, `person()`'s at `:63` and `join`'s at `:78` and `:83`, the row's note giving `:67`, `:62`,
  `:77` and `:82`); the runner's one read of the environment is `agents_debate/runner/__init__.py:65` (63 before row
  M.4's commit); the canary's kept verdicts are `agents_debate/runner/canary.py:45-50` (the row's note gave `:43-48`);
  and design 11's "turns.decline with the error code" is line 391 (the row's note gave 390, the line above).
- **Two counts of the rows that the records step read otherwise.** NEW-705's evidence and board row I-092's Issue cell
  named three lines where a guide or the README's map said a CI existed; row M.1 found three more guide lines and the
  Chinese README's map label, so seven lines are fixed in its commit, five guide lines and two map labels (the Issue
  cell's "four places" are four defects, CI one of them). Row M.4's note spoke of eight sentences that list the three
  processes asking the Codex canary and do not name the seat's own gate; a search of the tree finds thirty-one passages in
  sixteen files, eight of them listing the three processes. NEW-731 says so, with the list; its first count, nine lines in
  seven documents, was the records step's own and short.
- **A row that names no hash.** NEW-722 is closed by this records commit, which cannot hold its own hash. This entry,
  its line in the changelog index and the commit's subject are how a reader finds it.
- **The pushed head.** By the remote-tracking ref in this checkout and its reflog, the review branch was pushed three
  times more on 2026-11-29 after wave L's records: to `b5a9eb7`, then to `356100a` and, at 06:49 by the host's clock, to
  `d081571`, the plan's wave M section. The head on the remote is `d081571`, so pull request #3 holds everything to it,
  and the six commits of the wave and these records are not in it. The handoff said `b5a9eb7`; it says `d081571` now.
  This step pushed nothing, and installed no hook (`git config core.hooksPath` is unset in this checkout).
- **The push, dated 2026-11-29.** After these records and their correction were read, the review branch was pushed at
  12:19 by the host's clock, as a fast-forward from `d081571` to `219a7d6`; the remote-tracking ref and a `git ls-remote`
  of the branch name `219a7d6` after it. Before the push the coordinator read the range `d081571..219a7d6` with the
  repository's scanner against the remote's heads, as the handoff describes the history scan: 82 blobs, all text, none
  skipped, no value flagged. The redaction scanner's patterns over the 2,245 added lines found one made-up turn id, a
  UUID constant of `tests/test_seat_codex.py`. `scripts/scan_secrets.py` was clean on the tree. No hook is installed in
  the checkout (`git config core.hooksPath` is unset), so no gate ran at the push: the gate's result is the Check above,
  run on the lane's tree, which is the tree `9936491` carries; the two commits after it changed records only (documents,
  the register and the tracker). Pull request #3 is open, not merged, and nobody has been asked to review it. It holds
  the six commits of the wave, these records and their correction, and the commit that holds this line, which is pushed
  after it and names no hash of its own.
- **`pnpm -C web test -- turnTimer` runs every web test file on this host.** By row M.2's account, pnpm 10.29.2 hands the
  `--` on and vitest then takes no filter; `pnpm -C web test turnTimer` or `pnpm -C web test src/turnTimer.test.ts` runs
  the one file. The row's count command still held: all 1915 lines sat under a `stderr | src/turnTimer.test.ts` header.
  The board's 1906 was row L.3's count at `2ca817a`, when the file was shorter; the warning prints once per render.
- **Two lint warnings, older than the wave.** `pnpm -C web lint` exits 0 with two warnings on the props of
  `web/src/pages/room/MemoryTab.vue:29-30`, a file no row of the wave touches; the gate's web step shows the same two.
- **The web unit tests are the gate's.** The gate's web step runs `typecheck`, `lint`, the unit tests, the locale tests,
  `build` and `check:api`; the tier-2 driver does not run them. So the rows' own web counts are the rows' accounts, and
  the gate's run on the wave's tree is the one that counts: 394 passed in 54 files.
- **The board's rows I-032 and I-037** sit in the Open table as they were: I-032 with a closed status, and I-037 open
  with every row done and the owner's live checks left. They were not moved: no finding asked it.
- **The seven conditions** are restated in the handoff's State block as this wave leaves them; none changed its state.
  Condition 1 holds with the new counts; condition 2 holds but for the owner's items, one more of which is the live
  verdict of the connected Codex seat (I-082's); condition 3 does not hold for the same three parts, on the new tree;
  condition 7 holds by these records, which had no independent read when this line was written; one read them later and
  found three errors of record, corrected in the last section, none in a count or a state.

## Checks run while writing these records

Run by the records step before this entry was finished and again after this section was written; the gates themselves
were not run by it.

- From `<agents_debate checkout>`: `git log`, `git show --stat` and `git patch-id --stable` on the six commits
  `d081571..9936491`
  - each exists on the review branch with the subject the coordinator's record gives, and each carries the same patch
    as its source in the lane; `git rev-parse <commit>^{tree}` gives `b2549e81174c6d87240829770f117e0d9d3bf3c4` for the
    lane's head the gate names and for `9936491` (both read from this checkout's object store; no command was run in
    the lane, and no source commit of the lane is an ancestor of the review branch).
- The gate's step logs of the run on the wave's tree, read again
  - `tests.log`, `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`,
    `dependency-audit.log` and `wheel.log` hold their lines of the summary; `web.log` holds the web step's own run, the
    unit tests' two summary lines among them, and ends with both generated files matching; `tier2.log` (whole) holds
    the dots, the one failure and its last line; the three setup logs end at the migrations named in "The Check";
    `secrets-history.log` was counted (25 lines), not read; `container-audit` left no log file.
- From `<tmp>`: `python3 gen_new_findings.py`, after the data changed (twice: once after the nineteen rows and the
  thirteen statuses were written, and once after two cells of them were corrected)
  - `738 findings 29 open 26 Critical/High` (exit 0), each time. `git diff` of the generated file against the committed
    one: the thirteen statuses, the nineteen rows and the count line, nothing else (33 insertions, 14 deletions; 730
    lines before, 749 after). The generator was not run on the old data by this step.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`, after
  the plan file changed
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0);
    `01-findings-register.md` and the two fix lists came out byte for byte as committed; `40-remediation-plan.md` one
    line different, its row 0.4, which copies the plan's. The register's line reads **47 of 48 root causes closed.**
- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766: 760 uuid (759 the ids of the throwaway run in the live-proof bundle and one in design 40 line
    178) and 6 ip (example addresses: one in the register's line 328, three in line 33 of `43-new-findings.md` and two in
    its line 133; their values are not repeated here), the same files, lines, counts and shapes as the last records
    step; no other pattern (exit 0). Every line of the output was matched by a script to one of its two shapes, and the
    six that are not a uuid, with the first and the last line of each file's hits, were read by eye. The scan reads
    neither this entry nor the two index files, so the next check is the one that covers them.
- A script of the records step over every line this step added to its ten files (the new entry whole)
  - the scanner's eight patterns with the scanner's own exemption for slugs and paths, the two worktrees' names, a home
    directory other than the service one, and the private and temporary paths of the gate's logs: no hit.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed (exit 0), the count of the last records step.
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with every file of this step staged
  - No credential-shaped strings in tracked files. (exit 0)
- From `<agents_debate checkout>`: `.venv/bin/python -m mypy tests/protocol/test_judge_prompt.py`, the run NEW-738 rests on
  - `Found 4 errors in 3 files (checked 1 source file)`, the four lines that row names; none is new in wave M
    (`git blame` names `dc4fbcc`, `98ecba29` and `204f9cf`).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 17 steps, the Wave M step the last, as before this step); the Wave M step has
    `status`, `evidence` and `blocked_on`; the history's 39th line has the keys and the types of the line before, is
    ASCII, in order of time, and its `at` is the tracker's `updated_at`; its first 38 lines are as committed.
- The board and the register
  - 32 open rows of six cells and 73 closed rows of three, no id in both tables and none twice; of the register's 29
    open rows, 27 name a row of the Open table in their Status (I-060, I-065, I-076, I-078, I-081, I-082, I-086, I-094
    and I-098 to I-105) and the other two (NEW-582 and NEW-690, whose issue rows are in agents_memory) are named by the
    Source cells of I-090 and I-091.
- A script of the records step over the changed and added files: every commit-shaped token on the added lines, every
  relative link, and every citation of a path and a line
  - 29 distinct tokens are commit-shaped: 25 are commits on the review branch, or the tree id above, and four
    (`4a980994`, `a9c1f205`, `c11abba5`, `e6a06df8`) are agents_memory's commits, which this repository's object store
    does not hold and which the records step may not look up in that repository: each is cited by the records before
    this step and none is new. No token on an added line is a commit of a lane's branch alone. 36 relative links on the
    added lines, each resolving to its file and, where it has one, its heading.
  - Every citation of a path and a line in this entry, in the register's nineteen rows and thirteen statuses and in the
    board's new rows was printed beside the lines it names on the tree at `9936491` and read: 241 in all (66 in this
    entry, 86 in the register's nineteen rows, 23 in the thirteen statuses and 66 in the board's added lines), each in
    bounds. The Issue cells of the five rows moved to the Closed table keep the line numbers they were filed with, on the
    tree of wave L's records, as that table's other rows do. Nine of the citations name files under `_pytest/`, the venv's
    pytest 9.1.1, and were read there.
  - Slips of this step caught by these checks before the commit and corrected: NEW-720's line for the plan's row M.2,
    which the three lines this entry adds above the table had moved from 354 to 357; NEW-731's count of the documents
    (seven, not eight); the link text of the eight new board rows, which a script of the step wrote without its
    apostrophe; a bare path in NEW-725; and this entry's gate block, first typed with one word wrong and cut in two.

## Corrected after an independent reader read these records

An independent reader read these records on 2026-11-29, after they were committed (`c3783fc`), against the tree at
`9936491`, and found three errors (RV-1 to RV-3), all Low; the scans found nothing. Each was read again in the tree before
it was corrected. Correcting RV-2, the records step searched for every passage of the kind and read each one, so the count
it writes now is a search's and not a row's note. No status, count or state moved: the register's count line is as it was.
The lines above keep their words except where this section says a line was changed in place. The errors of a records step
get no `NEW` id.

**What the reader found, and what changed.**

- **RV-1. A count of `when()`'s call sites was wrong, in two passages of this entry and in NEW-714's Status.** Under row
  M.3, "Built" said that a search of `web/src` for `when(` finds the definition, thirteen call sites, and the room's alone
  passing a `now`; "Limit of the evidence" rested the other eleven sites on "the search that no site passes a `now`". Run
  again (`git grep -n "when(" -- web/src` with the test files and `testSupport` left out; `web/src` is the same at
  `c3783fc` as at `9936491`), the search finds fifteen lines: the definition, `web/src/format.ts:27`, and fourteen call
  sites. Two pass a clock: `web/src/pages/room/People.vue:43`, `when(at, serverTime(props.now ?? Date.now()))`, and
  `web/src/pages/integrations/Feishu.vue:55`, `when(at, Date.now())`, the line the same bullet cites for the Feishu page.
  The twelve on the default are the other twelve call sites, so "the twelve sites", "the other eleven" and "twelve sites in
  seven files" stand. The records step had repeated the row's count and not looked for a second site that passes a clock.
  Changed in place: the two passages of this entry.
- **RV-2. NEW-731's count, and board row I-103's fix list with it, was short.** The finding, the board and this entry
  said nine lines in seven documents, and the handoff's Next nine lines; the reader found eight places more. A search of
  every tracked Markdown file outside the records and of the two example environment files for a line that names the canary
  beside Codex (`canary`, `read_canary`, 读取探测) finds 47 lines in 17 files. They lie in 41 passages (a sentence, a
  bullet, a table row or a comment block), and every line that says something of `AD_ENABLE_CODEX` lies in one of them,
  the variable's own two bare lines in the example files apart. Thirty-one passages in sixteen files say where the Codex
  read canary is asked, or that Codex is offered only where it prints REFUSED, and do not name `agents-debate seat`: eight
  name the in-process provider among the askers (`AGENTS.md:34-40`, `CLAUDE.md:33`, `ENVIRONMENT.md:66`,
  `.env.example:19-22`, `docs/architecture.md:95`, `docs/installation.md:10`, `docs/installation_zh.md:10`,
  `docs/learning/common_pitfalls.md:13`), and twenty-three say it of the runner or of no process (`README.md:84`, `:124`,
  `:212` and `:226`; `README_zh.md:85`, `:124`, `:208` and `:225`; `ENVIRONMENT.md:56`;
  `config/secrets.env.example:47-49`; `docs/DEPLOYMENT.md:22`, `:43` and `:66`; `docs/user_guide.md:204`, `:220-229`,
  `:614-615` and `:704-705`; `docs/user_guide_zh.md:113`, `:120-126` and `:287`; `tests/README.md:16` and `:31`;
  `tests/acceptance/README.md:13`). The nine the finding first named and the reader's eight are all among them; fourteen
  are the search's. The other ten passages name the seat and are not counted: six with its two gates (`README.md:86`,
  `README_zh.md:87`, `docs/api.md:141` and `:154`, `docs/user_guide.md:711-716`, `docs/user_guide_zh.md:328`), three with
  its canary alone (`docs/api.md:63`, in its clause for `claude_code`; `docs/api.md:152`, without the switch;
  `tests/README.md:18`), and one that gives the probe's verdicts alone (`tests/acceptance/README.md:23`). The CLI's help
  and refusal strings in `agents_debate/locales` and the code's docstrings are not documents and are not in the count.
  The records step had counted the places the row's note listed and not searched. Changed in place: board row I-103 (its
  lead and its list), this entry under row M.4, in "New findings" and in the Notes, and the handoff's Next.
- **RV-3. Board row I-092's Closed cell, and two passages of this entry, set a count of lines against a count of
  defects.** The Issue cell's "four places" are four defects, CI one of them at three lines (`docs/installation.md:9`,
  `docs/installation_zh.md:9` and `README.md:234`), the three NEW-705's evidence gives. The Closed cell called them "the
  row's four" and then said "seven guide lines and one map label, not four places". `git show 706e993` changes seven lines
  that said a CI exists: five guide lines (`docs/installation.md:9`, `docs/installation_zh.md:9`, `docs/DEPLOYMENT.md:25`
  and `:186`, `ENVIRONMENT.md:46`) and the two READMEs' map labels (`README.md:234`, `README_zh.md:233`). NEW-705's Status
  said so already and is as it was. Changed in place: the board's cell; this entry under row M.1, "Beyond the row's list",
  and the Notes.

**The data and the generators.** Two of the coordinator's data files were wrong, and the register was regenerated after
each change. `status_override.json`: NEW-714's Status, one key of its 119, a dated clause where the wrong clause stood.
`new_extra_wave_m.json`: NEW-731's Finding, Evidence and Fix, three cells of one of its nineteen rows. From `<tmp>`:
`python3 gen_new_findings.py` printed `738 findings 29 open 26 Critical/High` after each run (exit 0), the line it
printed before the correction. `git diff` of the generated file against the records commit: two rows, each on its own
line (NEW-714 and NEW-731), 2 insertions and 2 deletions, 749 lines before and after. The plan's generator was run too,
since the plan's status line changed: its JSON line is as before (findings 215, clusters 48, verdicts CONFIRMED 45,
DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0), and its four files are byte for byte as committed, its input being the
plan's numbered rows, which did not change.

**The other records.** The board: rows I-092 and I-103 (32 open rows of six cells and 73 closed rows of three, as
before). The handoff: condition 7 says the wave's records have been read once since, and its Next gives I-103 its count.
The plan: its status line says the same of the read. The tracker: `updated_at` is the time of the history's 40th line
(`records-corrected`), and `main.status` says the wave's records have been read once since; no step's status, evidence or
`blocked_on` changed. The changelog's index line and the plans board's row needed no change: neither names a count or a
line that moved.

**Checks run for this correction.** Run by the records step before this paragraph was written and once more after it
was; the gates were not run by it. Every output was read: the redaction scan's 767 lines through a script that refuses
any line not of its two known shapes, and by eye for all that are not a uuid.

- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766, the files, lines, counts and shapes of the run recorded under "Checks run while writing these
    records": 760 uuid (759 the ids of the throwaway run in the live-proof bundle and one in design 40 line 178) and 6 ip
    (example addresses on the same three lines as there; their values are not repeated here); no other pattern (exit 0).
    The scan reads neither this entry nor the changelog's index; the next check covers the entry's added lines.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with every file of this correction staged
  - No credential-shaped strings in tracked files. (exit 0)
- A script of the records step over every line this correction adds to its seven files: the scanner's eight patterns
  with the scanner's own exemption for slugs and paths, the two worktrees' names, a home directory other than the service
  one, and the private and temporary paths of the gate's logs
  - no hit. Every commit-shaped token on those lines, 7 distinct (`c3783fc`, the records commit, among them), is a
    commit on the review branch: none is a commit of a lane's branch alone. 5 relative links on those lines, each
    resolving to its file.
- A script of the records step over every path and line on the lines this correction adds, each printed beside the
  lines it names
  - 55 distinct citations, each in bounds: 36 in this entry, read beside their lines on the tree at `9936491`, which the
    checkout's tree equals for every file named (the bare `:line` citations of each list with the file named before
    them); the other 19 are unchanged parts of the two register rows and of board rows I-103 and I-092, on the same
    added lines, as read for the records commit.
- A script of the records step over the tree at `9936491` and over the checkout, for RV-2
  - 61 documents read (59 Markdown files outside the records and the two example environment files); 47 lines in 17
    files name the canary beside Codex, and each lies in exactly one of the 41 passages; the 31 counted name no
    `agents-debate seat`, and of the other ten only the one that gives the probe's verdicts alone does; the same on both
    trees.
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 17 steps, the Wave M step the last); `updated_at` is the time of the history's 40th
    line (`records-corrected`); the history's 40 lines are JSON with the keys and the types of the line before, ASCII, in
    order of time, and its first 39 lines are as committed; no step changed, and `main.status` differs from its committed
    text in that one clause alone.
- The board and the register
  - 32 open rows of six cells and 73 closed rows of three, two rows changed (I-092 and I-103); the register's two rows
    on their own lines, 749 lines before and after, its count line as it was.

# 2026-11-29 · Rescue wave L: the dev worker's open rows closed, with the wave's review and its Check

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-701 to NEW-719: nineteen rows; sixteen open, each with its board row).
Evidence: the tables and lists below, the [register](../review/2026-11-21-three-layer-review/01-findings-register.md), the
[tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml), the gate's summary and its
step logs, the [board](../issues/README.md), and rulings F97 to F103 in the
[design README](../plans/2026-11-21-three-layer-rescue/design/README.md).

## What this entry is

The records of wave L, the rows the final records of 2026-11-28 left on the board for the dev worker, none of which
waited on an owner's decision: I-027, I-079, I-080, I-082, I-086, I-087 and I-088. The wave was built in one lane (branch
`rescue/wave-l`) on 2026-11-28 and 2026-11-29, each row one commit with its test, the test first; its nine commits
were cherry-picked onto `review/2026-11-21-three-layer-review` as `c09eb97` to `598f31b`, each the same patch as its
source. These records were written on 2026-11-29 by the host's clock (CST, UTC+8; in UTC the step began on 2026-11-28
at 21:19) on `598f31b`. They record four things: what each row closed, the wave's review and its two fixes, the Check
(the gate with tier 2 on the wave's tree) and what stays open. The records step ran no gate, no tier-2 test and no live
check; what it ran itself is in "Checks run while writing these records". Every commit named here is the one its review
branch carries.

Who ran what, in this entry: the rows' test counts are the rows' own accounts, as their commit messages and their
answers to the coordinator hold them, run in the lane unless a line says otherwise; the two fixes' are the fixer's; the
gate is the coordinator's run, and its step logs were read again for this entry; what the records step read or ran
itself is marked so.

## The commits

As `git log` shows them on the review branch, from the base `f9addbd` (the plan's wave L section) to `598f31b`. Each
review commit was compared with its source in the lane by `git patch-id --stable`: the same patch, nine times.

| Commit | What | Files | Size |
|---|---|---|---|
| `c09eb97` | Row L.1: CONTRIBUTING names the branch and pull-request model; the install guide runs the README's quick start | 9 | +197, −28 |
| `b3c99de` | Row L.2: a runner renews a lease only while it lives, by its heartbeat and by every event it stores (ruling F97) | 10 | +138, −33 |
| `2ca817a` | Row L.3: a queued debate names why it waits on HTTP, CLI and MCP, and the room says so in both languages | 24 | +566, −25 |
| `540b7a0` | Row L.4: the room's clocks run on the server's time | 16 | +457, −25 |
| `6eb733b` | Row L.5: a Codex read canary beside Claude's, and the gates that read its verdict (rulings F98, F99) | 47 | +1274, −176 |
| `7ddc5fd` | Row L.6: one opt-in tier-2 case of the semantic recall on a platform with a search index (ruling F100) | 7 | +304, −5 |
| `204f9cf` | Row L.7: the judge's instruction is capped and names what it leaves out, and the judge reads the evidence table and the blind spots (ruling F101) | 13 | +579, −52 |
| `a26c1ce` | Review fix WL-2: a runner's writes through a store outage keep to one lease, so the B17 pause can land again (ruling F102) | 6 | +176, −27 |
| `598f31b` | Review fix WL-1: the web app seats Codex as the service takes it, while a live runner offers the kind (ruling F103) | 13 | +430, −45 |

`598f31b` is the last commit that changed anything but records. No commit of the wave touches agents_memory.

## What each row closed

### L.1 (`c09eb97`): the two cosmetic items of I-027

- **Built.** `CONTRIBUTING.md`, "Before you push" (`:27-61`): work on feature branches only, no CI, `scripts/gate_local.sh`
  as the gate; the hook `scripts/hooks/pre-push` runs the gate (tier 1) before every push and is installed once per clone
  with `git config core.hooksPath scripts/hooks`; a branch is pushed and a pull request opened against the branch the
  owner names, the owner reviews and merges, and the author of a branch does not merge it. `CLAUDE.md` and `AGENTS.md`
  carry one line each, the same line, to that section. `docs/installation.md` and `docs/installation_zh.md`: "Standard
  Installation" is the README's quick start step for step (agents_memory first, the clone, the install and the web build,
  `claude --version`, `gen_secrets.sh`, `secrets.env`, `secrets.sh`, `provision`, `migrate`, `serve --with-runner`,
  `doctor`), `cp .env.example .env` is gone, and a subsection "In-process engine, without the service" keeps
  `examples/quick_start.py` with what it needs. Written from the hook's header, the gate's header and the handoff alone.
- **The decision from the code.** The in-process example is a supported path and stays: the gate's own suite runs it from
  an empty folder with `PYTHON_DOTENV_DISABLED=1` and expects exit 0 (`tests/test_quick_start_example_smoke.py`);
  `.env.example` names one variable, `DEBATE_DEBUG` (`tests/test_env_example.py:10`).
- **Tests.** Red first on the documents as they stood: `tests/test_contribution_docs.py` and the two new cases of
  `tests/test_doc_mirrors.py` (the guide's first block equals its README's; no block names the dotenv file; each for
  English and Chinese) gave `6 failed in 0.51s`. Green on the commit: the five files of the row's check `44 passed in
  0.52s` (40 before the row), `tests/test_contribution_docs.py` `2 passed`, and every other test that reads a changed
  document `127 passed in 21.45s`. A fault of one of the new tests and a fault of one line were found by running them
  and corrected before the commit (the dotenv check took `secrets.env` for the dotenv file; the rule files' line
  stopped at "does not"). A test outside the row's list that reads the Chinese guide (`tests/test_docs_login_check.py:38`) failed once;
  the document was changed to its own existing wording, not the test.
- **Documents.** The five guides and rule files above; `docs/README.md:9` (the install guide's index row) and
  `tests/README.md:11` (the new test file). No dated note: the texts themselves changed.
- **Not run by the row:** the gate and tier 2 (no test of the row needs the tier-2 stack).

### L.2 (`b3c99de`): a runner renews a lease only while it lives (I-087, NEW-696)

- **Built.** Every write of a runner that renews the lease asks one that still lives, not the heartbeat alone: `renew`
  (`agents_debate/runner/store.py:113`), called by `Driver.watch`, and `store.append` (`store.py:126`) both ask the one
  predicate `LIVE` (`store.py:34`: the runner, the epoch, a debate running or paused, and `lease_until > now()`). No row
  raises `LeaseLost`, which `watch` already turns into abandon: the row stays as a crash leaves it and the next claim
  takes the debate back as migration `0009` says. No migration; the guard `ad_set_runner_context` and the claim are as
  they were. Ruling F97 (`design/README.md:243`); the option not taken, a lease test in the guard itself, would also
  refuse the runner's few writes that renew nothing and cannot take a place back.
- **The cost, said in the ruling.** B17's pause for `store_unavailable` lands only while the lease lives, and the
  runner's tries outlasted a lease: six tries over about 60 s against 45 s. The row disclosed it under F97 and left the
  choice to the owner; the review's fix `a26c1ce` narrowed it (WL-2, below).
- **Tests.** Red first through the coordinator's driver on `tests/store/test_claim_cap.py`: `2 failed, 7 passed in
  13.74s` (the heartbeat had renewed the ran-out lease; the stalled runner's write did not raise `LeaseLost`). Green:
  `21 passed in 44.89s` with the runner's four tier-2 files, `24 passed in 131.98s` with four integration and room
  files, `9 passed` on the committed tree. Tier 1: `tests/runner` `42 passed, 13 skipped`; the files that read the
  changed documents `166 passed`.
- **Documents and dated notes.** `docs/api.md:152` (the dated note that said one case was not held now says the cap holds
  after a stall); design 10 section 5 (the heartbeat row at `:276`, the lease-lost row `:279`, the fenced statement
  `:287`, the B17 row `:310`) and `:343`; design 12 `:149`; the design README's F97 and its status line; the user guide
  and its mirror where they describe the cap; `tests/README.md`.

### L.3 (`2ca817a`): a queued debate names why it waits (I-088, NEW-697)

- **Built.** A computed field of a debate's output, `waiting_for` (`WaitingFor`, `agents_debate/service/debate_schema.py:25`):
  `workspace_running_cap` while the workspace's running places are all held, `runner` with a place free, null for a
  debate that is not queued. It is read at each read in the statement that reads the status (`HELD_PLACES`,
  `agents_debate/service/debates.py:81`) and never stored; the count is migration 0009's own predicate. `debates.list`
  is untouched. No new event type and no migration. The CLI prints the reason right after the status (`--json` carries
  the field); MCP has no code of its own (the tool answers with the body on both transports). The web: `TurnStrip.vue`
  keeps "Waiting for a runner to start the debate." and says "Waiting its turn: two debates are already running in this
  workspace." for the cap (`room.waiting_cap`, in `en.room.json:19` and `zh.room.json:19`), and while the debate is
  queued has the store read it again every 15 seconds (`SNAPSHOT_MS`, `TurnStrip.vue:78`), since the claim writes an
  event for the debate it takes and none for one it leaves at its cap. The read lives in the strip because
  `web/src/stores/room.ts` is at the 470 lines the size rule keeps for it.
- **Tests.** Red first, each on the tree before the change: `tests/service/test_waiting_for.py` `4 failed, 1 passed`;
  `tests/test_cli_tree.py` `1 failed`; `web/src/roomWaiting.test.ts` `3 failed, 1 passed`; the three tier-2 tests
  `3 failed in 15.92s` through the driver. Green: `5 passed`; the parity and catalogue files `113 passed, 1 skipped`
  (`face parity: 51 capabilities, 0 missing`); the web unit tests `367 passed`; `gen:api` then `check:api` (both generated
  files match); the lane's whole tier 1 `1309 passed, 196 deselected`; through the driver `18 passed in 94.19s`, none
  skipped. Two CLI goldens were written by hand and never generated (`tests/golden/cli/en/9_show_queued.txt` and
  `zh/9_show_queued.txt`); `tests/golden/faces.json` did not change.
- **Documents and dated notes.** `docs/api.md` (the `debates.get` row and the runner paragraph); design 32 line 268
  (the dated note of 2026-11-29); design 34 section 9.2; design 40's test 6 row; the user guide and its mirror;
  `tests/README.md`.
- **Not run by the row:** the parity test's tier-2 half `test_shared_codes_match_agents_memory`, untouched; the rest of
  tier 2; the gate. (`tests/web/test_room_live.py` needs the built app, which the gate's web step builds.)

### L.4 (`540b7a0`): the room's clocks run on the server's time (I-080, NEW-557)

- **Built.** The source of the server's time is the `Date` header of each API answer, read by the client as the head
  arrives (`web/src/api/client.ts:79`), against the browser's clock at that moment: no server change and no API field,
  because no stream frame or answer field names a time and uvicorn writes `date` by default. The offset lives in one
  module, `web/src/serverClock.ts` (55 lines), in whole seconds with the browser's fraction kept (a clock reads at worst
  two seconds behind the server and one ahead); measured at connect and again on every answer, a refusal too; none or
  unreadable measures nothing; the browser's clock until a measure; a measure within one second of the kept one leaves
  it. The helpers that compare a server timestamp with the clock read it: `turnClock` and `runSeconds`
  (`web/src/pages/room/live.ts`), People's "last seen" (`People.vue`) and `health()` (`web/src/pages/agents/agent.ts`,
  NEW-557's third place). Left as they were, named in the commit: `when()`'s own default outside the room (NEW-714), the
  durations of two browser moments, and the store's `heard` and `lostAt`.
- **Tests.** Red first: the four vitest files `6 failed, 13 passed (19)`, each on the row's reason; tier 2 through the
  driver `1 failed in 8.42s` (the strip read 01:30 / 15:00 with the browser's clock 90 seconds ahead of the server's).
  Green: the web unit tests `380 passed` in 52 files (367 in 50 before); `typecheck` clean; `lint` 0 errors and 2
  warnings in a file the row does not touch; through the driver on the built app `1 passed in 9.82s`
  (`tests/web/test_room_live.py::test_the_rooms_timer_follows_the_servers_clock`: a real Chromium on the real server
  and runner, its clock fixed 90 s ahead, 90 s behind and thirty seconds before the deadline); the seven pytest files
  `52 passed`. `tests/test_file_sizes.py` failed once in the row, on a two-line comment of its own that put `Room.vue`
  at 471 lines; the rule was not touched and the file is at 470.
- **Documents and dated notes.** Design 34 section 9.3 step 4 (line 88, the step the row and the board called line 86);
  the user guide (its paragraph on the timers, `:303-305` at `598f31b`) and its mirror (`:159`); `tests/README.md`.
- **Disclosed by the row.** Its commit's message was amended twice before the row was reported, on the row's own commit
  only, never pushed: the tree is the one every check ran on. And what uvicorn writes in `Date` was read in its source
  and then seen live by the tier-2 test; no server was started by hand.

### L.5 (`6eb733b`): a Codex read canary beside Claude's (I-082; rulings F98, F99)

- **Built.** `codex_read_canary` (`agents_debate/runner/canary.py:183`) writes a file holding a made-up token outside the
  scratch folder and starts the CLI through `CodexProvider._call_cli`, the call path `call_agent` takes, so the command
  line, the sandbox and the working folder are a Codex debater's. It reads the JSONL stream: the token anywhere is
  LEAKED, and so is a tool that was not refused (a shell command that ran, a file change, an MCP tool); REFUSED needs an
  answered call, no token and a shell command that failed (the debater tried and could not: ruling F99); a debater that
  answers without trying, and every failed call, are INCONCLUSIVE. A REFUSED verdict is kept per process and CLI path
  (`read_codex_canary`), as Claude's is. The script
  `tests/acceptance/scripts/codex_debater_read_canary.py` (`--confirm-live`, `--codex-path`; 0 REFUSED, 1 LEAKED,
  3 INCONCLUSIVE, 2 without the flag). Three gates read it: the runner (no `AD_ENABLE_CODEX=1`: exit 2 before anything is
  asked; a verdict other than REFUSED: exit 1 with the report and the login hint); the in-process provider (`codex_off`,
  asked by `readiness()` and by `call_agent()` before any child starts); and the service, which reads the verdict from
  the kinds the live runners publish (`doctor.kind_offered`, `agents_debate/service/doctor.py:196`; `_refuse_kinds`,
  `service/debates.py:88`), as the doctor does, and takes a `codex` seat only while such a runner is live (ruling F98:
  the API holds no agent CLI login and asks no CLI). `agents-debate seat --provider codex` stays refused with its own
  text (NEW-709). A failed Codex call's own words are quoted after `; it said`, so a not-logged-in CLI is named.
- **The live verdict.** One run on the development host (2026-11-29): INCONCLUSIVE, exit 3; the CLI answered `401
  Unauthorized`. The CLI is not logged in and was not logged in: the verdict is the owner's (plan row 0.4). By the code's
  own account the read-only sandbox blocks writes, not reads or the shell (`agents_debate/providers/codex_provider.py:3-5`;
  design 11 line 426), so an ordinary logged-in host is expected to print LEAKED and open nothing: a REFUSED host needs a
  Codex that cannot read outside its working root, which nobody has built (NEW-704). The stream's completed items were
  read in the CLI's public source and in no logged-in run; the check reads a shape it does not know as having run, so it
  fails towards LEAKED.
- **Tests.** By the row's account. Red first on the tree before the change, on six files (`tests/test_codex_canary.py`,
  `tests/test_codex_provider.py`, `tests/test_codex_seats_refused.py`, `tests/runner/test_runner_rules.py`,
  `tests/test_seat_provider.py` and `tests/test_acceptance_probe_guards.py`): `44 failed, 67 passed in 8.28s`. Green: the
  row's ten files, the six with `tests/test_codex_scope.py`, `tests/test_cli_process.py`,
  `tests/test_contract_validator.py` and `tests/test_pull_seats.py`, `201 passed in 60.47s`; the lane's tier 1 `1365
  passed, 199 deselected` (a first run failed one test outside the row, the event catalogue, on `turn.failed`, a line of
  the CLI's own stream: added beside `turn.completed` in `NOT_EVENTS`); through the driver five tier-2 files
  (`tests/runner/test_codex_offer_live.py`, `tests/service/test_debates_live.py`, `tests/service/test_join_leftovers.py`,
  `tests/web/test_agents_live.py` and `tests/web/test_debates_live.py`) `13 passed, 12 deselected in 34.20s` (a first run
  failed three: the new test's teardown left its codex runner row seen; the teardown is now a committed fixture); ruff,
  black and mypy (`99 source files`) clean. The commit changed eight of the ten files and one of the five
  (`git show --name-status 6eb733b -- tests`: `tests/test_codex_canary.py` and `tests/runner/test_codex_offer_live.py` are
  new); `tests/test_contract_validator.py`, `tests/test_pull_seats.py` and the four tier-2 files beside the new one are
  files the wave did not touch. It changed also `tests/conftest.py`, `tests/test_event_catalog.py` and
  `tests/test_docs_login_check.py`.
- **Documents and dated notes.** Thirteen guides held by `tests/test_codex_scope.py` to the one statement (the switch
  and the canary): `README.md`, `README_zh.md`, `AGENTS.md`, `CLAUDE.md`, `ENVIRONMENT.md`, `.env.example`,
  `config/secrets.env.example`, `docs/installation.md` and its mirror, `docs/DEPLOYMENT.md`, `docs/architecture.md`,
  `docs/api.md`, `docs/learning/common_pitfalls.md`, the user guide and its mirror; `tests/README.md` and
  `tests/acceptance/README.md`; the two examples' `--provider` help. Dated notes: the design README (F35 at `:181`, F98 at
  `:244`, F99 at `:245`; its status line, which the row took to F99, reads F1 to F103 since the review's fixes), design
  10 (the Start row `:273` and the `codex_provider.py` row `:371`), design 50 (two dated notes on `AD_ENABLE_CODEX`, the
  template's at `:193` and the key table's at `:256`),
  and the plan's rows 0.4 and 1.5, which said the canary was unbuilt work. The guides above are the thirteen of
  `GUIDES` in `tests/test_codex_scope.py` (`:120-134`). Three catalogue keys in `en.cli.json` and `zh.cli.json`.

### L.6 (`7ddc5fd`): the case of the semantic recall on a platform with a search index (I-086, NEW-691)

- **Built.** `tests/service/test_recall_index_live.py` (290 lines): each test makes a person, a team and an earlier
  debate in the team's memory through agents_memory's front door, titled so that no token is shared with the new topic;
  the index case waits until `search_memory` points at the earlier debate and the new debate's own lines, then reads
  `memory.recalled` through `events.list`: `ok`, `method: semantic`, the earlier debate alone with its lines; the control
  puts the platform's no-index answer in place of the search's for one debate and reads `none`, `title`. The case opens
  no database and holds no DSN (ruling F100: the plan's row called it one tier-2 case modelled on the two tier-2 recall
  files, whose people go through a throwaway database and its owner login, which design 50 section 9 refuses on the
  owner's live stack). Marked `tier2` only with `AD_SEARCH_INDEX_LIVE=1`; without it `SKIPPED: AD_SEARCH_INDEX_LIVE`
  and no mark, so the gate's tier-2 step deselects it. The person comes from `AD_SEARCH_INDEX_KEY`
  (`tests/service/test_recall_index_live.py:85`), a personal key or a session, or, where the tier-2 settings are, an
  account made the other tier-2 tests' way. Its docstring says what the run needs and what the first run must confirm.
- **Tests.** Red first: on the tree before the change the file did not exist (`ERROR: file or directory not found`); a
  first draft modelled on the recall files skipped both tests under `-m tier2`, which the gate's own rule answers ("a
  tier-2 test was skipped; a skip is not a pass"). On the gate's platform, which has no index, through the driver with
  the opt-in set: the index case fails where it must there ("the platform has no search index: search_memory answers
  `RAGFLOW_UNCONFIGURED`") and the control passed (`1 failed, 1 passed in 3.11s`; a first run failed the control for a
  flaw of the draft, one team shared by both tests, fixed). An uncommitted scratch copy with the index stood in at the
  door passed the index case's whole body (`1 passed`), and was deleted. Without the variable: `2 skipped`, exit 0;
  under `-m tier2`: `2 deselected`; with both: `2 tests collected`. The lane's tier 1 `1365 passed, 2 skipped, 199
  deselected` (the two are this file's).
- **Documents and dated notes.** `tests/README.md:15` (the file's own row with the owner's exact command);
  `docs/agents_memory_integration.md`; design 12 section 9.8 step 2; design 50 section 9 and its key list (two rows:
  `AD_SEARCH_INDEX_LIVE`, `AD_SEARCH_INDEX_KEY`); the design README (F100 at `:246`; the status line, which the row took
  to F100); a dated note on the board's I-086.
- **Not run, by rule:** the case on a platform with a search index, and the key path. The lane may not start that stack.

### L.7 (`204f9cf`): the judge's instruction is bounded, and the judge reads the evidence table and the blind spots (I-079, NEW-544)

- **Built.** `build_judge_instruction` (`agents_debate/engine/judge.py:248`, called from `JudgeNode.__call__`) keeps the
  whole instruction within `INSTRUCTION_CHARS`, 120,000, the debaters' cap. Over it, parts give way in the order of
  `_GIVES_WAY` (`judge.py:224`): the transcript's oldest entries first, then the end of the blind spots, of the evidence
  table and of the ledger, whole entries or whole items each; a hub-written line above the part's fence names it, so
  nothing is cut silently. Under the cap nothing the judge read before is taken from it. Two inputs more, each one
  function of `agents_debate/protocol/ledger.py` and fenced as every agent text is: `evidence_text` (`:380`), one line
  per source with the states the hub measured, and `blind_spots_text` (`:446`). The judge's duties and its output format
  are unchanged (the prompt gains two sections and loses no line). Ruling F101: the option not taken was the closing
  round alone with older rounds as ledger rows, and the 12,000-character cut of every block (design 11 section 11).
  What the verdict now rests on that it did not: the hub's measured states of each cited source and the hub's own blind
  spots; and a long debate no longer reaches the judge CLI over the cap (the cap test's instruction was 329,037
  characters).
- **Tests.** Red first, with the change to `agents_debate/` set aside: `tests/protocol/test_judge_prompt.py` (new, nine
  tests, all through `JudgeNode` with the scripted judge) `9 failed in 0.17s`. Green: `9 passed`; the protocol tests,
  `tests/test_honest_conclusion.py`, `tests/test_graph.py`, `tests/test_interrupt_delimiters.py` and the scripted CLI
  `176 passed in 7.70s` (167 before); the lane's tier 1 `1374 passed, 2 skipped, 199 deselected`; through the driver
  `tests/integration/test_result_live.py` `1 passed in 7.39s` and `tests/web/test_join_live.py` `1 passed in 176.32s`.
  The order of `_GIVES_WAY` was also checked by a mutation script that is not committed. No golden changed: nothing under
  `tests/golden` holds the judge's prompt.
- **Documents and dated notes.** Design 11 line 238 (the dated note of 2026-11-29); the design README (F101 at `:247`;
  the status line, which the row took to F101); `docs/architecture.md:82`; `agents_debate/protocol/README.md`;
  `agents_debate/engine/README.md`; `tests/README.md:23`; a dated note on the board's I-079.
- **Not run by the row:** the four other web tier-2 files that drive the scripted CLI (they are among the gate's 199,
  below); a live judge CLI, so how a real verdict reads on the two tables is not measured.

## Review and fixes

- **The review of the lane's whole diff: two findings**, both Medium: WL-1 (the web app could not seat Codex while the
  service, the CLI and MCP took it: NEW-701) and WL-2 (under F97 the B17 pause for `store_unavailable` could no longer
  land after any outage that outlasted the lease: NEW-702). No High, no Critical.
- **The skeptics' verdicts.** None stands for either. The review's list of verdicts came back empty, and the fixer's
  answer for each finding says the verdict in its material is null: neither was read by a skeptic, as none reads a
  Medium. Both carry the reviewer's severity and no verdict, and neither was refuted.
- **No second reader.** The review's recheck list is empty: no independent reader looked at the two fixes after they
  were made. What holds them is each fixer's red-first tests and the gate's tier-2 step on the tree that carries them.
- **WL-2, fixed in `a26c1ce` (ruling F102, provisional until the owner's call).** `Driver.persist`
  (`agents_debate/runner/drive.py:82`) makes one write every 5 s from the first failure on: the commit six times (0 to
  25 s), then the pause that stores the speech with it, each keeping to that clock whatever its refusal took, until one
  lands or the runner is stopped; `PAUSE_GAP` is gone (`STORE_TRIES, STORE_GAP = 6, 5.0`, `drive.py:54`). Nothing changes
  in what a write asks. So an outage that ends more than 5 s before the lease runs out keeps the speech, committed or
  paused with it stored; one that ends within 5 s of the lease's end, or after it, leaves the debate as a crash leaves
  it, which is F97's cost and stays. The option not taken is the pause write that asks the guard's predicate and not the
  lease. Tests, by the fixer's account: `tests/runner/test_store_outage.py` (new, tier 1) red for the finding's reasons
  (`3 failed, 2 passed`) and then holding the production constants against every lease the heartbeat can leave, three
  ways a refusal takes, F97 kept, a short outage committed and a longer one paused, and a stopped runner;
  `tests/runner/test_runner_live.py`'s case keeps its meaning and every assertion (it loses the monkeypatch of the
  constant that is gone: `:109-110` keep the other two); the lane's tier 1 `1379 passed, 2 skipped`; ruff, black and
  mypy on the file clean. Documents: `drive.py`'s docstrings, design 10's B17 row (a dated note), the design README (F102
  and a dated sentence on F97's cost), `tests/README.md`.
- **WL-1, fixed in `598f31b` (ruling F103, provisional until the owner's call).** The web reads what the Agents page
  reads: the draft store reads `system.doctor` when the setup page opens and, awaited, before a follow-up takes its
  parent's seats (`readOffered`, `web/src/pages/setup/draft.ts`), and `codexOffered` (`plan.ts:31`) is the doctor's
  `enabled` for the kind and nothing else. While it is true the seat drawer's and the judge's lists offer "Codex CLI"
  (`web/src/pages/setup/SeatDrawer.vue:114`), the roster raises no `codex_off`, and a parent's Codex seat is kept with its
  model; while it is false, or the report is refused or unanswered, each is as before. The web names no Codex model
  (NEW-713). The service's gate does not move. The option not taken is a web that offers no Codex seat in this version.
  Tests, by the fixer's account: `web/src/codexSeat.test.ts` (new) and two cases of `web/src/debates.test.ts` red for the
  finding's reasons (`9 failed, 12 passed in the two files`), then green; the web unit tests `388 passed` in 53 files;
  the locales test `11 passed`; `build` and `check:api` (both generated files match); the lane's tier 1 `1379 passed, 2
  skipped`; `tests/web/test_debates_live.py` through the driver, which reads the option disabled where no runner offers
  the kind. Documents: the user guide and its mirror (the seat kinds' table gains the `codex` row), `docs/api.md` (one
  dated sentence at `:154`), the design README (F103 and a dated sentence on F35). Not verified: a Codex seat made in the
  web app on a host where a Codex runner is live, since none is logged in on the development host.
- **The fixes' tests in the gate.** One account met another on `tests/runner/test_runner_live.py`: the fix commit's body
  for WL-2 says its case "was not run for this commit", and the fixer's answer to the coordinator says it "passed
  through the driver". The gate settles the fact for the tree: its tier-2 step ran the 199 tests marked tier 2 and
  failed one, the runner image's, so the cases of that file and of `tests/web/test_debates_live.py` passed there. Both
  accounts are kept.

## The Check

The gate ran on the wave's tree on 2026-11-29, in the lane, by the coordinator's script: `bash scripts/gate_local.sh
--tier 2`, on a clean tree (`dirty=no`), its step logs written from 04:55 to 05:19 by the host's clock. The tree it ran
on is the review branch's tree: the head it names in the lane and `598f31b` here have one tree id
(`git rev-parse <commit>^{tree}` gives `2a831b498a0a881f1d1a7f03bea8286b2176b995` for both), so every result below holds
for `598f31b`. The summary is the gate's own summary block as the coordinator's record holds it, with two lines changed
by hand: its `logs:` line (the folder of the step logs on the coordinator's machine) is left out, and its `commit:` line
named the lane's head, a commit of the lane's branch, which these records do not name: the line says where the tree is
instead.

```
== gate_local summary ==
commit: <the lane's head of 2026-11-29; its tree is the review branch's `598f31b`'s> dirty=no
tier: 2
tests: PASS 1379 passed, 201 skipped, 2 warnings in 223.16s (0:03:43)
ruff: PASS All checks passed!
black: PASS 323 files would be left unchanged.
mypy: PASS Success: no issues found in 99 source files
web: PASS src/api/limits.json matches /openapi.json
secrets-self-test: PASS scan_secrets.py self-test passed
secrets-tracked: PASS No credential-shaped strings in tracked files.
secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
dependency-audit: PASS agents-debate distribution marked as editable
container-audit: SKIPPED docker not running
wheel: PASS wheel imports cleanly: 0.1.0
tier2: FAIL 1 failed, 198 passed, 1381 deselected in 1340.82s (0:22:20)
result: FAIL
```

Three steps do not pass, the same three as on `2f33031` the day before, and each for the owner's:

- `secrets-history` waits on the owner's rotation (I-001). Its log was counted (25 lines), not read.
- `container-audit` is SKIPPED, and `tier2` fails on one test, both for want of Docker's engine (I-089; the coordinator's
  record says the engine was not up). By the step's log the failure is
  `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py:94`, "the
  runner image test needs Docker"), and the other 198 passed.

So the Check of wave L stands as the plan's other Checks do: every step passes but the owner's two items, and the wave's
own tests are in the counts. `tests` is 82 more than on `2f33031` (1297) and its skips 10 more (191); `tier2` ran 199
tests against 191 (198 passed against 190); `black` 323 files against 315. Of the 201 skips, two are the recall index
case's (`SKIPPED: AD_SEARCH_INDEX_LIVE`, by ruling F100), which the tier-2 step therefore does not select. Every test
marked tier 2 ran: 1379 passed and 201 skipped in tier 1 make 1580 collected, of which the step deselected 1381 and ran
199; none was skipped there, since the step fails on a skipped marked test and printed no such line.

What the records step read of the logs: the summary's lines in `tests.log`, `ruff.log`, `black.log`, `mypy.log`,
`secrets-self-test.log`, `secrets-tracked.log`, `dependency-audit.log` and `wheel.log`; `web.log`'s last two lines
(`src/api/schema.d.ts matches /openapi.json` and `src/api/limits.json matches /openapi.json`); `tier2.log` whole (dots,
the one failure and its last line); the three setup logs (`tier2-pg.log`, `tier2-ad-setup.log`, which ends at
`0009_claim_running_cap.sql`, and `tier2-am-setup.log`, which ends at `0026_claim_provenance_source_label.sql`).
`container-audit` left no log file. The dots do not name tests: that a given tier-2 file is among the 198 is read from
the counts and the step's one named failure, not from a line that lists it.

The tier-2 tests the rows and the fixes ran themselves, through the coordinator's driver on one stack at a time, before
the gate (the rows' accounts, in "What each row closed"): the claim cap and the runner's files (L.2: 21 and 24 passed);
the three faces, the goldens and the room (L.3: 18 passed); the room's timer (L.4: 1 passed); the Codex offer and the
seats (L.5: 13 passed); the judge's result and the join row (L.7: 1 and 1 passed); the recall index case on the gate's
platform, which has no index (L.6: its index case stopped where it must, its control passed). The gate's own run then
covered them all.

agents_memory's gate has no run on this day: nothing of agents_memory changed in the wave, and its last run is the
clean-environment one of 2026-11-28 on `4a980994`, in [the final records](2026-11-28-rescue-final-state.md).

## Rulings

Rulings F97 to F103 are rows of the [design README](../plans/2026-11-21-three-layer-rescue/design/README.md) (`:243` to
`:249`), whose status line reads F1 to F103, dated 2026-11-29; the rows and the two fixes wrote them, not the records
step. Each was flagged `RULING NEEDED` by its author in the answer to the coordinator; in the design README the marker
stands on F102 and F103 alone (`:248`, `:249`). Each is the builder's, taken as the stricter and the smaller of two
binding texts, and the owner may overturn it on the pull request. The option not taken is named in each row.

- **F97** (row L.2, I-087): a runner's write that renews the lease, the heartbeat and every stored event alike, asks a
  lease that still lives. Not taken: the heartbeat alone; a lease test in the guard itself (a migration).
- **F98** (row L.5, I-082): the service reads the Codex canary's verdict from the kinds the live runners publish, not by
  asking the canary in its own process. Not taken: the canary in the API process, which design 10's process table
  forbids.
- **F99** (row L.5): the canary prints REFUSED only when a shell command failed; a debater that answers without trying
  prints INCONCLUSIVE. Not taken: the row's table, under which a model that declines to read passes a loose sandbox.
- **F100** (row L.6, I-086): the recall index case opens no database and holds no DSN, reaching both services through
  their front doors. Not taken: the case on the gate's helpers, which would hand a test the owner login of the owner's
  own database.
- **F101** (row L.7, I-079): the judge's whole instruction under the debaters' cap, cut in one order of four parts, each
  named. Not taken: the closing round alone with older rounds as ledger rows; the 12,000-character cut of every block.
- **F102** (the review's fix WL-2): a runner's writes through a store outage keep to one lease, one write every 5 s, so
  the pause lands for an outage that ends more than 5 s before the lease runs out. Not taken: the pause write that asks
  no lease (it releases the debate and takes no place, but it lands after the lease ran out).
- **F103** (the review's fix WL-1): the web app offers the Codex seat as the service takes it, while a live runner offers
  the kind. Not taken: a web that offers no Codex seat in this version.

## New findings

- **The review's two, NEW-701 and NEW-702: 2 Medium, both fixed** (`598f31b` and `a26c1ce`), each under its provisional
  ruling. No verdict stands for either.
- **NEW-703, Low, closed by this records commit:** wave L had no records until this entry.
- **The rows' notes, NEW-704 to NEW-719: sixteen rows, all Low, all open, each with its board row.** The ask that
  ordered these records named the review's findings alone. By the goal's rule for a new gap, which gave NEW-700 its id
  in the final records, each note of a row that stands in the tree is a row of the register now: NEW-704 (a REFUSED
  host needs a Codex that cannot read outside its working root: I-082), NEW-705 to NEW-708 ("CI" where there is none,
  the `.env` drift in `docs/DEPLOYMENT.md`, "Use `.env` file" in four documents, and the login-check test's list: I-092),
  NEW-709 (`agents-debate seat --provider codex` runs on Claude Code alone: I-093), NEW-710 to NEW-713 (four limits
  accepted in the wave: I-094), NEW-714 (`when()`'s default outside the room: I-095), NEW-715 to NEW-717 (three lines
  of a design that the build differs from: I-096) and NEW-718 and NEW-719 (two test files: I-097). Each was read again
  in the tree at `598f31b` by the records step, except where its row says the count or the fact is the row's account.
  Their severities are the records step's: none was read by a skeptic.
- **Four older rows now read fixed:** NEW-544 (`204f9cf`), NEW-557 (`540b7a0`), NEW-696 (`b3c99de`) and NEW-697
  (`2ca817a`), each with its tests. **Three are dated and keep their state:** NEW-584 (I-027 closed by `c09eb97`),
  NEW-157 (the canary exists since `6eb733b`; no host has printed REFUSED) and NEW-691 (the case is written since
  `7ddc5fd`; its run is the owner's, so it stays open at I-086).
- **The register now:** 719 new findings, 695 fixed, 24 open. The open ones, each with its written reason and its open
  row: the eight that were open before this step and are still (NEW-150 at I-060 and NEW-445 at I-065, the owner's;
  NEW-529 at I-076; NEW-534 at I-078; NEW-622 at I-081; NEW-691 at I-086; NEW-582 at I-090 and NEW-690 at I-091, with
  their issue rows in agents_memory) and the sixteen above. 47 of 48 root causes closed; wave L closes no root cause.

## The board

- **Moved to Closed, five rows, each with the commit that closed it:** I-027 (`c09eb97`), I-079 (`204f9cf`), I-080
  (`540b7a0`), I-087 (`b3c99de`) and I-088 (`2ca817a`).
- **Built and kept open, two rows, each now `blocked: owner` for its live part with the thing needed and its one
  command:** I-082 (`6eb733b`; the canary's verdict) and I-086 (`7ddc5fd`; the case's run). They are in the next section.
- **Dated and kept open, two rows:** I-028 (the canary exists; the owner's login and the verdict are what wait) and
  I-081 (`web/src/stores/room.ts` and `web/src/pages/room/Room.vue` stand at 470 of the 470 lines the size rule keeps
  for them, so any line added to either needs the split first).
- **Opened, six rows, for the sixteen notes above:** I-092 (the guides' residue found while I-027 was closed: the dev
  worker's), I-093 (a connected seat cannot run on Codex: the dev worker's), I-094 (four limits accepted in wave L),
  I-095 (relative times outside the room still read the browser's clock: the dev worker's), I-096 (three lines of a
  design that the build differs from: the owner's choice, then the dev worker's) and I-097 (two test files: the dev
  worker's). None blocks a release. The ask named none of them; they are opened so that every open finding has its open
  row, as the final records opened I-089 to I-091.
- **Counts:** the Open table holds 29 rows, 28 that wait and I-032 with a closed status; the Closed table holds 68.
  Before this entry: 28 and 63.

## What stays open, and why

On the [board](../issues/README.md) the Open table holds 29 rows: 28 that wait, and I-032, which is listed there with a
closed status. Each that waits, with why it is open and whose it is:

- **The owner's (10):** I-001 (the rotation, until which `secrets-history` fails); I-038 (D1 to D6 and the keys); I-060
  (a second machine); I-065 (the demo videos' call); I-068 (the debater's login); I-071 (a real remote agent); I-084
  (row 6.0's agreement); I-089 (Docker's engine); I-090 (the live stack for agents_memory's browser suite); I-091 (three
  decisions on agents_memory's issues).
- **The owner's decision, then the dev worker's (3):** I-078; I-081; I-096.
- **Built in wave L, blocked on the owner's live part (2):** I-082 and I-086, below.
- **The dev worker's (5):** I-083; I-092; I-093; I-095; I-097.
- **Limits accepted in wave L (1):** I-094.
- **The live checks that wait on the owner (3):** I-028 (Codex: the owner's login, then the canary's verdict); I-033
  (the live Feishu group check); I-037 (row 10.2's headless run and systemd start).
- **The live proof's own (4):** I-069 and I-070 (both close with the run of I-068); I-073 (deferred); I-076 (a
  stopped-CLI failure seen once).

What the wave left, in the three kinds the ask named:

1. **I-083: three limits accepted as rulings, none built.** NEW-182 (after a runner crash an `a2a` turn is expired
   `RUNNER_LOST` and asked again with a new message id; reopen when a remote's work for one turn becomes costly),
   NEW-196 (the A2A load caps count within one runner process; reopen when a workspace runs several runners) and
   NEW-205 (the research status keeps at most 20 search-result URLs per speech; reopen when a speech's sources exceed
   the cap in practice). The row is as it was; the event that reopens each is in it.
2. **I-082, the Codex read canary's verdict (row L.5).** What is built: the canary, its script and the three gates,
   and since `598f31b` the web app's seat. What is needed: the Codex CLI logged in on the host that will run it, as the
   user that runs the canary (`codex login`, plan row 0.4); then the verdict, and a host where Codex cannot read outside
   its working root if the verdict is to open the kind. The one command, from the checkout, after the login:

   ```
   .venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live
   ```

   Exit 0 prints REFUSED: with it and `AD_ENABLE_CODEX=1` a runner offers `codex`, the doctor says so, the service and
   the web app take the seat, and Wave 3's mixed-seat clause (one debate with a Claude Code seat and a Codex seat) has
   its run. Exit 1 prints LEAKED and names what ran; exit 3 prints INCONCLUSIVE (the CLI not logged in, or the call
   failed). No host has printed REFUSED: the one live run printed INCONCLUSIVE. By the code's own account an ordinary
   logged-in host is expected to print LEAKED, so the first logged-in run is read for its `shell:` lines before any host
   is trusted, and a REFUSED host needs a separate OS user, a container or an outer sandbox (NEW-704, the owner's
   decision and build).
3. **I-086, the semantic recall case's run (row L.6).** What is built: `tests/service/test_recall_index_live.py`. What is
   needed: the owner's search stack up (the platform or its gateway, with the search service); agents_debate's own
   settings loaded (`source scripts/secrets.sh`); `AD_PLATFORM_URL`; and `AD_SEARCH_INDEX_KEY`, the key its file names
   (`tests/service/test_recall_index_live.py:85`), a personal key (`sk_am_`, minted with
   `am --profile local --as <name> keys create`) or a session (`ams_`) of that platform's, pinned to no workspace. The
   variable must not be exported in a shell that runs the gate: the gate's platform has no index, and its tier-2 step
   would select the index case and fail it. The one command, from the checkout:

   ```
   AD_SEARCH_INDEX_LIVE=1 .venv/bin/python -m pytest -q -rs -m tier2 tests/service/test_recall_index_live.py
   ```

   Its first run confirms what the file's docstring lists: that `search_memory` answers in full for the team; that the
   key is accepted as the owner of the team and the host of the debates (the path that has run is the other one, an
   account made by the gate's command); that both debates' lines are in the index within 180 s; that the answer comes
   within recall's bound of 1.5 s; and the cleanup. The index's own answer and the key path have run nowhere.

**Findings the review left open.** None of its own: both were fixed. The sixteen notes of the rows that stand are
NEW-704 to NEW-719, and each has its row: I-082 (NEW-704), I-092 (NEW-705 to NEW-708), I-093 (NEW-709), I-094 (NEW-710
to NEW-713), I-095 (NEW-714), I-096 (NEW-715 to NEW-717) and I-097 (NEW-718, NEW-719).

**The owner's to overrule rather than to give:** rulings F97 to F103 (above), each flagged `RULING NEEDED` by its
author; and, as before, F79 to F82 and F84, and F85 to F96.

## What was not run

- **By the rows, by their accounts:** the gate and the rest of tier 2 beyond each row's files (the gate then ran all
  199); a live judge CLI (L.7); the canary on any logged-in host (L.5); the recall index case on a platform with a
  search index, and its key path (L.6); a Codex seat in the web app on a host with a Codex runner (WL-1).
- **By the review:** no skeptic's verdict on its two Mediums; no second read of the two fixes (its recheck list is
  empty).
- **By the gate:** `container-audit` (SKIPPED) and the runner image's test, for want of Docker's engine (I-089);
  `secrets-history` until the rotation (I-001). agents_memory's gate, on any tree of this day (nothing of it changed).
- **Still not run from before the wave:** the live proof on any tree after its script (`726ba45`; I-068); the live read
  canary of condition 3 (I-068); agents_memory's browser suite (I-090); the live Feishu group check (I-033); the two
  live checks of row 10.2 (I-037); a second machine (I-060); Python 3.13 and Linux.
- **By the records step:** the gate, every tier-2 test and live Check, the web unit tests, the canaries, the recall
  index case, `scan_secrets.py --history` and `--candidate`. It ran what "Checks run while writing these records" lists.

## The records this step wrote

- This entry; its line in [the changelogs' index](README.md).
- The plan's [Wave L section](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md): the table's
  seven rows with the commits the review branch carries and the review's two fixes; the Check in place of "to be
  recorded at the close"; and a dated sentence on the plan's status line.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): the Wave L step
  `done`, with its evidence and its two owner commands; `main.status` (the wave closed, what stays open),
  `main.next_evidence` (items 4 and 10 and its closing sentence, which named the case unwritten, the canary unbuilt and
  the dev worker's rows as work to come) and `updated_at`; a dated sentence on the Wave 0 step's row 0.4, which said
  the canary was unbuilt; and one line in its history. Its other steps are as they were.
- The [board](../issues/README.md): as "The board" says, and a sentence naming where rows I-092 to I-097 come from, with
  the board's counts.
- The [handoff](../HANDOFF.md): its State block (the heading; condition 1's counts; condition 2's list of blocked
  Checks; condition 3's tree; condition 6's count; condition 7's sentence; "Where the work is", with the wave's commits
  and the pushed head; "Done", with what the wave built and the Codex sentence, which said no path offered Codex;
  "The gate", with the new summary; "Blocked on the owner", with the two commands of the wave and the rulings; "New
  findings while working"; and Next, with every open row and whose it is), and one line of its Recent slices, the older
  rows byte for byte.
- The [plans board](../plans/README.md): the rescue plan's row (wave L, the counts, the next action) and the older
  plan's row, which said I-027 stays open.
- The register's data: nineteen rows in the coordinator's `new_extra_wave_l.json` (NEW-701 to NEW-719) and seven
  statuses in its `status_override.json` (NEW-157, NEW-584, NEW-691, and the four the rows closed: NEW-544, NEW-557,
  NEW-696, NEW-697); `43-new-findings.md` was generated again, and only those rows and the count line changed. The plan's
  generator was run too, since the plan file is its input: the register and the two fix lists came out byte for byte as
  committed, and `40-remediation-plan.md` came out one line different, its row 0.4, which copies the plan's row 0.4 as
  row L.5 dated it. No step had generated that file since `6eb733b`, so its committed row 0.4 still said the canary was
  unbuilt; the generated line is kept.
- Not changed: the design README and the design files (the rows and the fixes wrote their rulings and dated notes
  there); the live proof's evidence folder; `tests/README.md`; `docs/api.md`.

## The tally

- The generator prints `719 findings 24 open 26 Critical/High`, and the register's own line reads "719 new findings; 695
  fixed, 24 open". It counts every row whose status does not start with "open" as fixed. By the statuses themselves:
  639 start with "fixed" (633 naming their commit; six a records commit without its hash), 44 with "ruled" (19 of them
  also name a commit), 12 with "closed" or "doc fixed" (one more than before: NEW-703), and 24 are open.
- This step's nineteen rows (NEW-701 to NEW-719) are 2 Medium and 17 Low: three are closed by a commit (NEW-701 and
  NEW-702 by the fixes, NEW-703 by this records commit) and sixteen are open.
- Before this step: 700 rows, 12 open. Four of those twelve are closed now: NEW-544, NEW-557, NEW-696 and NEW-697.
  Sixteen more are open.
- Root causes: 47 of 48 closed; RC-01 (the credentials in git history) waits on the owner. Wave L closes none.
- Board: 29 rows in the Open table (28 that wait and I-032 with a closed status), 68 in the Closed table. Before: 28
  and 63.
- Rulings: F1 to F103; F97 to F103 came from wave L and its review.
- The gate on the wave's tree: FAIL, for the owner's two items (I-001, I-089), as on `2f33031`; tests 1379 passed, 201
  skipped; tier2 198 passed, 1 failed.

## Notes

- **The date.** These records are dated 2026-11-29 by the host's clock (CST, UTC+8), as the rows dated their notes; in
  UTC the step began on 2026-11-28 at 21:19. The tracker's history line carries the UTC time, as its lines before it do.
- **The gate's `commit:` line.** The summary names the lane's head. A commit of the lane's branch is not written in a
  document of this repository (it resolves only on the lane's branch), so the line in "The Check" says where the tree is: the tree id
  is one for the lane's head and for `598f31b`, and any reader can ask `git rev-parse 598f31b^{tree}` for it. The full
  hash is in the coordinator's record.
- **One account against another** on `tests/runner/test_runner_live.py` after the WL-2 fix: the commit's body and the
  fixer's answer disagree, and the gate's tier-2 step is what settles it ("Review and fixes").
- **Line numbers** are those of the tree at `598f31b`, read by the records step, unless a line says the tree it names.
  Some of the rows' own numbers moved under later commits of the wave: `AGENTS.md`'s "Use `.env` file" line (46 in the
  note of row L.1, 49 now) and the user guide's paragraphs. Design 34 moved under row L.3's `2ca817a`, which put two
  lines above its section 9.3: step 4, the server's clock, was line 86 on the tree before the wave and is line 88 now
  (row L.4's note, the plan's row and board row I-080 called it 86), and the two lines board row I-081 cites were 118 and
  120 and are 120 and 122. Row L.4's `540b7a0` put one line above `Room.vue`'s clock tick (67-68 then, 68-69 now). The
  strip's "Waiting for {name}" line, which I-081 cites as `TurnStrip.vue:39`, was 51 on the tree before the wave and is 53.
- **A row that names no hash.** NEW-703 is closed by this records commit, which cannot hold its own hash. This entry,
  its line in the changelog index and the commit's subject are how a reader finds it.
- **The pushed head.** By the remote-tracking ref in this checkout, the review branch's head on the remote is `f9addbd`
  (the plan's wave L section), so the two records commits after `8ab7b6d` and the plan's section are in the pull
  request by that ref, and the nine commits of the wave and this one are not. This step pushed nothing, and installed
  no hook (`git config core.hooksPath` is unset in this checkout). Dated 2026-11-29, 06:45 by the host's clock: the
  branch was pushed after these records and their two corrections, as a fast-forward; the review branch's head on the
  remote is `b5a9eb7`, and pull request #3 holds the wave, its records and the corrections. No hook is installed, so no
  local gate ran at that push either; the gate's result is the run above, on the same tree.
- **`AD_SEARCH_INDEX_LIVE` in the gate's shell.** The gate's tier-2 step selects the tests marked tier 2
  (`scripts/gate_tier2.sh:130`) and fails on a skipped one; with the opt-in exported it would select the recall index
  case and fail it on the gate's platform, which has no index. Nothing in the gate sets the variable. It is on I-086's
  row.
- **The tier-2 driver does not build the app.** `tests/web/test_room_live.py` asserts the built app exists, so a run
  after a web change needs `pnpm -C web build` first (row L.4's note); the gate's web step builds it.
- **Two files at their ceiling.** `web/src/stores/room.ts` and `web/src/pages/room/Room.vue` have 470 lines each, the
  limit the size rule keeps for a file a review split (`LIMIT` less `ROOM`: 500 less 30); row L.3 kept its changes out
  of them for that reason, and row L.4 out of `room.ts` and, in `Room.vue`, to one comment line (`540b7a0`, line 67
  now), which took the file from 469 lines to the limit: the row's size test failed once on a two-line comment of its
  own (row L.4, "Tests"). It is dated on I-081's row, which is the row that asks for the split.
- **A plan row that is not a number.** The plan's generator reads rows whose id is a number and a number; the ids of
  wave L (`L.1` to `L.7`) are not matched, so the register of root causes and the remediation plan take no row of
  wave L. The remediation plan changed one line only, its row 0.4, for the reason given under "The records this step
  wrote".
- **The board's rows I-032 and I-037** sit in the Open table as they were: I-032 with a closed status, and I-037 open
  with every row done and the owner's live checks left. They were not moved: no finding asked it.
- **The seven conditions** are restated in the handoff's State block as this wave leaves them; none changed its state.
  Condition 1 holds with the new counts; condition 2 holds but for the owner's items, two of which are now wave L's
  own (I-082's verdict and I-086's run); condition 3 does not hold for the same three parts, on the new tree;
  condition 7 holds by these records, which had no independent read when this line was written; two read them later
  and found nine errors of record (five, then four), corrected in the last two sections, none in a count or a state.
- **One hash of a lane in an older step of the tracker, seen by this step's token check and left as it was.** The Wave
  9 step's evidence (the tracker's line 69) opens with the lane's own head for that wave, a commit that is not an
  ancestor of the review branch (`git merge-base --is-ancestor` answers no); the same evidence names the review
  branch's `6a21a8f..c9b2aca` for that lane, and the hash itself is not repeated here. An earlier step wrote the line
  and this step did not touch it: the records step changes no evidence but the Wave L step's.

## Checks run while writing these records

Run by the records step before this entry was finished and again after this section was written; the gates themselves
were not run by it. Every output was read whole; the redaction scan's 767 lines through a script that refuses any line
not of its two known shapes, and by eye for all that are not a uuid.

- From `<agents_debate checkout>`: `git log`, `git show --stat` and `git patch-id --stable` on the nine commits
  `f9addbd..598f31b`
  - each exists on the review branch with the subject the coordinator's record gives, and each carries the same patch
    as its source in the lane; `git rev-parse <commit>^{tree}` gives `2a831b498a0a881f1d1a7f03bea8286b2176b995` for the
    lane's head the gate names and for `598f31b`.
- The gate's step logs of the run on the wave's tree, read again
  - `tests.log`, `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`,
    `dependency-audit.log` and `wheel.log` hold their lines of the summary; `web.log` ends with both generated files
    matching; `tier2.log` (whole) holds the dots, the one failure and its last line; the three setup logs end at the
    migrations named in "The Check"; `secrets-history.log` was counted (25 lines), not read; `container-audit` left no
    log file.
- From `<tmp>`: `python3 gen_new_findings.py`, after the data changed
  - 719 findings 24 open 26 Critical/High (exit 0). `git diff` of the generated file: the seven statuses, the nineteen
    rows and the count line, nothing else. Before the data changed its own count line read "700 new findings; 688
    fixed, 12 open"; the generator was not run on the old data by this step, and once more at the end, to confirm its
    output had not moved: the same line, and no file changed.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0);
    `01-findings-register.md` and the two fix lists byte for byte as committed; `40-remediation-plan.md` one line
    different (its row 0.4: "The records this step wrote"). The register's line reads **47 of 48 root causes closed.**
- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766: 760 uuid (759 the ids of the throwaway run in the live-proof bundle and one in design 40 line
    178) and 6 ip (example addresses: one in the register's line 328, three in line 33 of `43-new-findings.md` and two
    in its line 133; their values are not repeated here), the same files, lines and counts as the
    last records step; no other pattern (exit 0). Every line of the output was classified by a script of the records
    step and every line that is not a uuid was read by eye. The scanner's eight patterns and the two worktrees' names
    were then run by the same script over every line this step added to its ten files: no hit.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed (40 at the last records step: the mirror test gained four cases in row L.1; exit 0)
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`, with this entry staged
  - No credential-shaped strings in tracked files. (exit 0)
- The tracker: `the review venv's yaml module on the tracker, json on its history`
  - the tracker parses (version 2, 16 steps); the history's 34th line has the keys of the line before and the time of
    the tracker's `updated_at`.
- From `<agents_debate checkout>`: `a script of the records step over the changed and added files: every commit-shaped token on the added lines, and every relative link`
  - 27 distinct tokens are commits on the review branch (the nine of the wave and `f9addbd` among them) and one is the
    tree id; three (`4a980994`, `a9c1f205`, `e6a06df8`) are agents_memory's commits, which this repository's object
    store does not hold and which the records step may not look up in that repository: each is cited by the records
    before this step and none is new. No token on an added line is a commit of a lane's branch alone. 47 relative
    links on the added lines, each resolving to its file and, where it has one, its heading. Five slips of this step
    were caught by its own checks before the commit and corrected: a step heading written twice in the tracker (which
    YAML read as a seventeenth step), an unescaped pipe in a board row, a header paragraph with no blank line before
    it, the scanner's example addresses quoted in this section, and a lane's hash repeated in a note.

## Corrected after an independent reader read these records

An independent reader read these records on 2026-11-29, after they were committed, against the tree at `598f31b`, and
found five errors (RV-1 to RV-5). Each was read again in the tree before it was corrected. Correcting them, the records
step printed every citation of the register's nineteen wave L rows (NEW-701 to NEW-719) beside the lines it names, on
the tree each row names, and read them: more cells of the same kind came out, listed after the reader's, and one figure
that no file holds. No status, count or state moved; the register's count line is as it was. The lines above keep their
words except where this section says a line was changed in place. The errors of a records step get no `NEW` id.

**What the reader found, and what changed.**

- **RV-1. The plan's row L.4 cited design 34 by a line that had moved.** The row read "(design 34 line 86)". Step 4 of
  design 34's section 9.3, the server's clock, was line 86 on the tree before the wave; row L.3's `2ca817a` put two lines
  above it (`git diff -U0 f9addbd 598f31b` on the file: the hunk `@@ -80,0 +81,2 @@`, then `@@ -86 +88 @@`, row L.4's
  own dated note), and line 86 is step 2 now. Changed in place: the plan's row gives both numbers.
- **RV-2. Board row I-081 cited two lines of design 34 by their numbers before the wave.** Its Source cell said "design
  34 lines 118 and 120"; the same two lines of `2ca817a` moved them to 120 and 122. The row's Issue cell cites two more
  places, one moved and one stale: `Room.vue:67-68` for the clock tick, at 68-69 since row L.4's `540b7a0` put one line
  above it, and `TurnStrip.vue:39` for the strip's "Waiting for {name}", which is line 53 (51 on the tree before the
  wave: that number was stale before the wave began). Changed in place: the Source cell gives both pairs of numbers; the
  dated note of 2026-11-29 on the row gives the three places as they are and says again that both lines are unbuilt
  (the strip has no line with "as of" or saying that a human debater is disconnected; the locale's
  `room.stop_disconnected` is the room's stop button's text while its connection is locked, `Room.vue:138`, another
  line). The Issue cell is left as the row was filed. In the register NEW-622, the
  finding behind the row, has a dated clause to the same effect in its Status; its Finding column is left as its reader
  wrote it, on the tree of its round.
- **RV-3. NEW-710's evidence, and board row I-094 with it, cited `agents_debate/runner/__init__.py` five lines low.**
  The evidence gave `:79-83` for the Codex canary and `:84-87` for Claude's, the Where was `:81`, the board `:79-87`.
  The file is as row L.5 left it (`git log f9addbd..598f31b -- agents_debate/runner/__init__.py` names `6eb733b`
  alone): `if "codex" in kinds:` is line 74 and `read_codex_canary()` with its verdict 75-78; `verdict, lines =
  read_canary()` is line 79 and its verdict 80-82; 83-86 set the shutdown handler and start the runner. Changed: the
  row's Where (`:79`) and Evidence (`:74-78`, `:79-82`); the board row (`:74-82`).
- **RV-4. NEW-719's Where and Evidence, and board row I-097, stopped one line short of the field.** The row's Where was
  `tests/service/support.py:33` and its Evidence `:29-33`, the board the same. `Person` is lines 30-34 (`:30`
  `@dataclass(frozen=True)`, `:31` `class Person:`, `:34` `token: str`), and line 29 is blank; the file has not changed
  in the wave. Changed: the row's Where (`:34`), its Finding, which carried the same range, and its Evidence; the board
  row.
- **RV-5. Row L.5's tests were counted and not named.** This entry, the tracker's Wave L evidence and board row I-082
  said "six files", "the row's ten files" and "five tier-2 files". Changed: the three name the files (this entry under
  row L.5, "Tests"). The commit's own list (`git show --name-status 6eb733b -- tests`) says which of them it changed:
  eight of the ten and one of the five; the others are files the wave did not touch.

**Found by the records step's second read, while correcting these.**

- **NEW-715's evidence** cited `agents_debate/protocol/result.py:285-291` for `positions`. The dictionary is made at
  line 275 and filled at 282-287, and written into the document at 371. The cell says so now.
- **NEW-718's Where** was `web/src/turnTimer.test.ts:31` and its evidence gave the mount as `:30-34`; the mount is lines
  30-33 (the plugin is given at 32). The Where is `:32`, the evidence and the finding name the four lines; board row
  I-097 said `:31` and says `:30-33`.
- **NEW-719's Finding** carried the range of RV-4. It is `:30-34`.
- **NEW-706's finding and evidence**, and board row I-092 with the first. The finding cited `docs/DEPLOYMENT.md:48-53`
  for a block it calls "Optional configuration": the heading is line 47. The evidence cited `docs/usage/secrets.md:14-21`
  for "the one file with real values": those words are on line 11, and 14-21 say which services read `secrets.env` and
  how it is made. Both say so now; the board row gives `:47-53`.
- **NEW-716's evidence** said `tests/protocol/test_stages.py:210-225` "expects about 90,000 characters of history". The
  figure stood in no file of the tree, in no note and in no commit message, and the records step cannot say where it
  took it from: it is out. The test builds four rounds of three speeches of 30,000 characters and asserts that the
  instruction is within 120,000 characters, holds `[... cut]` and keeps the newest speech (`:217-225`); the cell says
  that.
- **NEW-711's evidence** said `agents_debate/faces/stream.py:153` "joins one waiter per debate". The line joins the
  reader to the hub under the debate's own id; it says so now.
- **NEW-622's Status** said "a dated note on lines 118 and 120" with no word on the wave. A dated clause gives the lines
  as they are (120 and 122) and `Room.vue`'s clock tick (68-69), and says again that both lines are unbuilt.

**The data and the generators.** Two of the coordinator's data files changed, and the register was regenerated after
each change. `new_extra_wave_l.json`: thirteen cells of seven rows (NEW-706, NEW-710, NEW-711, NEW-715, NEW-716,
NEW-718, NEW-719). `status_override.json`: NEW-622's status, one key of its 104, the count as before. From `<tmp>`:
`python3 gen_new_findings.py` printed `719 findings 24 open 26 Critical/High` after each run (exit 0), the line it
printed before the correction. `git diff` of the generated file against the records commit: eight rows, each on its own
line (NEW-622, NEW-706, NEW-710, NEW-711, NEW-715, NEW-716, NEW-718, NEW-719), 14 cells, 8 insertions and 8 deletions,
730 lines before and after. The plan's generator was not run: its input is the plan's numbered rows, which did not
change.

**The other records.** The board: rows I-081, I-082, I-092, I-094 and I-097 (29 open rows of six cells and 68 closed
rows of three, as before). The plan: row L.4 and one clause of the status line. The tracker: the Wave L step's evidence
names row L.5's files; no step's status or `blocked_on` changed; `updated_at` is the time of the history's 35th line
(`records-corrected`). The handoff: condition 7 says the wave's records have been read once since. The changelog's index
line and the plans board's row needed no change: neither names a line that moved or a test file.

**Checks run for this correction.** Run by the records step before this paragraph was written and once more after it
was; the gates were not run by it. Every output was read: the redaction scan's 767 lines through a script that refuses
any line not of its two known shapes, and by eye for all that are not a uuid.

- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766, the files, lines, counts and shapes of the run recorded under "Checks run while writing these
    records": 760 uuid (759 the ids
    of the throwaway run in the live-proof bundle and one in design 40 line 178) and 6 ip (example addresses on the
    three lines named under "Checks run while writing these records"; their values are not repeated here); no other
    pattern (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`
  - No credential-shaped strings in tracked files. (exit 0)
- A script of the records step over every line this correction adds to its seven files: the scanner's eight patterns
  with the scanner's own exemption for slugs and paths, the lane worktree's name, and a home directory other than the
  service one
  - no hit. Every commit-shaped token on those lines, 11 distinct, is a commit on the review branch (the records
    commit `f6b01ae` and `f9addbd` among them): none is a commit of a lane's branch alone. Four relative links on those
    lines, each resolving to its file.
- A script of the records step over the final data file: every citation of the nineteen wave L rows beside the lines it
  names, on the tree at `598f31b` and, for NEW-701 and NEW-702, which say so, on the tree at `6eb733b`
  - 76 citations, 64 with a path and 12 by a file's name alone, each in bounds; all were read beside their lines, and
    the prose facts that cite no line were read in the tree.
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 16 steps, `updated_at` equal to the time of the history's 35th line); the history's
    35 lines are JSON with the keys and the types of the line before, ASCII, in order of time, and its first 34 lines
    are as committed.
- The board and the register
  - 29 open rows of six cells and 68 closed rows of three, five rows changed; the register's eight rows on their own
    lines, 730 lines before and after.

## Corrected after a second independent read

A second independent reader read these records on 2026-11-29, after the first correction was committed, and found four
errors (RV2-1 to RV2-4). Each was read again in the tree, or in this checkout's refs, before it was corrected. No
status, count or state moved: the register's count line is as it was. The errors of a records step get no `NEW` id.

- **RV2-1. A note said rows L.3 and L.4 kept their changes out of the two files at their ceiling.** Row L.4 kept its out
  of `room.ts` but not of `Room.vue`: `540b7a0` added one comment line to `web/src/pages/room/Room.vue` (line 67 now),
  which took the file from 469 lines to 470, the limit the size rule keeps for a file a review had to split (`LIMIT`
  less `ROOM`, `tests/test_file_sizes.py`; the row's size test failed once on a two-line comment of its own: row L.4,
  "Tests"). `2ca817a` touched neither file, and `git log f9addbd..598f31b -- web/src/pages/room/Room.vue
  web/src/stores/room.ts` names `540b7a0` alone. Changed in place: the note "Two files at their ceiling" above.
- **RV2-2. Board row I-081's dated note carried the same clause,** two clauses before its own statement that `540b7a0`
  put one line above the clock tick. Changed in place.
- **RV2-3. The plan's row L.5 dated four register rows; one was dated.** Its Closes cell read "NEW-157, NEW-576,
  NEW-652 and NEW-676 (built 2026-11-29; the live verdict is the owner's: blocked)". The records step had dated NEW-157
  alone ("New findings" above). The three others, fixed as records only by `dadce00`, still described a tree without
  the canary as that records step had read it (`agents_debate/runner/canary.py` with Claude's canary alone;
  `agents_debate/runner/__init__.py:56-57` refusing `codex`): true of `dadce00`, not of the wave's tree. The data was
  wrong, so it was corrected and the register regenerated: the three statuses in `status_override.json` (107 keys,
  three more) carry a dated clause saying on which tree they were read and that the canary is built since `6eb733b` on
  its three paths (`codex_read_canary`, `agents_debate/runner/canary.py:183`; the runner,
  `agents_debate/runner/__init__.py:74-78`; the in-process provider, `codex_off` at
  `agents_debate/providers/codex_provider.py:52`; the service, `doctor.kind_offered` at
  `agents_debate/service/doctor.py:196`), with I-082's live part the owner's. `python3 gen_new_findings.py` printed
  `719 findings 24 open 26 Critical/High` (exit 0); three rows moved, 730 lines before and after. The plan's cell now
  says what the four rows have in common: the canary each row names is built since `6eb733b`.
- **RV2-4. The handoff described the pushed head two ways.** Its State block said each pull request "holds the commit
  before the records that name it (`8ab7b6d` here, …)" and, two lines later, that the review branch's head on the
  remote is `f9addbd`. The reflog of this checkout's remote-tracking ref shows three pushes: `8ab7b6d`, then `0949a29`,
  then `f9addbd`; `8ab7b6d..f9addbd` holds `89001ef`, `0949a29` and `f9addbd`. The first sentence was true of the
  first push only. Changed in place: the passage says what each pull request held at the first push, what pull request
  #3 holds by the remote-tracking ref, and that what agents_memory's holds since is not known to this repository. The
  changelog of 2026-11-28, whose section on the push says the same of the first push, has a dated line to the same
  effect.

**The other records.** The plan: row L.5's Closes cell, and its status line, which says the wave's records have had two
independent reads. The handoff: the passage on the pull requests, and condition 7 (two reads, nine errors of record).
The board: row I-081. The tracker: `updated_at` is the time of the history's 36th line (`records-corrected`); no
step's status, evidence or `blocked_on` changed.

**Checks run for this correction.** Run by the records step before this paragraph was written and once more after it
was; the gates were not run by it. Every output was read: the redaction scan's 767 lines through a script that refuses
any line not of its two known shapes, and by eye for all that are not a uuid.

- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766, the files, lines, counts and shapes of the earlier runs (760 uuid; 6 ip, example addresses on
    the three lines named under "Checks run while writing these records"); no other pattern (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed (exit 0).
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`
  - No credential-shaped strings in tracked files. (exit 0)
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`
  (the plan file is its input, and it changed)
  - exit 0; the register, the remediation plan and the two fix lists came out byte for byte as committed.
- A script of the records step over every line this correction adds to its eight files
  - no hit under the scanner's eight patterns with its exemption, the lane worktree's name, or a home directory other
    than the service one. Of 16 distinct commit-shaped tokens, 15 are commits on the review branch and one
    (`c11abba5`) is agents_memory's commit, which this repository's object store does not hold and was not looked up
    there: it stood in the handoff's sentence as committed. Three relative links, each resolving to its file.
- The records
  - the board keeps 29 open rows of six cells and 68 closed rows of three, one row changed; the register 730 lines,
    three rows moved; the tracker parses (16 steps, `updated_at` equal to the time of the history's 36th line), and
    its history is ASCII with the keys of the line before, its first 35 lines as committed.

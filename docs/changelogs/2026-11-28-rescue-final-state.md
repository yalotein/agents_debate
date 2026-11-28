# 2026-11-28 · Final records of the three-layer rescue: the seven conditions, every owner item with its command, the clean-environment gates, and the final review's remainder

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-692 to NEW-700: nine rows; two open, NEW-696 and NEW-697).
Evidence: the tables and lists below, the [register](../review/2026-11-21-three-layer-review/01-findings-register.md), the
[tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml), the two gates' summaries and
their step logs, the [board](../issues/README.md) and the [live proof's evidence](../review/2026-11-21-three-layer-review/live-proof/README.md).

## What this entry is

The last records of the rescue, and the answer to goal condition 7: the documents a reader opens first say what the
final state is. They were written on 2026-11-28 on `2f33031` (agents_debate, `review/2026-11-21-three-layer-review`)
and `4a980994` (agents_memory, `rescue/2026-11-21-memory-hardening`). They record three things the records of
2026-11-27 (`3cb49f0`) could not: what was closed after the final whole-system review (its remainder), both gates as a
clean environment ran them on the final trees, and, condition by condition, where the goal stands and what waits on the
owner. The records step ran no gate, no tier-2 test and no live check; what it ran itself is in "Checks run while
writing these records", and what its two corrections ran in the two sections after it. Every commit named here is the
one its review branch carries.

## The remainder: what was closed after the final review, before these records

An independent reader read the two commits that closed I-077 and I-085 and agents_memory's commit for NEW-689; its
three findings (REM-1 to REM-3) and two chance failures the clean-environment gate found on 2026-11-28 are rows of the
register now. Their severities carry no skeptic's verdict: none reads a Medium or a Low. "By the commit's account"
marks a check this step did not run and did not see in a log.

| ID | Severity, or the board's priority | What it was | Closed by, or open at | Tests |
|---|---|---|---|---|
| I-077 | P2 | Two debates running at once per workspace was not enforced: ten queued was, at a start and at a resume back to the queue, and the claim counted nothing per workspace | `9c8d012`: migration `0009_claim_running_cap.sql` defines `ad_claim_debate` again with the cap (a queued debate of a workspace is taken only while fewer than two of its debates are held by live runners, running or paused until the pause lands; a lease that ran out holds no place; the count is taken under one advisory lock every claim holds for its whole call), with a rollback twin; `RUNNING_LIMIT = 2` beside `QUEUE_LIMIT = 10` in `agents_debate/service/control.py`; `docs/api.md`, design 10 line 342, design 12 line 149, the user guide and its mirror. Closes NEW-530, NEW-545. Not held after a stall: NEW-696 at I-087 | `tests/store/test_claim_cap.py` (tier 2: six tests at `9c8d012`, seven since `5ff14df`), `tests/store/test_rls_catalog.py`, `tests/test_shared_limits.py` |
| I-085 | P3 | The turn timer announced its two marks alone: nothing was said when a turn ended and there was no "TIME" label over the limit | `b3e2b38`: `web/src/pages/room/TurnStrip.vue` announces the end of the turn once and reads "Time" over the limit (`room.time_up`, `room.time_up_label`, in `en.room.json` and `zh.room.json`); design 34 lines 31 and 162; the user guide and its mirror. Closes NEW-688 | three in `web/src/turnTimer.test.ts` (5 before, 8 since) |
| NEW-689 | Low | A finding, a ruled-out line or a provenance row replayed under the key of a purged record might be written again | `4a319deb` and `4c41b4b7` in agents_memory: not a defect of the product. By `4a319deb`'s account, traced on a real Postgres 16 through the real functions: no replay reaches the three statements and no row comes back (the purge keeps the event, so a replay is not a create; as deployed the replay is refused before the store). No product code changed; `4c41b4b7` is the records commit, and the issue is resolved | `agents_memory/memory/test_replay_after_purge.py`, three Postgres tests |
| NEW-692 | Medium | REM-1: no test held the claim's single lock; a lock per workspace could come back and no test would fail | `5ff14df` (tests only) | `tests/store/test_claim_cap.py`: `test_two_claims_at_once_cannot_both_find_the_last_place` seeds a second workspace, and `test_two_claims_over_two_capped_workspaces_cannot_deadlock` |
| NEW-693 | Medium | REM-2: the departed-holder tests read the seat's turn with no ORDER BY | `5ff14df` (tests only) | `tests/integration/test_departed_holders.py`: both reads ordered by `t.round, t.attempt`, both polls `>= 1` |
| NEW-694 | Low | REM-3: agents_memory's provenance replay test did not pin the quote's `INSERT INTO agents_memory.claim_content` | `1c74a5bf` in agents_memory (tests only) | `agents_memory/memory/test_replay_after_purge.py`: the provenance test, and `claim_content` in `TABLES` |
| NEW-695 | Low | The remainder had no records: no document named `9c8d012`, `b3e2b38`, `5ff14df` or `2f33031`, and none in agents_memory named `1c74a5bf` or `4a980994` | this records commit (a commit cannot name its own hash) | records only |
| NEW-696 | Low | A runner renews a lease that ran out with no check, so after a stall a workspace can run more than two debates | **open:** I-087 | none; read on `2f33031`, not run |
| NEW-697 | Low | The room says "Waiting for a runner to start the debate." for a debate that waits at the cap | **open:** I-088 | none; read on `2f33031`, not run |
| NEW-698 | Low | agents_memory's parity test searched the whole response, the random request id included, for a rejected value, and failed by chance | `4a980994` in agents_memory (tests only) | `tests/test_surface_parity.py`: `_without_request_id` (line 148) and the assertion (line 174) |
| NEW-699 | Low | agents_debate's browser tests read the painted text of a message, which can be empty in the frame it lands in | `2f33031` (tests only, no call site) | `tests/web/test_room_live.py` line 65, `tests/web/join_support.py` line 268 |
| NEW-700 | Low | Design 10's migration table names `0004_memory.sql`, which the tree has no file of, and a `debates.memory` column the tree has not | this records commit: dated notes on design 10 line 192 and design 12 line 469 | records only; read on `2f33031`, not run |

NEW-696 and NEW-697 were read by the records step, which confirmed both from the code before it wrote them down:
the renew at `agents_debate/runner/drive.py:148-153` runs behind `ad_set_runner_context`
(`agents_debate/migrations/0002_run.sql:342-358`), which asks the runner id, the epoch and the status and not
`lease_until`; and `web/src/pages/room/TurnStrip.vue:93` shows one line for every queued debate, the claim writing an
event only when it takes a debate. Neither was run.

The commits, as `git log` shows them on the two branches:

- agents_debate, `review/2026-11-21-three-layer-review`: `9c8d012` (I-077), `b3e2b38` (I-085), `5ff14df` (REM-1,
  REM-2) and `2f33031` (NEW-699), the last commit that changed anything but records.
- agents_memory, `rescue/2026-11-21-memory-hardening`: `4a319deb` (NEW-689), `4c41b4b7` (its records), `1c74a5bf`
  (REM-3) and `4a980994` (NEW-698). `git diff --name-only 917fe882..4a980994` names documents and two test files
  alone: no product source changed after `917fe882`.

## The seven conditions

The goal's "Done when" list, in its order. Each state is followed by its evidence.

1. **Every root cause RC-01..RC-53 and every NEW-nnn finding is closed with a commit and a passing check, or deferred
   with a written reason and an open issue row. Holds, as the register shows it.** The register's own line reads
   **47 of 48 root causes closed.** RC-01 (the credentials in git history; plan rows 0.1 and 1.14) reads "done 1.14;
   blocked: owner 0.1": its code half is done, and the rotation is the owner's, with its open row I-001, until which the
   gate's `secrets-history` step fails. The generator prints `700 findings 12 open 26 Critical/High`, and the register of
   new findings reads "700 new findings; 688 fixed, 12 open". By their statuses, 633 rows start with "fixed" (627 name
   the commit that fixed them; six, NEW-021, NEW-192, NEW-292, NEW-347, NEW-385 and NEW-428, a records commit without
   its hash), 44 are ruled (39 name their ruling by its F number and five in words; 19 of the statuses also name a
   commit), and 11 read "doc fixed" or "closed" (a document fixed by a commit; a finding closed as no defect or as
   already done; NEW-689 by its trace and tests; NEW-695 and NEW-700 by these records). Twelve are open, each with its
   written reason and an open row: NEW-150 (I-060), NEW-445 (I-065), NEW-529 (I-076), NEW-534 (I-078), NEW-544 (I-079),
   NEW-557 (I-080), NEW-622 (I-081), NEW-691 (I-086), NEW-696 (I-087), NEW-697 (I-088), NEW-582 (I-090, and
   agents_memory's issue `workbench-browser-suite-never-run`) and NEW-690 (I-091, and agents_memory's issue
   `breaker-ignores-dead-index-and-model`). A ruled row is closed by its ruling and a doc-fixed one by a
   document; the generator counts each as fixed, as it did before this step, and whether a closed
   row names a test is in its own status.
2. **Every wave's Check in the plan has been run and passes, or is marked SKIPPED or blocked with the named owner item.
   Holds but for the owner's items.** The tracker's fifteen steps carry each Check and its gate. Waves 1, 2, 4, 6, 7, 8
   and 9, the join row and wave K are done. Marked SKIPPED or blocked with the named owner item: Wave 3's mixed-seat
   clause (no Codex read canary exists, I-082; then the owner's `codex login`, plan row 0.4); Wave 5's two-machine seat
   run (I-060); Wave 10's live Feishu group check (row 10.1, I-033) and its headless runner check and real Linux systemd
   start (row 10.2, I-037); row 10.A's ninth clause (I-068); and the final review's live read canary, which the
   coordinator's named check ran and found INCONCLUSIVE (I-068; the gate itself has no step for it). The gates of the
   clean environment add their own: three parts have no passing run on the final trees for want of Docker's engine
   (I-089), and two checks with no run on the final tree need the owner's live stack, the Workbench browser suite of
   agents_memory (I-090) and the recall case with a search index (I-086).
3. **Both repositories' full local gates pass in a clean environment: pytest reports 0 failed, lint and format clean,
   the parity test and the EN/zh catalogue tests green, the read canary refused. Does not hold on the final trees**,
   by three parts, each an owner item:
   - *The gates' results.* agents_debate's gate on `2f33031` answers FAIL (three steps below) and agents_memory's on
     `4a980994` PASS in `--fast` mode, where its image step does not run; its full mode has no run on the final tree
     (I-089). The summaries are in the next section but one.
   - *pytest.* 0 failed in agents_debate's tier-1 suite (1297 passed, 191 skipped) and in agents_memory's four pytest
     steps (1266, 1218 with the rehearsal's 12, 1283 and 14 passed); one failure in agents_debate's tier-2 step (190
     passed, 1 failed: `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path`, `tests/runner/test_runner_image.py:94`,
     "the runner image test needs Docker"; I-089).
   - *The read canary refused.* The coordinator's record of the clean-environment run lists it among its seven named
     checks, which name no tree (the record's `head` field reads `5ff14df`; its tier-1 check took 216.95s, where the
     gate's own `tests` step took 207.15s in its run on `5ff14df` and 224.61s in its run on `2f33031`); the gate itself
     has no step for it (`scripts/gate_local.sh` names none, and `tests/README.md` says the acceptance scripts are not
     run by pytest). Run there, it was BLOCKED ON THE OWNER, INCONCLUSIVE and not REFUSED: the debater's call failed and
     the CLI said it is not logged in (I-068). The clause has no passing run on a named tree. The parts that hold: lint
     and format are clean in both (ruff, black, mypy; ruff and the lock), and the coordinator's named checks of the same
     run have the parity test at 7 passed and 1 skipped and the EN and zh catalogue tests at 40 passed.
4. **Two browsers signed in as two members follow one live debate that has a local Claude Code seat, a connected seat on
   a second machine or process and a remote A2A seat; the debate ends in a `debate-result/1` document with claims,
   evidence, concessions, open questions and blind spots; a second debate recalls that result from memory. Holds but for
   its local Claude Code seat, which waits on the owner's login (I-068).** The run of 2026-11-26, with the script of
   `726ba45`, has eight of the nine clauses of `summary.json` true: `two_browsers`, `connected_seat_second_process`,
   `remote_a2a_seat`, `result_document` (claims 5, evidence 5, concessions 1, open questions 1, blind spots 4) and
   `second_debate_recalls` (`memory.recalled`, status `ok`, naming the first debate's publication), each shown by the
   files its README names. The ninth, `local_claude_code_seat`, is false and `skipped`: on this host a debater cannot
   log in, and the scripted stand-in played that seat (`seat_providers.local` reads `scripted`). No run of the proof is
   on the final tree, `2f33031`.
5. **The same debate can be created, followed, steered and read from the CLI, the HTTP API and MCP. Holds.** The same
   run: `cli`, `http_api` and `mcp` are true in `summary.json`, shown by `faces/cli.json` and `cli-watch.jsonl` (seven
   steps, the watch's 78 events), `faces/http_api.json` and `http-stream.json` (six steps, 119 frames) and
   `faces/mcp.json` (nine steps, 22 tools), with one pause, one resume and one intervention from each face in
   `debate-1.events.json`.
6. **The final whole-system review round found no new Critical or High. Holds.** The review's third round found 41
   findings in its two parts, 6 Medium and 35 Low: the lenses' 33 (5 Medium, 28 Low) and the reader of the fixes' 8
   (1 Medium, 7 Low; NEW-680 to NEW-687), in [its changelog](2026-11-27-final-whole-system-review.md). What came after
   the review is nine rows, 2 Medium and 7 Low (the table above): 50 rows since the third round began, none a Critical
   or a High.
7. **docs/HANDOFF.md, the plans board, the issue list, the changelog and the tracker describe the true final state,
   including every blocked owner item. Holds by these records**, which close NEW-695 and are listed under "The records
   this step wrote". An independent reader has read them twice: four errors of record in the first read (FR-1 to FR-4)
   and three in the second (REVERIFY-3 to REVERIFY-5), all Low, each corrected in the commit after it, under the two
   "Corrected" sections at the end of this entry; the scans found nothing both times.

## Every blocked owner item

Each with the exact thing needed and the one command the owner runs after it, in the order the handoff's Next gives.
Where an item is a decision or a thing to hand over, it says so: no command of its own. Each was checked against the
code or the record it names before it was written here.

1. **The debater's login** (I-068; it also closes condition 3's read canary and I-069 and I-070). A debater on this host
   cannot log in: the CLI's own login is kept in settings a debater never loads (a debater runs with `--setting-sources
   ""`). The owner puts `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the
   environment of the process that starts agents_debate, or logs in with a `claude login` that is not kept in Claude
   settings (ruling F18). Then
   `.venv/bin/python tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live` must exit 0, and one run of
   `AD_GATE_PG_PORT=<a free port> bash scripts/live_proof.sh` proves the local Claude Code seat.
2. **Docker Desktop's engine** (I-089). It does not answer on this host: a ping on its socket gets no answer in ten
   seconds and every `docker` call waits for ever (first seen at about 01:50 on 2026-11-28). The owner's containers run
   under it, so it was not restarted. The owner restarts it, then runs from the agents_debate checkout:
   `AD_GATE_AM_ROOT=<agents_memory checkout> AD_GATE_PG_PORT=<a free port> bash scripts/gate_local.sh --tier 2`
   (container-audit and tier2 must print PASS), and from the agents_memory checkout:
   `GATE_AD_ROOT=<agents_debate checkout> GATE_PG_PORT=<a free port> bash scripts/gate_local.sh` (the full mode,
   without `--fast`; image must print PASS).
3. **The rotation** (I-001, plan row 0.1): the Firecrawl key and both Feishu app secrets at their providers. Then
   `.venv/bin/python scripts/scan_secrets.py --history`, and each reviewed "<blob id> <path>" line goes into
   `config/secrets-history-allow.txt`; the gate's `secrets-history` step passes after it.
4. **The live stack of agents_memory** (I-090, and I-086). NEW-582 (the Workbench browser suite of agents_memory) and
   NEW-691 at I-086 (a recall case on services with a search index) have no run on the final tree: both need the
   owner's live stack (the gateway and the platform up, with the search service; its keys are the owner's and this
   rescue may not start it). The owner runs, from the agents_memory checkout with that stack up:
   `AM_UI_E2E=1 .venv/bin/python -m pytest -m e2e tests/ui`; and for I-086 the tier-2 case the row names, with the
   search stack up. I-086's case is not written yet (no tier-2 file mentions a semantic recall, and the gate's
   agents_memory has no search index), so there is no command for it until the dev worker writes it.
5. **D1 to D6 and the keys of design 50 section 8** (I-038; plan rows 0.2 and 0.3): no command. A yes or no on each
   decision (silence means the default), and, as each is reached: `AM_PG_OWNER_DSN`, typed once at
   `agents-debate provision` (`agents_debate/provision.py:70-72`); a public host name and its TLS certificate; the mail
   keys, if invites should arrive by mail; the RAGFlow and DashScope lines, for semantic recall; and each remote
   agent's credential.
6. **The live Feishu group check** (I-033, row 10.1): the rotated secrets of item 3, then steps 1 to 7 of
   [the bridge guide](../usage/feishu-bridge.md), "Owner steps for the live check". The run is step 7:
   `agents-debate bridge feishu --debate <id>` with the five `FEISHU_*` settings, checked in the group.
7. **Row 10.2's two live checks** (I-037). The headless run of the runner image, which needs the login of item 1 and
   the engine of item 2: `docker build --target runner -t agents-debate-runner .`, then
   `docker run --rm --name agents-debate-runner --read-only --cap-drop ALL --security-opt no-new-privileges:true --tmpfs /tmp:rw,noexec,nosuid,size=256m --tmpfs /home/appuser:rw,noexec,nosuid,size=64m,uid=10001,gid=10001,mode=0700 -e AD_RUNNER_DSN -e CLAUDE_CODE_OAUTH_TOKEN agents-debate-runner`.
   And the real Linux systemd start, on a Linux host: `sudo install -m 0644 deploy/agents-debate.service.example
   /etc/systemd/system/agents-debate.service`, `sudo systemd-analyze verify /etc/systemd/system/agents-debate.service`,
   `sudo systemctl daemon-reload && sudo systemctl enable --now agents-debate.service`. Both are in the tracker's Wave 10
   step and on I-037's row.
8. **Decisions** (no command): the three on the key audit acts (I-078); building design 34's two unbuilt lines after a
   split or amending the design (I-081); row 6.0's agreement of the frontend spec and the token sheet, never obtained
   (I-084); the demo videos' sign-in placeholder and loopback sources (I-065); and three open issues of agents_memory,
   the breaker's scope, the retention window's reach and the tags of notes forgotten before the clear (I-091).
9. **A real remote agent** for the A2A seat (I-071): its card URL and its credential, typed by a workspace owner at
   registration. The proof's remote seat is a stub, which condition 4 allows.
10. **A second machine** (I-060; NEW-150). From it, in a debate hosted on the first:
    `agents-debate seat --agent NAME --provider claude_code --seat-token-stdin`, with a seat token from the Agents page
    and `AGENTS_DEBATE_URL` set to the first machine's service.
11. **`codex login`** on the development host (plan row 0.4): it opens nothing until the dev worker's Codex read canary
    exists (I-082; ruling F35).

What is the owner's to overrule rather than to give: rulings F79 to F82 and F84 (the join row and row 10.5) and F85 to
F96 (wave K) are product choices the owner may flip on the pull request.

## Both gates as run in the clean environment

The coordinator's script ran both on 2026-11-28, on the trees its summaries name. The summaries are the gate's own
summary blocks, as the coordinator's record holds them (its script slices each from the gate's output between the two
marker lines and hands it on: `clean_gates.dwf.ts`, lines 134 to 137 and 305 to 306); the indented lines the second
block spends on its e2e step's skips are left out here and counted below, from the step's log. agents_debate
(`tier: 2`):

```
== gate_local summary ==
commit: 2f3303130b4efa8de58ccff912a1f845103ddeb5 dirty=no
tier: 2
tests: PASS 1297 passed, 191 skipped, 2 warnings in 224.61s (0:03:44)
ruff: PASS All checks passed!
black: PASS 315 files would be left unchanged.
mypy: PASS Success: no issues found in 99 source files
web: PASS src/api/limits.json matches /openapi.json
secrets-self-test: PASS scan_secrets.py self-test passed
secrets-tracked: PASS No credential-shaped strings in tracked files.
secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
dependency-audit: PASS agents-debate distribution marked as editable
container-audit: SKIPPED docker not running
wheel: PASS wheel imports cleanly: 0.1.0
tier2: FAIL 1 failed, 190 passed, 1297 deselected in 1298.79s (0:21:38)
result: FAIL
```

Three steps do not pass. `secrets-history` waits on the owner's rotation (I-001). `container-audit` is SKIPPED and
`tier2` fails on one test for the same reason, Docker's engine (I-089): by the step's log the failure is
`test_the_runner_image_completes_a_debate_with_the_cli_on_its_path`, at `tests/runner/test_runner_image.py:94`, "the
runner image test needs Docker", and the other 190 passed. `tier2` is 190 against 183 at `3d9d49c`: the seven of
`tests/store/test_claim_cap.py`. agents_memory (`mode: fast`):

```
== gate_local summary ==
commit: 4a980994cb8be1725c86b94aae6409f00285ff5a dirty=no
mode: fast
ruff: PASS
lock: PASS
secrets: PASS
collect: PASS
unit: PASS 1266 passed, 1271 skipped, 49 deselected, 7 warnings in 77.43s (0:01:17)
memory-gates: PASS 12 passed in 5.44s
platform-db: PASS 1283 passed, 19 skipped, 49 deselected in 189.46s (0:03:09)
e2e: PASS 14 passed, 32 skipped, 2540 deselected in 4.37s
restore: PASS restore drill: PASS 26 migrations, restored dump equals the source, PUBLIC cannot connect
ad-contract: PASS 11 passed in 10.97s (agents_debate 2f3303130b4e dirty=no)
coverage: PASS TOTAL 10377 996 90%
js: PASS 8 passed in 7.38s
image: SKIP --fast
result: PASS
```

Every step passes and the result is PASS; `image` does not run in `--fast` mode (I-089). Its `memory-gates` line is the
rehearsal's count, the last line of its log; the memory gates themselves passed 1218. Its e2e step's 32 skips, by the
step's log: one test for the A2A fleet's keys unset, the four `tests/ui` browser suites (I-090) and 27
disposable-RAGFlow QA opt-ins, four of them also naming the QA DSN.

The coordinator's record also names seven checks of its agents_debate run, without naming their tree: the tier-1 pytest of
the whole suite (1297 passed, 191 skipped, 2 warnings in 216.95s), ruff (exit 0), black (exit 0), the parity test
(`tests/test_face_parity.py`: 7 passed, 1 skipped), the EN and zh catalogue tests (40 passed in 2.88s), the web locales
test (exit 0), and the read canary, which it reports as "BLOCKED ON THE OWNER, INCONCLUSIVE and not REFUSED, because no
debater can log in on this host".

What this step read of the gates: both summaries; the step logs of agents_debate for `tests`, `tier2`, `ruff`, `black`,
`mypy`, `secrets-self-test`, `secrets-tracked` and `dependency-audit` (each holds its line of the summary, and `tier2`
the one failure named above); the step logs of agents_memory for `e2e` (the 32 lines marked SKIPPED), `unit`,
`memory-gates`, `platform-db`, `ruff`, `lock`, `secrets`, `coverage`, `js`, `ad-contract` and `restore`, and the three
tests of `agents_memory/memory/test_replay_after_purge.py` among those its `collect` step lists. `secrets-history` was
counted (25 lines), not read. The logs' dots do not name tests: that the claim-cap and departed-holder files are among
the 190 is read from the step's one named failure, not from a line that lists them.

Before the remainder, on the coordinator's host, the same two gates passed every step but `secrets-history` in
agents_debate (`3d9d49c`; tier2 183 passed, container-audit PASS) and every step in agents_memory's full mode
(`917fe882`; image PASS): both summaries are in [the final review's changelog](2026-11-27-final-whole-system-review.md).

## What was not run

- **The live Checks that wait on the owner.** The live proof on the final tree (I-068: the debater's login), whose run
  of 2026-11-26 is on the script of `726ba45`; the live read canary of condition 3, run by the coordinator's named
  check, on no named tree, and INCONCLUSIVE on the same login; agents_memory's Workbench browser suite (I-090); the
  recall case with a search index, which is unwritten (I-086); the live Feishu group check (I-033); and the Codex read
  canary with Wave 3's mixed-seat clause (I-082).
- **The headless and the systemd checks** of row 10.2 (I-037): the `docker run` of the runner image with the owner's
  token, and the start of `agents-debate.service` on a real Linux host.
- **A second machine** (I-060, NEW-150): the proof's connected seat ran in a second process on one host, which
  condition 4 allows; the two-machine run is not recorded.
- **Three parts of the gates, for want of Docker's engine** (I-089): agents_debate's container audit (SKIPPED) and
  its runner image test (FAIL, needing Docker), and agents_memory's platform image (not run in `--fast`).
- **Another interpreter or system.** Both gates ran on macOS with CPython 3.14.7, the host's; Python 3.13 and Linux
  (NEW-661 and NEW-662) were not run, as before.
- **By the records step:** both gates; every tier-2 test and live Check; the web unit tests; the proof, with or without
  a login; the canary; `scan_secrets.py --history` and `--candidate`.

## What stays open, and why

On the [board](../issues/README.md) the Open table holds 28 rows: 27 that wait, and I-032, which is listed there with a
closed status. Each that waits, with why it is open and whose it is:

- **The owner's (10):** I-001 (the rotation, until which `secrets-history` fails); I-038 (D1 to D6 and the keys of
  design 50 section 8); I-060 (a second machine); I-065 (the demo videos' sign-in placeholder and loopback sources: an
  app change and a re-record if the owner wants them changed); I-068 (the debater's login); I-071 (a real remote agent
  behind the A2A seat); I-084 (row 6.0's agreement of the frontend spec and the token sheet); I-089 (Docker's engine);
  I-090 (the live stack for agents_memory's browser suite); I-091 (three decisions on open issues of agents_memory).
- **The owner's decision, then the dev worker's (2):** I-078 (the three key audit acts are written by nothing; three
  decisions come before a fix); I-081 (two lines of design 34 section 9.6 are unbuilt: build after a split, or amend
  the design).
- **The dev worker's (7):** I-079 (the judge's instruction is unbounded: a prompt-design change too large for a fix
  step); I-080 (the server clock's offset is never measured: it needs a server-time source and a design decision);
  I-082 (no Codex read canary exists: the canary first, then the owner's `codex login`); I-083 (three limits accepted
  as rulings, none built); I-086 (a recall case with a search index: unwritten, and its run needs the owner's search
  stack); I-087 (NEW-696, deferred: renewing a lease only while it lives is a change of the runner for a row of its
  own); I-088 (NEW-697, deferred: the room cannot tell a missing runner from the cap until the API names why a debate
  waits).
- **The live checks that wait on the owner (3):** I-028 (Codex: I-082's canary, then `codex login`); I-033 (the live
  Feishu group check); I-037 (row 10.2's headless run and systemd start).
- **The live proof's own (4):** I-069 and I-070 (the connected seat's second process and the judge on the real CLI,
  both closed by the run of I-068); I-073 (Chinese and dark screens: deferred, those two Checks being the evidence
  until the proof takes a language and a theme of its own); I-076 (a stopped-CLI failure seen once and not reproduced,
  kept so that a recurrence has a row).
- **I-027** (two cosmetic items, the dev worker's: CONTRIBUTING's "Before you push" names no branch or pull-request
  model, and the install guide's quick block keeps `cp .env.example .env`; neither blocks a release).

Moved to Closed by these records: I-077 (`9c8d012`) and I-085 (`b3e2b38`). Opened: I-087 (NEW-696), I-088 (NEW-697),
I-089 (Docker's engine), I-090 (agents_memory's Workbench browser suite, NEW-582) and I-091 (three decisions on open
issues of agents_memory). Dated: I-068 (the canary's answer in the coordinator's named check), I-033 (the command of the
live group check), I-037 (its two commands) and I-086 (that its case is unwritten and needs the owner's search stack).

## The records this step wrote

- This entry; its line in [the changelogs' index](README.md).
- The [handoff](../HANDOFF.md): its State block replaced (the seven conditions, each in one line with its state; both
  gates with the commits they ran on; the live proof's evidence folder; the root-cause count as the register shows it
  and the count of open findings; every owner item with its command; Next, with every open row and whose it is), and
  one line of its Recent slices, the older rows byte for byte.
- The [board](../issues/README.md): as the section above says, and a paragraph naming where rows I-087 to I-091 come
  from.
- The [plans board](../plans/README.md); the plan's status line and the design README's status line. The status line's
  link to the final review's changelog is mended on the way: it read `../changelogs/`, which from the plan's folder
  resolves nowhere (so it has read since 2026-11-27), and reads `../../changelogs/`, as the plan's own line 351 does.
- Dated notes, each one sentence appended to its line, so that no line number moved: design 10 line 192 (the
  `0004_memory.sql` row), line 193 (migration `0009`) and line 342 (the cap, NEW-696); design 12 line 149 (the cap,
  NEW-696) and line 469 (`debates.memory.publisher`, NEW-700); design 32 line 268 (the room's line, NEW-697);
  `docs/api.md` line 152 (the cap after a stall). Design 10 kept its 470 lines, design 12 its 469, design 32 its 487
  and `api.md` its 220.
- [tests/README.md](../../tests/README.md): the store row names `test_claim_cap.py` and its seven cases; the
  integration row names the departed-holder tests.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): `main.status`,
  `main.next_evidence` (the owner's items, in order, each with its command) and `updated_at`; one line in its history.
  Its fifteen steps are as they were.
- The register's data: nine rows in the coordinator's `new_extra_remainder.json` (NEW-692 to NEW-700) and four
  statuses in its `status_override.json` (NEW-530, NEW-545, NEW-688, NEW-689); `43-new-findings.md` was generated
  again, and the register, the remediation plan and the two fix lists came out byte for byte as committed.
- In agents_memory (its own records commit, of 2026-11-28): its handoff; a section of its rescue changelog and its
  line in the changelog index; its plan file (the status row, the execution log and the next action); its plans board;
  a new issue file for the platform image not built on the final tree, with its line in the issue index; and a dated
  sentence on the browser suite's issue.

## Rulings

None was needed. No row of this step has a summary that starts with "RULING NEEDED:", so no F number was added: F96,
of wave K, stays the last.

## The tally

- The generator prints `700 findings 12 open 26 Critical/High`, and the register's own line reads "700 new findings;
  688 fixed, 12 open". It counts every row whose status does not start with "open" as fixed. By the statuses
  themselves: 633 start with "fixed" (627 naming their commit; six a records commit without its hash), 44 with "ruled"
  (39 naming their ruling by its number, five in words; 19 also name a commit), 11 with "doc fixed" or "closed", and 12
  are open.
- This step's nine rows (NEW-692 to NEW-700) are 2 Medium and 7 Low: five name the commit that fixed them (NEW-692,
  NEW-693, NEW-694, NEW-698, NEW-699), two are closed by the records commit alone (NEW-695, NEW-700) and two are open
  (NEW-696, NEW-697).
- Before this step: 691 rows, 14 open. Four of those fourteen are closed now: NEW-530 and NEW-545 (`9c8d012`),
  NEW-688 (`b3e2b38`) and NEW-689 (`4a319deb`, `4c41b4b7`). Two more are open.
- Root causes: 47 of 48 closed; RC-01 (the credentials in git history) waits on the owner.
- Board: 28 rows in the Open table (27 that wait and I-032 with a closed status), 63 in the Closed table.

## Notes

- These records are dated 2026-11-28, the day of the ask; UTC and the host's clock agree on the date today.
- **The tree the agents_debate gate ran on.** The coordinator's record names `5ff14df` in its `head` field and
  `commit: 2f3303130b4e... dirty=no` in the gate's own summary. The summary, the name of the step logs' folder
  (`ad_gate_local.2f3303130b4e`, written from 09:24 to 09:47 by the host's clock, after `2f33031` was committed at
  09:18) and agents_memory's `ad-contract` line agree: the gate ran on `2f33031`, and these records say so. The seven
  named checks of that record name no tree, and they are not the gate's steps: their tier-1 check took 216.95s, where
  the gate's own `tests` step took 207.15s in its run on `5ff14df` and 224.61s in its run on `2f33031`. So the read
  canary's answer (INCONCLUSIVE) belongs to that named check alone, and no tree is named for its run: the first version
  of this entry put it "in the clean-environment gate" and "on the final tree", and the board's row I-068, the handoff's
  Agent CLI login bullet and the tracker's `main.next_evidence` said the same (FR-1, under "Corrected after an
  independent reader read these records").
- **The e2e skip lines.** The step's log holds 32 lines marked SKIPPED, and the counts above are its. The gate prints
  every SKIPPED line of that log in its summary, indented under the step (`scripts/gate_local.sh:290` in
  agents_memory), and the coordinator's record holds that summary, so all 32 are there too,
  `tests/extensions/test_ragflow_cross_tenant_live.py:235` the thirteenth, in the log's order. The first version of
  this note said the record listed 31 and the log alone held the thirty-second, and the paragraph under "Both gates"
  said the record came without the indented lines: both were the records step's misreading of the record (REVERIFY-4).
- **The chance of NEW-698.** The ask that ordered these records says "about one run in ninety"; the fix commit's
  message says "about once in seventy runs". Both are in the register row, with this step's own count over the test:
  two requests a run, each with a request id that is a canonical UUID (`agents_memory/platform/error_handlers.py:141`),
  in which a given three-character value has 22 places, so 44 in 4096, about one run in ninety-three.
- **One row and three board rows the ask did not name.** NEW-700 was found while `0009` was added to design 10's
  migration table, whose `0004_memory.sql` row names a migration the tree has no file of; by the goal's rule for a new
  gap it has an id, and its fix is two dated notes. I-089 (Docker's engine), I-090 (the browser suite) and I-091 (three
  decisions on agents_memory's issues) were opened so that every owner item of the list above has its open row on the
  board; the ask named I-087 and I-088 alone. NEW-582's and NEW-690's register rows still name their agents_memory
  issues, where they are tracked, and not the new board rows.
- **Two rows that name no hash.** NEW-695 and NEW-700 are closed by this records commit, which cannot hold its own
  hash; the records of 2026-11-27 needed a second commit for theirs (`b186bad`). This entry, its line in the changelog
  index and the commit's subject are how a reader finds it.
- **The board's rows I-032 and I-037** sit in the Open table as they were: I-032 with a closed status, and I-037 open
  with every row done and the owner's live checks left. They were not moved: no finding asked it.
- **The live proof's evidence folder** ([live-proof/](../review/2026-11-21-three-layer-review/live-proof/README.md))
  and the review folder's own README were not changed: the run is the run of 2026-11-26, and the ask named the records
  to write.

## Checks run while writing these records

Run by the records step on the tree of this commit, before this entry was written and again after it; the gates
themselves were not run by it.

- From `<tmp>`: `python3 gen_new_findings.py`, after the data changed
  - 700 findings 12 open 26 Critical/High (exit 0). Before the data changed, a copy of the generator writing to a
    scratch folder printed `691 findings 14 open 26 Critical/High` and a file byte for byte as committed.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0); the
    register, the remediation plan and the two fix lists byte for byte as committed; the register's line reads
    **47 of 48 root causes closed.**
- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766: 760 uuid (759 ids of the throwaway run in the live-proof bundle, and one in design 40) and 6 ip
    (example addresses in the documentation and private ranges), the same lines as before this step; no other pattern;
    every line of the output read (exit 0). The same patterns by hand over the files it does not list (this changelog,
    the changelog index, the plans index, `tests/README.md`, `docs/api.md`): no hit.
- From `<agents_debate checkout>`: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 40 passed (by file, in the command's order: 5, 15, 12, 7 and 1; exit 0)
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`
  - No credential-shaped strings in tracked files. (exit 0)
- From `<agents_debate checkout>`: `git log` and `git show --name-status` on each of the eight commits; `git diff --name-only 917fe882..4a980994` in agents_memory; both gates' step logs, as "Both gates as run in the clean environment" lists them
  - each commit exists on its branch with the files these records name; no product source changed in agents_memory after `917fe882`
- From `<agents_debate checkout>`: `the review venv's yaml module on the tracker, json on its history`
  - the tracker parses (version 2, 15 steps); the history's 28th line has the keys of the line before and the time of the tracker's `updated_at`
- From `<agents_debate checkout>`: `a script of the records step over the changed and added files: every commit-shaped token, and every relative link`
  - 539 commit-shaped tokens in the changed files and 28 in this step's thirteen register rows (NEW-692 to NEW-700 and the four whose statuses changed), each a commit on one of the two review branches; 399 relative links in the changed and added documents, inline code left out, each resolving to its file and, where it has one, its heading; before the plan's status line was mended, one of them did not, as "The records this step wrote" says

## Corrected after an independent reader read these records

An independent reader read these records after they were committed (`021111c`) and found four places wrong, all Low
(FR-1 to FR-4); the scans found nothing. No data file of the findings was wrong, so nothing was built again: the four
are words in this entry, the handoff, the board and the tracker. The correction was written on 2026-11-28, in a second
records commit on the same branch. agents_memory's records (`c11abba5`) were read again for the same four: their eight
files hold none of them, and nothing there changed.

- **FR-1: the live read canary's run was placed in the gate and on the final tree.** Condition 3's third bullet said
  "On the final tree it was run in the clean-environment gate"; condition 2, the list of what was not run and the
  dated note on I-068 under "What stays open" said the gate ran it; and so did three records beside this entry: the
  board's row I-068 ("in the clean-environment gate on `2f33031`"), the handoff's Agent CLI login bullet and the
  tracker's `main.next_evidence` (1). Read again for the correction: `scripts/gate_local.sh` names no canary;
  `tests/README.md` says of `acceptance/` that it is "Not run by pytest" and that its scripts are opt-in probes; the
  gate's step logs of the run on `2f33031` hold no INCONCLUSIVE ("canary" is in `wheel.log` alone, as the packaged file
  `agents_debate/runner/canary.py`). The canary is the seventh of the coordinator's seven named checks, which name no
  tree (the record's `head` field reads `5ff14df`), and those checks are not the gate's steps: their tier-1 took
  216.95s, where the gate's own `tests` step took 207.15s in its run on `5ff14df` and 224.61s in its run on `2f33031`.
  The outcome stands: BLOCKED ON THE OWNER, INCONCLUSIVE and not REFUSED (I-068), and the clause has no passing run on
  a named tree. The seven places say so now.
- **FR-2: an undercount of the ruled statuses that name a commit.** Condition 1 and The tally said "17 of the statuses
  also name a commit". Counted again three ways, over the rows' data (each token read with `git rev-parse` on the two
  review branches), over the committed table split on its unescaped pipes, and with awk over the same lines: 19 of the
  44 statuses that start with "ruled" name a commit (NEW-157, NEW-164, NEW-165, NEW-176, NEW-200, NEW-201, NEW-227,
  NEW-228, NEW-244, NEW-280, NEW-295, NEW-296, NEW-300, NEW-301, NEW-303, NEW-304, NEW-314, NEW-434 and NEW-444), the
  same 19 in the commit before the records. Both places say 19, with what the first version left out beside it: 39 of
  the 44 name their ruling by its F number and five in words (NEW-120, NEW-205, NEW-182, NEW-196 and NEW-275), and six
  of the 633 "fixed" statuses name a records commit without its hash (NEW-021, NEW-192, NEW-292, NEW-347, NEW-385 and
  NEW-428). The final review's changelog said "most a commit that built it" of the same 44 in its tally; it says 19
  there now, dated.
- **FR-3: the third round's count was one part of the round.** Condition 6 said "The review's third round found 33
  findings, 5 Medium and 28 Low", and the handoff's condition 6 said "found 33". The final review's changelog has the
  round in two parts: "Round 3, the lenses" (33 findings: 5 Medium, 28 Low) and "Round 3, the reader of the fixes"
  (8 findings: 1 Medium, 7 Low; NEW-680 to NEW-687). Together 41 findings, 6 Medium and 35 Low, and no Critical or
  High; with the nine rows that came after the review, 50 rows since the round began, where the first version's two
  counts read as 42. Both places say so now. Condition 6's state stands.
- **FR-4: the board's row I-060 named the thing and not the command.** The row said the two-machine run needs a second
  machine, and its command was in the changelog's item 10, the handoff's bullet and the tracker's `main.next_evidence`
  (9) alone. The row names it now, as the user guide shows it ("The same things from the CLI":
  `agents-debate seat --agent NAME --provider claude_code --seat-token-stdin`, its options at
  `agents_debate/faces/compose.py:62-67`) and as `AGENTS_DEBATE_URL` names the first machine's service: from the second
  machine, in a debate hosted on the first, with a seat token from the Agents page. Every owner row that has a command
  names it now.

Checks run for the correction:

- The gate and its logs: `grep -n -i canary scripts/gate_local.sh` prints no line; `grep -l -i "canary\|INCONCLUSIVE"`
  over the step logs of the run on `2f33031` prints `wheel.log` alone; the last lines of `tests.log` in the two runs'
  folders read `1297 passed, 191 skipped, 2 warnings in 207.15s (0:03:27)` (`ad_gate_local.5ff14df04a67`) and
  `1297 passed, 191 skipped, 2 warnings in 224.61s (0:03:44)` (`ad_gate_local.2f3303130b4e`).
- The counts of FR-2: the three passes print 19, 19 and 19 of 44, and every hex token in a status is a commit on one
  of the two review branches.
- The tracker: the review venv's yaml module parses it (version 2, 15 steps); its history has 29 lines, the last of the
  action `records-corrected`, with the keys of the line before and the time of the tracker's `updated_at`.
- Step C, as "Checks run while writing these records" lists its commands, run again after the correction, every output
  read in full: `python3 redact_scan.py` prints `files 65 hits 766`, the same lines as before the correction (760 uuid,
  759 of them the ids in the live-proof bundle; 6 ip, example addresses); the same patterns by hand over every line the
  correction adds, and over its commit message: no hit; the five documentation test files print `40 passed`;
  `scan_secrets.py` prints `No credential-shaped strings in tracked files.`; and in agents_memory, its tree unchanged,
  the three documentation test files print `60 passed`.

## Corrected after a second read

An independent reader read these records again, after `4ca2060`, and found three places, all Low (REVERIFY-3 to
REVERIFY-5); the scans found nothing. One data file of the findings was wrong this time (REVERIFY-5: the evidence of
NEW-699), so its row was corrected in the coordinator's `new_extra_remainder.json` and the new-findings file was
generated again: the generator printed `700 findings 12 open 26 Critical/High`, and only NEW-699's line changed. The
register, the remediation plan and the two fix lists came out byte for byte as committed. The correction was written
on 2026-11-28, in a third records commit on the same branch. agents_memory's records (`c11abba5`) hold none of the
three and are unchanged.

- **REVERIFY-3: the plan's status line still placed the debater's login among the gates' parts.** It said "three of
  their parts wait on the owner (the rotation, the debater's login and Docker's engine)": FR-1's placement, in an
  eighth place that the first correction did not touch. Neither gate has a step that needs the login. By both
  summaries, the parts of agents_debate's gate that wait are `secrets-history` (the rotation) and, for Docker's engine,
  `container-audit` and the runner image test of `tier2`; the part of agents_memory's is `image`; and
  `grep -n -i canary scripts/gate_local.sh` prints no line. The line says now that two of the gates' parts wait on the
  owner (the rotation and Docker's engine) and that the read canary of condition 3, which is no step of either gate,
  waits on the debater's login. The other sentences that name the login with the rotation and Docker's engine (the
  handoff's State heading, the plans board, the tracker's `main.status`) are about condition 3, whose clause the canary
  is, and stand.
- **REVERIFY-4: a note about the coordinator's record that the record does not bear out.** The note on the e2e skip
  lines said the record's copy of agents_memory's summary lists 31 of the step's 32 lines, and the handoff said the
  same in a parenthesis; the paragraph under "Both gates" said the record's second summary came without the indented
  lines of the skips. Read again for the correction: the gate prints every SKIPPED line of its e2e log in its summary,
  indented under the step (`scripts/gate_local.sh:290` in agents_memory), and the coordinator's script slices the
  gate's summary block from its output and hands it on as the record (`clean_gates.dwf.ts`, lines 134 to 137 and 305
  to 306). The reader, who held the record, found all 32 lines there, `tests/extensions/test_ragflow_cross_tenant_live.py:235`
  the thirteenth, in the log's order. The records step cannot read the record again, and says so: its "31" and its
  "without the indented lines" were its misreading of it, and both sentences are withdrawn. The counts (32: one, four,
  and 27 of which four) were the step log's and stand.
- **REVERIFY-5: the hours of NEW-699's failing run were the commit message's, not the log's.** The row's evidence,
  quoting `2f33031`'s message, dated the failing tier-2 run "08:12 to 08:32 by the host's clock". The run was the
  gate's on `5ff14df`: its `tier2.log` was last written at 08:25:26, and its last line reads `2 failed, 189 passed, 1297
  deselected in 1166.66s (0:19:26)`, its two failures `test_two_browsers_every_page_and_the_keyboard` (at line 141)
  and `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path`; its setup logs were written at 08:05:45 to
  08:05:58. So the step ran from about 08:06 to 08:25. The host's gate folders hold two tier-2 logs of that day, this
  one and the run on `2f33031` (about 09:26 to 09:47), and neither at the message's hours. The row names the log's hours
  and keeps the message's as its own.

Checks run for the second correction:

- From `<tmp>`: `python3 gen_new_findings.py`, after the data changed
  - 700 findings 12 open 26 Critical/High (exit 0); `git diff` of the generated file: one line, NEW-699's.
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`
  - the register, the remediation plan and the two fix lists byte for byte as committed.
- The logs: `grep -c SKIPPED` on the e2e log of the memory gate's run on `4a980994` prints 32, and its thirteenth
  SKIPPED line is `tests/extensions/test_ragflow_cross_tenant_live.py:235`; `stat` and `tail` on the tier-2 logs of
  the debate gate's run on `5ff14df` print the times and the last line above; the debate gate folders with a tier-2
  log written that day number two.
- The tracker: the review venv's yaml module parses it (version 2, 15 steps); its history has 30 lines, the last of
  the action `records-corrected`, with the keys of the line before and the time of the tracker's `updated_at`.
- Step C, as "Checks run while writing these records" lists its commands, run again on the corrected tree, every
  output read in full: `python3 redact_scan.py` prints `files 65 hits 766`, the same lines as before both corrections
  (760 uuid, 759 of them the ids in the live-proof bundle; 6 ip, example addresses); the same patterns by hand over
  every line the correction adds, and over its commit message: no hit; the five documentation test files print
  `40 passed`; `scan_secrets.py` prints `No credential-shaped strings in tracked files.`; and in agents_memory, its
  tree unchanged, the three documentation test files print `60 passed`.

## Pushed; the two pull requests are open (2026-11-28, after the second read)

- Both branches were pushed on 2026-11-28, at 11:44 by the host's clock: agents_debate's
  `review/2026-11-21-three-layer-review` (338 commits over PR #2's branch, `codex/sync-local-updates-2026-11-14`) and
  agents_memory's `rescue/2026-11-21-memory-hardening` (80 commits over `main`). Each is in a pull request, open and
  awaiting the owner's review, neither merged: agents_debate [#3](https://github.com/yalotein/agents_debate/pull/3) and agents_memory
  [#16](https://github.com/yalotein/agents_memory/pull/16); nobody has been asked to review them. Each holds the commit before the records that name it,
  `8ab7b6d` and `c11abba5`; the records commits follow on the same branches. Nothing was tagged or released, and no
  history was rewritten.
- Dated 2026-11-29: this branch was pushed twice more after that push (`0949a29`, the correction of these records, and
  `f9addbd`, the plan's wave L section), and by the remote-tracking ref of the review checkout pull request #3's head
  is `f9addbd`: it holds the records and the plan, and not wave L's nine commits nor the records after them. What
  agents_memory's pull request holds since its first push is not recorded in this repository.
- The pre-push hook was not installed on the machine that pushed (`git config core.hooksPath` unset in both checkouts,
  and their hooks folders hold samples only), so no local gate ran at a push. The gates' results are those of the
  clean-environment run above. After them came the records commits: documents and the tracker only.
- Before the push, every text blob of both branches was read with agents_debate's scanner (`scripts/scan_secrets.py`,
  its `scan_text`), and each value it flags was looked for in the blobs of the remote's other tracking refs.
  agents_debate's branch: 3670 blobs, no path skipped, 13 that are not text left out; one value flagged, an assigned
  placeholder of earlier versions of the `.env.example` file. agents_memory's branch: 1626 blobs, with the three its
  path rule skips (two lock files) and the three that are not text left out; fourteen values flagged, ten hostnames
  under the scanner's endpoint rule and four assigned test values (three in test files, one in the test compose file).
  Read again against the remote's own heads, from `git ls-remote`, the branch itself left out (eight heads in
  agents_debate, fifteen in agents_memory), the same one and fourteen were found there: the push added none. The first
  count compared with the remote's tracking refs of the two checkouts at their last fetch, which is not the same set:
  two of them are of branches merged and since removed, and the pattern left out `rescue/2026-11-19`. The blobs
  I-001 tracks are in the history the branch shares with its base.
- The first commit of this section corrected the sentences that said nothing was pushed: the handoff's "Where the
  work is" and "Next", the tracker's `main.status` (with one history line), the plan's status line, the plans board,
  and in agents_memory its handoff, its plans board, its plan file and its rescue changelog.

### Corrected after an independent read

A reader checked the first commit of this section (`89001ef`) and agents_memory's (`4e5da64e`) against git and GitHub
before they were pushed. Every fact reproduced: the two pull requests' states and heads, the counts of 338 and 80,
the time of the push, no tag and no release, the hook not installed, the scanner's counts and every number of the
checks. Eight faults of wording and of record were found, and are corrected here:

- "On review" became "open and awaiting the owner's review": no reviewer is requested on either pull request.
- The history scan is described as it ran: agents_memory's blobs were read with agents_debate's scanner (its own has
  another interface), with its path rule and its non-text blobs left out; the counts were objects, trees included,
  and are blobs now; its fourteen values are ten hostnames and four assigned test values, not fourteen credentials.
- The comparison's "remote" is named for what it was, and the second read against the remote's own heads is recorded.
- The pushed heads (`8ab7b6d`, `c11abba5`) are named: the pull requests hold the commits before the records.
- The tracker's `main.next_evidence` still ended with "then the PRs", as work to come; it says now that both are open.
- The redaction scan's 760 uuid hits are 759 identifiers recorded in the live-proof evidence files and one placeholder,
  and the scan's targets leave out two of the four documents the first commit changed here and all four in
  agents_memory: its patterns were run over every line both commits added, and over this commit's, with no hit.
- In agents_memory's handoff, a line outside the rescue said the branch `chore/root-layout` was "not pushed yet"; it
  was merged as pull request #15 on 2026-11-21.

Checks for this correction, on the working tree it changed, each output read in full:

- `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py
  tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py` printed `40 passed`;
  `.venv/bin/python scripts/scan_secrets.py` printed `No credential-shaped strings in tracked files.`
- The redaction scan of the coordinator's tooling printed `files 65 hits 766`, as before. Its patterns were run over
  every line added since the pushed heads in both repositories, this commit's included: no hit.
- The tracker parses (15 steps); its history has 32 lines, the last of the action `records-corrected`, with the keys
  of the line before and the time of `updated_at`.
- The counts of the history scan were taken again, with a second script, against the remote's own heads, and are the
  ones the bullet above gives: 6229 objects, 3670 blobs and 2559 trees, 3657 text blobs read and 13 left out, one
  value; 2237 objects, 1626 blobs and 611 trees, 1620 text blobs read, 3 skipped by the path rule and 3 left out,
  fourteen values, each found again in the blobs of the remote's fifteen other heads.
- The 291 relative links of the six documents this correction changed in the two repositories (inline code left out)
  each resolve to their file.
- No gate and no test with services ran: documents and the tracker only.

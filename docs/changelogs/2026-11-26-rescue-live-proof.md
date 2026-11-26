# 2026-11-26 · Rescue Wave 10 acceptance: the live proof of goal conditions 4 and 5

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-518 to NEW-529; three open).
Evidence: [live-proof/](../review/2026-11-21-three-layer-review/live-proof/README.md), the files of
one run.

The acceptance proof of the plan's goal conditions 4 and 5 is `scripts/live_proof.sh`, described in
[docs/usage/live-proof.md](../usage/live-proof.md). It was built in its own lane (branch
`rescue/live-proof`) on 2026-11-26, and its four commits are on
`review/2026-11-21-three-layer-review` as `04b3a9b`, `75598fc`, `854f88b` and `726ba45`, each the
same patch as its source. These records were written on 2026-11-26 on `726ba45`. Every commit named
here is the one its review branch carries.

## What was proven, and by what

This run proves condition 5, and condition 4 but its local Claude Code seat.

The two conditions, from the goal brief's DONE WHEN list. Condition 4: two browsers signed in as
two members follow one live debate that has a local Claude Code seat, a connected seat on a second
machine or process and a remote A2A seat (a local stub agent is acceptable where no real remote
agent exists); the debate ends in a `debate-result/1` document with claims, evidence, concessions,
open questions and blind spots; a second debate recalls that result from memory. Condition 5: the
same debate can be created, followed, steered and read from the CLI, the HTTP API and MCP.

The proof reads them as nine clauses of its `summary.json` (`docs/usage/live-proof.md:110-120`).
The run kept in the repository was made on 2026-11-26 (14:03 to 14:04 UTC for the events it keeps)
on one host, with the script of `726ba45`. Eight of its nine clauses are true:

| Clause | Condition | In this run |
|---|---|---|
| `two_browsers` | 4 | true |
| `local_claude_code_seat` | 4 | **false, skipped** |
| `connected_seat_second_process` | 4 | true |
| `remote_a2a_seat` | 4 | true |
| `result_document` | 4 | true |
| `second_debate_recalls` | 4 | true |
| `cli` | 5 | true |
| `http_api` | 5 | true |
| `mcp` | 5 | true |

The files named below are in the [evidence folder](../review/2026-11-21-three-layer-review/live-proof/README.md),
which says for each clause what its files show.

- **Condition 4, two browsers.** Two members, A and B, each in a Chromium instance of its own with
  one context of 1440x900, both in the room before the first speech and there at the end with all
  twelve speeches in the stored order (`summary.json`, `shots/a-live-room.png`,
  `shots/b-live-room.png`, `debate-1.events.json`). B took the human seat, Lin, from the People
  panel and answered the hub's duties from the turn form: three speeches, one answer and two moves
  (`shots/b-turn-form.png`).
- **Condition 4, the local Claude Code seat: not proven.** On this host the debater's CLI cannot
  log in. The product's own probe says so (`probe.ready` false): a debater runs with
  `--setting-sources ""`, so a login kept only in Claude settings is not read (ruling F18). The
  scripted stand-in played Ada, `local_claude_code_seat` is false and `skipped`, the script printed
  `SKIPPED: CLAUDE_CODE_OAUTH_TOKEN` and exited 3. The clause is blocked on the owner (I-068;
  below).
- **Condition 4, a connected seat in a second process.** The agent `bo-box` got a seat token (its
  file mode 600), and a second process took the seat with
  `agents-debate seat --agent bo-box --provider claude_code --seat-token-file <file>`. Three of its
  turns were accepted as Bo's three speeches, and the service's own access log shows the seat
  submitting each of them under its token (`summary.json`, `serve.log`, `debate-1.events.json`). The
  condition asks for "a second machine or process": the process ran on the same host as the service.
- **Condition 4, a remote A2A seat, and the A2A choice.** The agent `cy-remote` is an A2A 1.0
  server on the official SDK (`a2a-sdk` 1.3.1, HTTP+JSON on loopback, behind a bearer), registered
  and probed by the product as it does before a debate starts. The server was sent each of Cy's
  three turns in the debate's own context, and all three speeches were accepted with the footer
  parsed (`summary.json`, `debate-1.events.json`). The choice: the server's speeches are written in
  the script and no model stands behind it (`a2a_seat` is `scripted`), which the condition allows
  ("a local stub agent is acceptable where no real remote agent exists"). A real remote agent is
  not shown (I-071).
- **Condition 4, the result document.** The debate ran three rounds in 24 seconds: twelve speeches
  accepted, none failed. It ended in `debate-result/1` with claims 5, evidence 5, concessions 1,
  open questions 1 and blind spots 4, and both browsers show the report with its sections
  (`summary.json`, `shots/a-result.png`, `shots/b-result.png`, `debate-1.events.json`, the faces'
  transcripts).
- **Condition 4, the recall.** A published the result (`memory.publish`), made the follow-up
  (`from_debate_id`) and started it. The follow-up's `memory.recalled` event has status `ok` and
  names the first debate's publication, with five lines of it and two carried items (B1 contested,
  Q2 unanswered); both browsers show the follow-up's Memory tab with the first debate
  (`debate-2.events.json`, `debate-1.events.json`, `shots/a-follow-up-memory.png`,
  `shots/b-follow-up-memory.png`).
- **Condition 5, the three faces, on the same debate.**
  - The CLI: `debates say`, `debates pause`, `debates resume`, `debates watch` (all 78 events),
    `result show --format json`, and a draft read back over HTTP (`faces/cli.json`,
    `faces/cli-watch.jsonl`).
  - The HTTP API: the create, `debates.pause` (200), `debates.resume` (200), an intervention, the
    event stream read as B (119 frames: every speech and the end) and the result
    (`faces/http_api.json`, `faces/http-stream.json`).
  - MCP: `tools/list` (22 tools), `debate_pause`, `debate_intervene` and `debate_get` over stdio,
    `debate_resume` through `/ad/v1/mcp/`, `debate_events` after the end (78 items: every speech
    and the end), `debate_result`, and a draft read back over HTTP (`faces/mcp.json`).

  Each face follows the debate its own way: the CLI's watch polls `events.list` while the debate
  runs, the API's stream is read as B, and MCP reads `debate_events` once after the end. The stored
  events hold one pause, one resume and one intervention from each face, and all three
  interventions were delivered to Cy's turn.

**Who played each seat.** The stand-in is the fake `claude` of `tests/runner/scripted.py`, put first
on PATH (`docs/usage/live-proof.md:67-71`); the A2A server is the test fixture
`tests/a2a/sdk_server.py`.

| Seat | Kind and model, as the product records them | Who played it in this run |
|---|---|---|
| Ada (support) | `claude_code`, `haiku` | the scripted stand-in |
| Bo (oppose) | `connected` | the scripted stand-in, in the second process |
| Cy (neutral) | `a2a` | the scripted A2A server |
| Judge | `claude_code`, `haiku` | the scripted stand-in |
| Lin (oppose) | `human` | B, in the browser |

The product's own records name each seat's kind and model wherever a seat is listed: the faces'
answers, the People panel and the result screens. Those say what was seated, not who played it;
`seat_providers` alone says who played it.

## What this run does not prove, and what is blocked on the owner

These are the nine lines of `summary.json`'s `not_proven`, each with its row on the
[board](../issues/README.md).

- **The local Claude Code seat:** the stand-in played Ada (I-068, the owner's).
- **The connected seat's second process on the real CLI:** the stand-in answered in it too (I-069).
- **The judge on the real CLI:** the stand-in wrote the verdict (I-070).
- **A second machine:** the service, the second process and the A2A server all ran on one host
  (I-060).
- **A real remote agent behind A2A:** the server's speeches are scripted (I-071, the owner's).
- **What each debater was spawned with:** the product does not log the command it starts a debater
  with, so the bundle holds no spawn record; the flags are the product's code, which the proof does
  not change (I-072).
- **Codex:** the proof seats no Codex seat (I-028).
- **Feishu:** the bridge is not run (I-033).
- **Chinese and dark screens:** both browsers ran in English, in the light theme (I-073).

**Blocked on the owner: the local Claude Code seat (I-068).** The one thing the owner provides, as
the product's own message and ruling F18 say it: `CLAUDE_CODE_OAUTH_TOKEN` (from
`claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the environment of the process that starts
agents_debate (the shell that starts the proof), or a `claude login` that is not kept in Claude
settings. After that, one run of the same script proves the ninth clause:

```bash
AD_GATE_PG_PORT=<a free port> bash scripts/live_proof.sh
```

With the login the probe says a debater can log in, the CLI plays Ada, Bo's second process and the
judge, and the exit is 0 when every clause holds. A run with the login was not run here.

## Review and checks

- **The lane's review: nine findings**, LIVE-1 to LIVE-9: 2 Medium (LIVE-1, LIVE-2) and 7 Low; no
  High or Critical.
- **The skeptic's verdicts.** Medium and Low findings get no skeptic, so every one of the nine
  reads NOT TESTED. None was refuted.
- **The fixes: `854f88b` and `726ba45`.** `854f88b` splits the proof's three files by job, as a
  pure move, because they stood at 491, 482 and 485 lines with no room for the fixes;
  `726ba45` closes the nine:
  - LIVE-1 (NEW-518): MCP follows the debate. `debate_events` is read over stdio after the end and
    held to the same test as the watch (`scripts/live_proof_debate.py:342`,
    `scripts/live_proof_support.py:51`).
  - LIVE-2 (NEW-519): the claim that the bundle shows how debaters were spawned is dropped, and
    the guide says the flags are the product's code (`docs/usage/live-proof.md:148-154`). No spawn
    record is kept; what a run shows of the spawn is I-072.
  - LIVE-3 (NEW-520) and LIVE-4 (NEW-521): the guide says the A2A server is a thread of the proof's
    own process, and where the seat labels of the product's records come from
    (`docs/usage/live-proof.md:162-166`, `:181-182`).
  - LIVE-5 (NEW-522): three facts the script wrote itself leave the clauses. In their place the
    connected seat's clause reads the seat's own submits in the service's access log
    (`scripts/live_proof_support.py:177`, `:276`).
  - LIVE-6 (NEW-523): `told` and `_key` have their tests (`tests/test_live_proof.py:98`, `:108`).
  - LIVE-7 (NEW-524): the shot is `a-follow-up-turn-form` and sits under `second_debate_recalls`;
    `seat.log` is kept as its clause reads it (`scripts/live_proof_debate.py:272`, `:325`).
  - LIVE-8 (NEW-525): the bundle's default folder and scratch prefix no longer hold a checkout's
    name (`scripts/live_proof_support.py:323`, `:329`).
  - LIVE-9 (NEW-526): a kill that must be forced walks the whole process tree, down to a debater
    under the service's runner, and the summary names what it killed
    (`scripts/live_proof_support.py:87`, `:94`, `:301`).
- **The run kept is not the run the reviewer read.** The reviewer read the tree before the fixes
  (`75598fc`) and one run of it; the fixer confirmed all nine findings against the code and three
  bundles of `75598fc` before fixing them. The line numbers in the register's rows are that tree's.
  The run in the repository was made with the script of `726ba45` and shows the fixes: its
  `faces/mcp.json` holds the `events` step, its `summary.json` lists `shots/a-follow-up-turn-form`
  under `second_debate_recalls` and reads `served` with the seat's three turns, and no fact
  `separate`, `url_env` or `ended` is in it.
- **The gate on the merged tree**, run by the coordinator at `726ba45`:

  ```
  == gate_local summary ==
  commit: 726ba45205ca285eb418a25ad8fccbaaa6bfc6d3 dirty=no
  tier: 2
  tests: PASS 1103 passed, 171 skipped, 2 warnings in 204.68s (0:03:24)
  ruff: PASS All checks passed!
  black: PASS 293 files would be left unchanged.
  mypy: PASS Success: no issues found in 95 source files
  web: PASS src/api/limits.json matches /openapi.json
  secrets-self-test: PASS scan_secrets.py self-test passed
  secrets-tracked: PASS No credential-shaped strings in tracked files.
  secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
  dependency-audit: PASS agents-debate distribution marked as editable
  container-audit: PASS
  wheel: PASS wheel imports cleanly: 0.1.0
  tier2: PASS 171 passed, 1103 deselected in 1220.68s (0:20:20)
  result: FAIL
  ```

  Every step passes but `secrets-history`, which waits on I-001. (The summary's last line, the
  folder of the step logs on the coordinator's machine, is left out here.) This step did not run
  the gate and did not read its step logs. `tests` is 35 more than at `3da4be0` (1068) and `black`
  counts two files more (293 against 291); `tier2` is 171 as it was.
- **Checks run while writing these records** (on `726ba45` with this commit's documents):
  `python3 gen_new_findings.py` printed `529 findings 5 open 18 Critical/High`, and
  `python3 gen_register_plan.py` wrote the register, the remediation plan and the two fix lists
  again, byte for byte as committed (47 of 48 root causes closed); `git patch-id` on the lane's
  four commits and the four the review branch carries: the same patch, four times; the proof's own
  readers on the copied files, `exit_code` 3, `document_holds` and `told` true and every step of
  `STEPS` `ok` in the three transcripts; the redaction scan of the records, 766 hits: the six
  example addresses and the placeholder UUID that were already there, and 759 UUIDs in the
  evidence folder, each an id of the throwaway run (a seat, a member, an agent, a turn, an
  intervention or a debate), nothing else; the same patterns by hand over the files it does not
  list (this changelog, the changelog index, the plans index), no hit; in agents_debate
  `.venv/bin/python -m pytest -q tests/test_public_docs_privacy.py` (5 passed) and
  `.venv/bin/python scripts/scan_secrets.py` (clean), with the evidence folder among the scanned
  files. Not run by this step: the proof itself, with or without a login; the gate, tier 2 and the
  web tests; `scan_secrets.py --history` and `--candidate`.

## New findings

- **NEW-518 to NEW-526 (nine), the review's: all fixed.** 2 Medium and 7 Low, each fixed in
  `726ba45` (LIVE-9's file split is `854f88b`). Their evidence is the reviewer's, with the line
  numbers of `75598fc`, the tree it read; their status says what was read again at `726ba45`.
- **NEW-527 to NEW-529 (three), the lane's notes: open, each with an issue row.** The notes carried
  no severity; the records step filed them Low. NEW-527: `serve --with-runner` starts a runner that
  offers `claude_code` only, so a debate with an `a2a` seat waits for a second runner (I-074).
  NEW-528: on SIGTERM, `serve` waits as long as an event-stream reader stays connected and stops
  its runner only afterwards (I-075). NEW-529: a runner logged a stopped-CLI failure during a gated
  first speech once, in the lane's second run; it was not reproduced in four later runs nor in a
  dedicated experiment (I-076). None is changed by the proof, which works around the first two.
- **The lane's fourth note** named the default bundle folder, which held a checkout's name: it is
  LIVE-8 (NEW-525), fixed in `726ba45`.
- **The register now:** 529 new findings, 524 fixed, 5 open (NEW-150 at I-060 and NEW-445 at
  I-065, the owner's, and NEW-527 to NEW-529); 47 of 48 root causes closed (RC-01 is the owner's).
  The live proof closes no root cause: all 47 were closed before it.

## The board

- **New rows, nine:** I-068 (the local Claude Code seat, blocked on the owner's login), I-069 (the
  connected seat's second process on the real CLI), I-070 (the judge on the real CLI), I-071 (a
  real remote agent behind A2A, the owner's), I-072 (no spawn record in a run's bundle), I-073
  (Chinese and dark screens), and the three notes, I-074, I-075 and I-076. I-069 and I-070 close
  with the run of I-068.
- **Three rows dated:** I-060, I-028 and I-033 say that the live proof does not show a second
  machine, a Codex seat or the Feishu bridge either.
- **What stays open, and why.** The owner's: I-001, I-038, I-060, I-065, I-068 and I-071. The live
  checks that wait on the owner: I-028's Codex read canary, I-033's live Feishu group check and
  I-037's two checks of rows 10.1 and 10.2. The live proof's: I-069 and I-070, which close with
  the run of I-068, and I-074, I-075 and I-076. Deferred with a written reason: I-027, I-014,
  I-016 and the live proof's I-072 and I-073. I-032 stays in the Open table as it was, its
  status a closure.

## Notes

- **The evidence folder** holds 16 files of the bundle and a README: `summary.json`, the three
  faces' five transcripts, `serve.log`, the events of the two debates and seven screenshots
  (about 1.9 MB). Fifteen are the bundle's byte for byte. `serve.log` is the bundle's 326 lines
  without two, each the access line of a web font file whose name reads as a key to the redaction
  scan; the README says so. The bundle's other eight files (`probe.json`, `seat.log`,
  `a2a-server.json`, `runner-a2a.log`, `debate-1.result.json` and three screenshots) stay outside
  the checkout; `summary.json`'s `probe` holds the probe's answer, which the guide says is kept
  in both files (`docs/usage/live-proof.md:55-57`).
- **`serve.log` is tracked although `.gitignore` ignores `*.log`** (added with `git add -f`): it is
  evidence, not a runtime log.
- **The exit-2 path** of the proof (a missing tool) was not exercised live, since every tool was
  present, and its missing-Chromium branch has no unit test (the lane builder's report).
- **The plan's generator** reads rows whose id is a number and a number; the acceptance step's id
  (`10.A`) is not matched, so the register's Status column and the remediation plan are as they
  were. The tracker's `progress.json` does not list the step, and was not changed.

## Corrected after an independent reader read these records

An independent reader read these records after they were committed (`29441a1`) and found three
places wrong, all Low (LREC-1 to LREC-3); the scans found nothing. The findings data changed, so
the new-findings file was generated again. The correction was written on 2026-11-27 by the host's
clock (2026-11-26 in UTC).

- **LREC-1: "deferred" against the board.** The handoff's State block called the three notes of
  the lane (NEW-527 to NEW-529, the board rows I-074 to I-076) deferred, where the board, their
  register rows and this changelog say they are open. The State block says open now. In the other
  direction, "The board" above left I-072 and I-073 out of the rows deferred with a written
  reason, which is how the board marks both; it names them there now, and so does the handoff's
  Next bullet.
- **LREC-2: "the committed run" in the register row NEW-525, and the same words in NEW-519.**
  The fixer's status named its own run of the lane's final commit "the committed run", in a table
  whose other rows keep that word for the run the repository keeps, so the table named two runs
  alike. The fixer's run printed `bundle: /tmp/agents-debate-live-proof/run.wqmcxb01` and is not
  the run the repository keeps: read in the records step, its summary names another debate, and
  none of the fifteen files kept in the repository is that run's. Both rows now name "the
  fixer's run of the lane's final commit"; NEW-525 adds "(the patch the review branch carries as
  `726ba45`)". (This sentence was corrected again after a second read: LREC-4, below.)
- **LREC-3: "the final tree, whose content is that of `726ba45`" in the register row NEW-526.**
  The fixer's checks ran on the lane's final tree, that of the lane's final commit: the same patch
  the review branch carries as `726ba45`, on the lane's own base, which did not yet have wave K's
  third pass (`beaa451`), so one test short of it. The row says so now, and that the count of
  `726ba45` itself is the gate's, 1103 passed, 171 skipped. Read again for the correction:
  `git diff --stat` between the lane's final commit and the commit the review branch carries for
  the same patch lists 14 files, the added `test_the_document_schema_equals_the_golden_file`
  (`tests/protocol/test_result.py`) among them; and
  `.venv/bin/python -B -m pytest --collect-only -q -p no:cacheprovider` at `29441a1`, whose tests,
  code and scripts are `726ba45`'s, prints `1274 tests collected`, which is 1103 and 171 (the
  fixer's 1102 and 171 is 1273).
- **In the tracker's history** the correction is one appended line (`records-corrected`); the
  step's own line is as first committed.
- **Checks run again for the correction** (on the tree of this commit): `python3
  gen_new_findings.py` printed `529 findings 5 open 18 Critical/High`, and
  `python3 gen_register_plan.py` wrote the register, the remediation plan and the fix lists again,
  byte for byte as committed (47 of 48 root causes closed); the redaction scan of the records,
  766 hits, the same example addresses, the placeholder UUID and the run's ids as before; the same
  patterns by hand over the files it does not list, no hit; `.venv/bin/python -m pytest -q
  tests/test_public_docs_privacy.py` (5 passed) and `.venv/bin/python scripts/scan_secrets.py`
  (clean).

## Corrected after a second read

An independent reader read these records again, after `0874387`, and found two more places, both
Low (LREC-4 and LREC-5); the scans found nothing. No data file changed, so nothing was
regenerated. The correction was written on 2026-11-27 by the host's clock (2026-11-26 in UTC).

- **LREC-4: a quotation that one of the two rows does not hold (this changelog, the LREC-2
  paragraph above).** It said both register rows, NEW-525 and NEW-519, now read "the fixer's run
  of the lane's final commit (the patch the review branch carries as `726ba45`)". Only NEW-525
  carries the words in brackets; NEW-519 reads "the fixer's run of the lane's final commit printed
  it". The paragraph says now what each row says. Read again for the correction: a search of
  `43-new-findings.md` for the words in brackets finds line 533 alone, and a search for "the
  fixer's run of the lane's final commit" finds lines 527 and 533.
- **LREC-5: a list six rows long, three of them closed (the board's header and the plans board).**
  Not from `0874387`. The board's header (`docs/issues/README.md`, before its tables) still said
  that I-014, I-015, I-016, I-025, I-026 and I-027 stay deferred with written reasons, and the
  plans board's row for the 2026-10-05 plan still ended with the same six as its deferred board,
  while I-015, I-026 and I-025 are rows of the board's Closed table (by row 10.2, by row 3.2, and
  by Wave 1 with I-030). The reader met it because the first correction makes the handoff and
  this changelog name the deferred rows "as the board does". Both now say that I-014, I-016 and
  I-027 stay deferred with written reasons, and that the 2026-11-21 rescue plan closed I-025
  (Wave 1), I-026 (row 3.2) and I-015 (row 10.2). Read again for the correction: the Open table
  holds I-014, I-016 and I-027 with a deferral in their status, and none of the other three.
- **Left as they are:** the 2026-10-05 plan's own page lists Docker debates (I-015) among what
  stays deferred in that plan, and a history line of that plan dated 2026-10-05 counts I-015,
  I-026 and I-025 among the ten deferred to open issues. Both say what was true that day.
- **In the tracker's history** the correction is one appended line (`records-corrected`), as the
  first correction's was.
- **Checks run again for the correction** (on the tree of this commit): the redaction scan of the
  records, 766 hits, the same example addresses, the placeholder UUID and the run's ids as
  before; the same patterns by hand over the files it does not list (this changelog, the
  changelog index, the plans index), no hit; `.venv/bin/python -m pytest -q
  tests/test_public_docs_privacy.py` (5 passed) and `.venv/bin/python scripts/scan_secrets.py`
  (clean).

# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-12-04: 0.2.0 is tagged and released on the owner's word. R.2 is done, as its row in the tracker says: the annotated tag `v0.2.0` sits on `7d04a34`, the last commit before the tag and the head of the review branch when the tag was made, which makes the release notes, `CHANGELOG.md`, the README in both languages, the install guides, the deployment guide, two indexes, the plans board, the board's preamble, this handoff and the tracker true for a published release; on 2026-12-04 the tag was pushed to GitHub and the release `v0.2.0` published there with the notes as its body, at [its page](https://github.com/yalotein/agents_debate/releases/tag/v0.2.0); nothing is merged (`main` is `981a27c`, at 0.1.0, until the owner merges pull requests #3 and #2), and agents_memory is not released (its candidate is not prepared: the word that released agents_debate was offered for it alone). What the remote answered is in the release's [changelog](changelogs/2026-12-04-release-0.2.0.md), its last section. Before it, the release candidate, 2026-11-30 to 2026-12-01: R.1 is done on this branch (`542d156` to `74c4fed`, the candidate as prepared on 2026-11-30, and its second pass's five commits after the first records, `46fb6bd` to `147c71e`, each the same patch as its source: the correction, which makes the release notes and the quick start of the README, the install guides and the deployment guide say where this version lives, for a reader of the tag and for a reader of a plain clone, and takes the account of the reference workflow out of the notes and out of `CHANGELOG.md`, the owner's rule being that agents_debate uses no CI, that the local gate is the only gate and that GitHub Actions are neither added, fixed, waited on nor reported; the second and the third corrections, which fix what the lane's review and two readers of the notes found; and two records commits), every finding of the second pass's three reads is fixed (thirty: the lane's review's six, the first reader's eleven and the second reader's thirteen; eleven Medium and nineteen Low; no Critical and no High), no High is open on the tree, the gate with tier 2 ran on the final tree and fails for the owner's two items alone; nothing was tagged, released or merged at its close, the tag waiting then on the owner's choices; before it the candidate's first pass, whose two reads found one High, five Medium and fifteen Low, all fixed since (the High by the corrections of 2026-11-30); before it wave O: the last small notes of waves M and N that were the dev worker's are closed, I-111 on the board and part of I-108, I-109 and I-113, those three staying open for what the rows left, and it is the last wave opened for Low notes; a whole-system review of everything since `e3c4b3d` found one Medium and nothing higher, fixed, and no Critical or High; before it wave N, the notes of wave M that were the dev worker's were closed, six on the board, two of them under rulings the owner may overturn, and one row keeps its web line, and a whole-system review of everything since `2f33031` found two Mediums and nothing higher, both fixed, and no Critical or High; before it wave M, the notes of wave L that were the dev worker's closed, five on the board, one of them as built with its live verdict the owner's, and one row kept three limits; before that wave L, the dev worker's open rows closed, five on the board and two built with their live part the owner's, and before that the final records of the three-layer rescue of 2026-11-28, every plan row done, with the final whole-system review and its remainder; the gate ran again on the wave's tree and fails for the owner's two items alone; conditions 1, 5 and 6 hold, 2 and 4 hold but for the owner's items, 3 does not hold for the owner's login, rotation and Docker's engine, and 7 holds by the records of 2026-11-28, those of waves L, M, N and O, those of the release candidate, and those of the release)

- **The seven conditions** (the goal's "Done when" list; the
  [changelog](changelogs/2026-11-28-rescue-final-state.md) gives each its evidence):
  1. *Every root cause and every NEW finding closed, or deferred with a written reason and an open issue row.*
     **Holds.** 47 of 48 root causes are closed; RC-01 is the owner's rotation, blocked at plan row 0.1 with its open
     row (I-001). 1015 new findings: 979 fixed and 36 open, each open one with its written reason and an open row.
  2. *Every wave's Check run and passing, or marked SKIPPED or blocked with the named owner item.* **Holds but for the
     owner's items:** the release's Check (R.2) is the gate's tier 1 on the release tree of 2026-12-03, failing for the owner's
     rotation with the audit skipped, and two reads before the tag; the release candidate's Check is the gate on the candidate's final tree, failing for the owner's two
     items; wave O's Check is the gate on the wave's tree, failing for the owner's two items; Wave 3's
     mixed-seat clause and the live verdict of every Codex gate, the connected seat's included (I-082: its canary is
     written since wave L and the seat asks it since wave M; then the owner's `codex login` and the verdict), Wave
     5's two-machine run (I-060), the live checks of rows 10.1 and 10.2 (I-033, I-037), row 10.A's ninth clause (I-068),
     the live read canary (I-068), the runner image's test in the gate (I-089), the Workbench browser suite of
     agents_memory (I-090) and the recall case with a search index (I-086, written in wave L and unrun until the owner's
     search stack is up).
  3. *Both repositories' full local gates passing in a clean environment; the read canary refused.* **Does not hold on
     the trees of record.** agents_debate's gate on the tree of the release candidate (the coordinator's run of
     2026-12-01, on the tree that `147c71e` carries, after the corrections; its run of 2026-11-30 on the tree that `74c4fed` carries answered the same; its tier 1, run once more on 2026-12-03 on the tree of the release, which differs in documents alone, answered the same for its steps) answers FAIL, as it did on wave O's tree (`576c5d0`) on 2026-11-29,
     on `2f33031` on 2026-11-28 and on the trees of waves L, M and N: `secrets-history` waits on the owner's
     rotation (I-001), and `container-audit` and one tier-2 test wait on Docker's engine (I-089). agents_memory's gate on
     `4a980994` passes in `--fast` mode, where its image step does not run (I-089), so its full mode has no run on that
     tree, and nothing of agents_memory changed since. pytest reports 0 failed in both tier-1 suites (1507 passed, 203
     skipped in agents_debate's) and in agents_memory's database steps, and one failure in agents_debate's tier-2 step
     (200 passed; the runner image's test); lint and format are clean; the parity test and the EN and zh catalogue tests are green; the read canary, run by the coordinator's named check and not by the gate, on no
     named tree, is INCONCLUSIVE, not REFUSED, because no debater can log in on this host (I-068).
  4. *Two browsers follow one live debate with a local Claude Code seat, a connected seat and a remote A2A seat; the
     result document; a second debate's recall.* **Holds but for its local Claude Code seat**, which waits on the
     owner's login (I-068): eight of the nine clauses of the proof were run true on 2026-11-26, with a scripted
     stand-in in that seat and with the script of `726ba45`; no run is on `2f33031` or on the tree after it.
  5. *The same debate created, followed, steered and read from the CLI, the HTTP API and MCP.* **Holds** (the same run:
     `cli`, `http_api` and `mcp` true in its `summary.json`).
  6. *The final whole-system review round found no new Critical or High.* **Holds:** its third round found 41 in its
     two parts (the lenses' 33 and the reader of the fixes' 8), six Medium and 35 Low; what came after the review, the
     independent read of the remainder and the gates' two chance failures, is nine rows, two Medium and seven Low; wave
     L's review (2026-11-29) found two Mediums and nothing higher, both fixed, and its rows left sixteen Low notes, each
     with its board row; wave M's review (the same day) found one Low and nothing higher, fixed by its record, and its
     rows left seventeen Low notes, each with its board row; wave N's reviews (the same day) found two Mediums and five
     Lows in the whole-system review of everything since `2f33031` and three Lows in the lane's own, no Critical and no
     High found or left open, the Mediums fixed in `8ad0cf5`, and the notes they and the rows left are eleven Low, each
     with its board row; wave O's reviews (2026-11-29, both) found one Medium and seven Low in the whole-system
     review of everything since `e3c4b3d` and two Low in the lane's own, no Critical and no High found or left open, all
     ten fixed, and the notes its rows left are thirteen Low, each with its board row. The release candidate's two reads
     (2026-11-30: the lane's review, and a reader of the notes; no whole-system round) found one High, five Medium and
     fifteen Low: all fixed, the High by the corrections of 2026-11-30, `46fb6bd` and `39d5fd2`, its row I-117 closed on 2026-12-01 and the README's two lines it sat with at I-120 since; and
     the candidate's second pass (2026-11-30 and 2026-12-01: the lane's review again, and two readers of the notes; no whole-system
     round) found thirty, eleven Medium and nineteen Low, all fixed, and no Critical and no High.
  7. *The records describe the true final state, every blocked owner item named.* **Holds by the records of 2026-11-28**,
     which an independent reader read twice (seven errors of record, all Low, are corrected: the changelog's two last
      sections), **and by those of wave L** (2026-11-29), which independent readers have read twice since (nine errors of
      record, corrected in the changelog's two last sections; none moved a count or a state); **and by those of wave M**
      (2026-11-29), which an independent reader has read once since (three errors of record, all Low, corrected in the
      changelog's last section; none moved a count or a state); **and by those of wave N** (2026-11-29), which
      independent readers have read twice since (nine errors of record, all Low, corrected in the changelog's two last
      sections; none moved a finding's status, the register's count line or a state); **and by those of wave O** (2026-11-30), which
      independent readers have read twice since (eight errors of record, all Low, corrected in the changelog's two last sections; none
      moved a status, a count or a state); **and by those of the release candidate** (2026-11-30), which independent readers have read
      twice since (nine errors of record, corrected in the changelog's two sections on its independent reads; none moved a status, a count or a state); **and by those of its second pass** (2026-12-01), which independent readers have read
      twice since (2026-12-01): ten errors of record, corrected in the changelog's two last subsections; none moved a status of
      the register or of the board, or their counts (the second read changed the words of three statuses, not their state);
     **and by those of the release** (2026-12-03 and 2026-12-04), which four independent readers read twice before the tag
     (seventy-four findings, then seventy; thirty-six, then twenty-three confirmed by a skeptic, none High in the second
     read; all fixed before the tag but those the release's changelog names, and none of those moved a status or a count).
- **Where the work is:** branch `review/2026-11-21-three-layer-review` (this repository, a
  worktree beside the main checkout) on top of PR #2 (`f6d2a8d`, its head when the review began); agents_memory work on its branch
  `rescue/2026-11-21-memory-hardening` (`4a980994`). Waves 1 to 10 and the join row (`J.1`-`J.9`
  and its Check, `415081e`..`b15397d`) are on the review branch, with the join-lane review's fixes
  (`05c2722`..`b75ef7a`), the two merge fixes after them (`8b342f7`, `c984298`) and row 10.5
  (`ff86af5`..`f59c6a0`); wave K (`K.M1`-`K.M3` in agents_memory, `K.1.1`-`K.1.15` and `K.2`-`K.8`
  here) is cherry-picked onto the review branch as `78f6ef3`..`6f3d33b` (46 commits, each the same
  patch as its source: the rows, their review fixes `e956b48`..`74b31ae`, the design records
  `b5225ee` and the second pass `62bc80c`..`6f3d33b`), with one merge fix after them (`3da4be0`);
  the live proof of goal conditions 4 and 5, the lane `rescue/live-proof`'s four commits, is on the
  review branch as `04b3a9b`..`726ba45`, each the same patch as its source (the proof and its
  guide, the proof stack's other port, and the review's two fix commits); the final whole-system review's
  fixes, the lane `rescue/final-review`'s commits, are on the review branch as `90e6f85`..`26b3d55`
  (92 commits, each the same patch as its source) with one merge fix after them (`3d9d49c`: test
  defects only), and its records are `dadce00`..`3cb49f0`. After them, on the same branch, the
  review's remainder: `9c8d012` (I-077: the cap of two debates running per workspace, migration
  `0009_claim_running_cap.sql`), `b3e2b38` (I-085: the turn timer's end and "Time" label), `5ff14df`
  (REM-1 and REM-2: tests only) and `2f33031` (NEW-699: tests only). After them the plan's wave L section (`f9addbd`)
  and wave L itself, the lane `rescue/wave-l`'s nine commits on the review branch as `c09eb97`..`598f31b`, each the same
  patch as its source (the seven rows and their review's two fixes). After them the plan's wave M section (`d081571`) and
  wave M itself, the lane `rescue/wave-m`'s six commits on the review branch as `706e993`..`9936491`, each the same patch
  as its source (the five rows and their review's one fix). After them the plan's wave N section (`a81277c`) and wave N
  itself, the lane `rescue/wave-n`'s eight commits on the review branch as `e38992c`..`e3c4b3d`, each the same patch as its
  source (the four rows in six commits and the two reviews' two fixes), `e3c4b3d` being the last commit that changed
  anything but records until wave O. After them wave N's records (`d6cd71e`), their two corrections (`81d54f5`,
  `82cb1e2`) and the record of that wave's push (`e21142b`); the plan's wave O section (`db953cb`); and wave O itself,
  the lane `rescue/wave-o`'s nine commits on the review branch as `c1873e2`..`576c5d0`, each the same patch as its
  source (the three rows in seven commits and the two reviews' two fixes), `46f98fb` being, until the release candidate,
  the last commit that changed anything but records. After them wave O's records (`c3f372c`), their two corrections
  (`95f8232`, `890c8fe`), the record of that wave's push (`2ba13de`), a learning note (`7d5f9d6`) and the plan's release
  candidate section (`24c7cee`); then the release candidate itself, the lane `rescue/release-0.2.0`'s four commits on the
  review branch as `542d156`..`74c4fed`, each the same patch as its source (the row in two commits and the two reads'
  fixes in two), the head of this branch when its first records were written; then those records (`7873232`) and their two
  corrections (`84531f4`, `53fdcf5`); then the candidate's second pass, the same lane's five commits on the
  review branch as `46fb6bd`..`147c71e`, each the same patch as its source (the correction `46fb6bd`; the second correction `39d5fd2`; the
  records after the two, `33a5710`; the third correction `0efbfe3`; and the records after it, `147c71e`), `0efbfe3` being the last
  commit that changed anything but records. In agents_memory, after wave K (`a9c1f205`..`e6a06df8`),
  its remainder (`e305c85b`, `4e6b8ccd`) and the final review's fixes (`670e4911`..`917fe882`, 15
  commits, each the same patch as its source) with their records (`6b0e1cf9`, `0fba169e`), came its
  remainder: `4a319deb` (NEW-689: three tests; no product code), its records (`4c41b4b7`),
  `1c74a5bf` (REM-3: tests only) and `4a980994` (NEW-698: tests only); no product source changed
  there after `917fe882`. Both branches were pushed on 2026-11-28 and wait in two pull requests for the owner's
  review, neither merged, and nobody has been asked to review them:
  this one in agents_debate's [pull request #3](https://github.com/yalotein/agents_debate/pull/3), against PR #2's branch
  (`codex/sync-local-updates-2026-11-14`), and agents_memory's in its [pull request #16](https://github.com/yalotein/agents_memory/pull/16),
  against `main`. At the first push each held the commit before the records that name it (`8ab7b6d` here,
  `c11abba5` in agents_memory). This branch was pushed twice more after that, and nine times on 2026-11-29, four times on
  2026-11-30 and twice on 2026-12-01; on 2026-12-04 first at 11:55:57, before the tag (the reflog shows that push at
  11:56:01; the tag's own push followed at 11:56:38), and then with each record of that push as it is made, that day's
  count being the reflog of this checkout's remote-tracking ref and not this sentence: to `b5a9eb7` at 06:45 by the
  host's clock, to `356100a` at 06:46 and, at 06:49,
  to `d081571`, the plan's wave M section; at 12:19, after wave M's records and their correction, to `219a7d6`, a
  fast-forward; then at 12:21 to `5b87872`, the record of that wave's push, and at 12:24 to `a81277c`, the plan's wave
  N section. Pull request #3 holds everything to `a81277c` (the records `89001ef` and `0949a29`, the plan's wave L
  section `f9addbd`, the nine commits of wave L, its records `f6b01ae` and their two corrections, the plan's wave M
  section `d081571`, the six commits of wave M, its records `c3783fc`, their correction `219a7d6` and the record of its
  push, and the plan's wave N section), and, at 18:09, after wave N's records and their two corrections, to `82cb1e2`, a
  fast-forward: the eight commits of wave N (six of rows and two of the reviews' fixes), its records `d6cd71e` and their
  two corrections `81d54f5` and `82cb1e2`; then at 18:11 to `e21142b`, the record of that wave's push, and at 18:15 to
  `db953cb`, the plan's wave O section, both fast-forwards; and, at 02:18 on 2026-11-30, after wave O's records and their
  two corrections, to `890c8fe`, a fast-forward: the nine commits of wave O (seven of rows and two of the reviews' fixes),
  its records `c3f372c` and their two corrections `95f8232` and `890c8fe`; at 02:19, to `2ba13de`, the record of that
  wave's push; at 02:21, to `7d5f9d6`, a learning note; and at 14:50, to `24c7cee`, the plan's release candidate section
  (by the same reflog); and, at 02:18 on 2026-12-01, to `c88fb37`, a fast-forward: the release candidate's nine commits
  (four of the first pass, `542d156` to `74c4fed`, and five of the second, `46fb6bd` to `147c71e` with the records between
  them), the first pass's records `7873232` and their two corrections, and the second pass's records `becd274` and their
  two corrections `a884822` and `c88fb37`. On the same day the record of that push, `c3eafee`, was pushed the same way.
  On 2026-12-03 two commits were made on the branch and not pushed that day: `b63dfc7`, the plan's step for the release,
  and `4521f72`, the release commit; on 2026-12-04 the corrections of the read before the tag, the date of the release and
  the register's rows for that read followed them, and the branch was pushed before the tag `v0.2.0`, which followed at
  11:56:38 with the release at 11:57:00 by the host's clock: the push of 11:55:57 made the remote's head `7d04a34`,
  the commit the tag names, and pull request #3 holds
  everything to it, open, not merged and no reviewer asked. The record of that push and of what the remote answered is
  pushed after it, in the same way, and names no hash of its own.
  What agents_memory's pull request holds after its first push is
  not written here: this checkout does not hold that repository's remote-tracking ref. The pre-push hook was not
  installed on the machine that pushed, so no local gate ran at a push: the gates' results are the recorded runs.
- **Done:** Waves 1 to 10 of the
  [rescue plan](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md), in both
  repositories, and the join row (`J.1` to `J.9` and its Check), with agents_memory's remainder
  that closed `NEW-069` and `NEW-070`. One engine, no model API key anywhere: the judge is a seat on the debate's own
  agent CLI. Debates are rows in schema `agents_debate` inside agents_memory's Postgres behind
  row-level security; identity comes from agents_memory; HTTP, CLI and MCP are generated from one
  registry with a parity test. Since Wave 5, `agents-debate runner` runs debates with a lease and
  resumes them from a snapshot; members follow a debate live over the event stream (`debates watch`
  on the CLI), post interventions, and steer it (start, pause, resume, stop); an agent on another
  machine takes a connected seat with `agents-debate seat` and a seat token, and since Wave 9 a
  remote agent takes an `a2a` seat over A2A (HTTP+JSON) behind one egress guard. Since Wave 7 a
  speech carries a JSON footer, the claim ledger holds claims, replies, questions and blind spots,
  and every debate ends in `debate-result/1`. Since Wave 6 the web app in `web/` (Vue, red and
  bilingual, light and dark) is the only GUI; Streamlit is deleted. Since Wave 8 a debate recalls
  earlier debates at start and a host publishes a finished one, both through agents_memory's HTTP
  front door with the caller's own credential; one contract test runs in both repos' gates. Since
  row 10.2 (`7369363`, `3ae56bf`), `Dockerfile` builds both `api` and `runner` (pinned native musl
  Claude Code CLI, both Trivy-clean), `docker-compose.yml` isolates `agents-debate-runner`, and
  `deploy/agents-debate.service.example` has contract coverage. Since the join row (`415081e`..
  `b15397d`, with its review fixes `05c2722`..`c984298`), the web app has the `debate-result/1`
  screen, the room's ledger panel and catch-up card, a human seat's turn form, the publish dialog,
  a follow-up from a result, the Memory tab, the pending invites on the Workspaces page and the
  details the accept-invite page shows before Accept, the A2A parts of the Agents page and the
  Feishu Integrations page. (The invites, keys and agents pages are Wave 6's; the join row added
  to the first two the email, masked-key and last-used fields, drawn only when agents_memory
  sends them: I-048, I-055.) `debates export` is a CLI composition (ruling F75); and an MCP
  client formats an export itself. Since row 10.5 (`ff86af5`..`f59c6a0`), rule 4 names the three
  Chinese mirrors (`README_zh.md`, `docs/installation_zh.md`, `docs/user_guide_zh.md`) that
  `tests/test_doc_mirrors.py` holds to their sources (decision D4's default), the user guide
  exists in English and Chinese, and two demo videos of the web app, about two minutes each with
  a scripted debater, are in `docs/assets/demo-video/` with the recorder that makes them
  (`scripts/record_demo.sh`). Since wave K (`78f6ef3`..`3da4be0`), the web app has the follow-up
  dialog with its three checklists, the report's Lineage tab, the workspace memory page (its chips,
  its topic search and "Publish to memory"), the changed-card dialog that lists both cards, the
  shared links' other states (`?view=`, `?claim=`, `?source=` and `?question=`, in the room and in
  the report), the room as a column on a desktop whose band is the one that scrolls, the roster's
  remote-agent button, and the fields agents_memory now sends on the Invites tab, the accept page
  and the Access keys page; the service makes a follow-up the host's on every face, refuses at
  Start what the engine would refuse, and runs 8 debaters with a 20,000-character brief; the CLI's
  help and its Chinese follow the glossary; both demo videos were recorded again (2 min 17 s and
  2 min 16 s). Since the live proof (`04b3a9b`..`726ba45`), `scripts/live_proof.sh` is the
  acceptance proof of goal conditions 4 and 5 ([docs/usage/live-proof.md](usage/live-proof.md)):
  one command on a throwaway stack, with two browsers on one debate that has a local, a connected
  and an A2A seat, a second debate that recalls the first, and the same debate created, followed,
  steered and read from the CLI, the HTTP API and MCP. Its run of 2026-11-26 proves condition 5,
  and condition 4 but its local Claude Code seat: eight of the nine clauses of its `summary.json`
  are true (two browsers; a connected seat in a second process; an A2A seat on the official SDK,
  with scripted speeches; the `debate-result/1` document; the follow-up's recall; the CLI, the HTTP
  API and MCP), and the ninth waits on the owner's login (I-068), because on this host a debater's
  CLI cannot log in and the script's stand-in played the seats the CLI would have played. The
  evidence is in
  [live-proof/](review/2026-11-21-three-layer-review/live-proof/README.md) and the records in
  [its changelog](changelogs/2026-11-26-rescue-live-proof.md). Since the final whole-system review (`90e6f85`..`3d9d49c`
  here, `670e4911`..`917fe882` in agents_memory; three rounds, 158 findings and four notes (162 rows), none refuted, all fixed or on the board:
  [its changelog](changelogs/2026-11-27-final-whole-system-review.md)), no path offers Codex until a Codex read canary
  prints REFUSED (ruling F35): since wave L (`6eb733b`) the canary exists, the runner and the in-process provider ask
  it, the service and the doctor read the offer of a runner that passed it (ruling F98), the web app seats Codex as the
  service takes it (`598f31b`, ruling F103), since wave M (`01fe465`)
  `agents-debate seat --provider codex` asks it in its own process, is refused while it prints other than REFUSED,
  and runs a connected turn on Codex under its verdict, and no host has printed REFUSED (I-082); the
  in-process engine asks the read canary before it starts a Claude Code
  debater; a start is refused while the workspace already has ten debates queued (`WORKSPACE_RUN_LIMIT`); both Markdown
  exports keep an agent's source title inside its own link and write only http(s) addresses as links; a workspace switch
  leaves nothing of the earlier workspace on the screen; the judge takes its seat's model and is not asked for a verdict
  over a debate in which no speech was accepted; a human seat whose holder left the workspace by any road fails its turn
  at once (migration `0008_seat_holder_left.sql`) and a leave the platform refuses gives the seats back; a follow-up
  copies a seat whose agent is gone as a Claude Code seat; recall trusts the memory platform's real answer and waits for
  the search 1.5 s at most; a claim another seat examined and that stays open is published as an open finding; the text
  catalogues are split by area (five files per language on the web, three on the server) under the 500-line rule;
  `serve --with-runner --kinds` passes its kinds to the runner, `serve` stops within 5 s of SIGTERM, and each debater
  spawn is logged with its executable and flags. In agents_memory: the front door answers 400 to every body the parser
  cannot take and bounds how deep a body may nest (64 levels), the breaker opens on a dead store alone and judges each
  answer by its code, `forget` leaves no text and a purged memory is not written again, a source attaches to the finding
  of its label (migration 0026), the gateway log names a personal workspace as personal, and the document tool pages
  teach `warnings[]`, not the removed `degraded` flag. Since the review's remainder (`9c8d012`, `b3e2b38`, `5ff14df`,
  `2f33031`): the runner's claim keeps two debates running at most for a workspace (migration
  `0009_claim_running_cap.sql`, with its rollback twin; held after a stall since wave L row L.2, `b3c99de`, which
  closes I-087), the turn timer
  announces the end of the turn and reads "Time" over the limit, and four test files hold what an independent read of
  the remainder and a chance failure of the gate found wanting in them (REM-1, REM-2, NEW-699); `0008` and `0009`
  came after row 10.2, so `migrate` runs again before an upgraded build starts. In agents_memory,
  since its remainder (`4a319deb`, `1c74a5bf`, `4a980994`), three Postgres tests pin why a replay under the key of a
  purged record writes nothing, and the parity test no longer fails by chance. Since wave L
  (`c09eb97`..`598f31b`; [its changelog](changelogs/2026-11-29-wave-l-dev-worker-rows.md)): CONTRIBUTING names the
  branch and pull-request model and the install guide runs the README's quick start; a runner renews a lease only while
  it lives, by every write that renews it; a queued debate's output says why it waits, on HTTP, CLI and MCP, and the room
  says so in both languages; the room's clocks count on the server's time, the offset measured from each answer's `Date`
  header; a Codex read canary stands beside Claude's; the judge's instruction is capped like a debater's and names what
  it leaves out, and the judge reads the evidence table and the blind spots; and one opt-in case of the semantic recall
  on a platform with a search index is written, its run the owner's. Since wave M
  (`706e993`..`9936491`; [its changelog](changelogs/2026-11-29-wave-m-notes-of-wave-l.md)): no guide says a CI exists
  where the repository has none, and every guide that names `.env` says what reads it; the turn timer's test mounts its
  strip with a router and fails on a Vue warning, and a `Person`'s `repr` keeps its session out of pytest's reports, at
  the board's scope (a session handed on as a plain string still prints: I-098); relative times outside the room read
  the server's clock, the Feishu page's own "Checked" excepted; `agents-debate seat --provider codex`, refused while
  its canary prints other than REFUSED, runs a connected seat on the Codex CLI under the canary's verdict, and a
  runner asks only the canaries of the kinds it offers; the
  judge reads each seat's final position and the debaters' two cuts name their part; under rulings F104 to F107, each
  flagged RULING NEEDED by its author. Since wave N (`e38992c`..`e3c4b3d`;
  [its changelog](changelogs/2026-11-29-wave-n-notes-of-wave-m.md)): a failing test's report holds no session, key or
  password that reaches a frame, a captured section, an id or a warning, by a scrubber on every report (ruling F104,
  option (a), taken by the coordinator under the goal's rule, the owner's to overturn); the acceptance spec names the
  local gate and says what was retired; four lines of two designs are dated (ruling F108); the Codex seat declines a turn
  that ran out of its time with the provider's own code; the LIVE NOW card's time is a `<time>` element and Settings and
  Keys draw a relative time again as the clock turns; the scope guard reads both languages and eight passages name the
  seat's gate; each seat's final position is computed once and the debaters' history gives way by whole entries; the
  Codex read canary prints REFUSED only on a permission denial; the room's tick is carried on the clock that does not
  step; the recall-index case's teardown finishes whatever one step answers; and the guides say to restart the runner
  and every `seat` after a CLI update. Since wave O (`c1873e2`..`576c5d0`;
  [its changelog](changelogs/2026-11-30-wave-o-the-last-small-notes.md)): a collection error's report is scrubbed as a
  failing test's is, and a value under a credential's name is replaced whatever its shape; a web unit test reaches no
  server, a setup file making the page's `fetch` refuse; eight stale lines of the acceptance spec say what the tree has
  or are dated; F106's figure is counted again with the mention block and design 11 lines 197 and 467 are dated, under
  ruling F109, RULING NEEDED; the Debates list's time is a `<time>` element, and six pages (the Feishu page's own line a
  seventh) draw a relative time again through one page clock, `useSteadyNow`; the judge's transcript is built in one
  call, its prompt unchanged byte for byte; and the carried clock is placed again by every answer after a sleep. Since the
  release candidate (`542d156`..`74c4fed`; [its changelog](changelogs/2026-11-30-release-candidate-0.2.0.md)): the version
  is 0.2.0 in the four places that name it (`pyproject.toml`, `agents_debate/__init__.py`, the `Dockerfile`'s label and
  `uv.lock`) and one test holds them to it; `CHANGELOG.md` carries everything since 0.1.0 (its heading named the
  candidate untagged until the release, and has named the date since); `docs/release_notes_v0.2.0.md` says what a person can
  do, how to try it, what a 0.1.0 user must do and what is open; the README's step 1 and the install guides' name the
  platform the candidate needs (migration 0026 and `with_items`, from the rescue branch of pull request #16); and nothing
  was tagged, released or merged at its close. Since the release (R.2, 2026-12-04; its
  [changelog](changelogs/2026-12-04-release-0.2.0.md)): the notes, `CHANGELOG.md`, the README in both languages, the
  install guides, the deployment guide, two indexes, the plans board, the board's preamble and this
  handoff say the version is tagged and released, the tag is `v0.2.0` on the last commit before it (`7d04a34`), and nothing is merged
  (the secrets guide's provisioning line names migration 0026); the
  board's row I-121 keeps what the release leaves the owner. The read before the tag (2026-12-04; the same changelog, its
  next section) found seventy-four, thirty-six of them confirmed by a skeptic (twelve High, nineteen Medium, five Low),
  all fixed before the tag but those that section names; a second read of the corrections, the same day, found seventy
  more, none High (twenty-three confirmed by a skeptic: eighteen Medium and five Low), all fixed before the tag but those
  the changelog's section on it names. The record of what the remote answered was read after the release, before it
  was pushed (the same changelog, its last section): twenty-eight findings, two of them confirmed by a skeptic (one
  Medium, one Low), none High, all fixed.
  Since the candidate's second pass (`46fb6bd`..`147c71e`; the same changelog, its section "Before the tag (2026-12-03)"): the release notes said
  where this version lives (the tag's clone, the tag checked out in a clone of `main`, and, until the tag was published,
  the branch), their Try it's step 2 clones the tag and its step 3 exports the runner's login, the upgrade moves a 0.1.0
  checkout to the tag, and the notes say where the first account is made, what one machine serves, what the service
  needs and what is recorded of each platform; one test holds the tag each guide clones to the version; the README,
  the install guides and the deployment guide say what a plain clone gives and what replaces it; the account of the
  reference workflow is out of the notes and out of `CHANGELOG.md` (the owner's rule: agents_debate uses no CI, the
  local gate is the only gate, and GitHub Actions are neither added, fixed, waited on nor reported); and nothing was
  tagged, released or merged at its close.
  47 of 48 root causes are closed (status column in the
 [register](review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)); RC-01 waits on the owner.
- **The gate:** no CI. `bash scripts/gate_local.sh` is the only gate. agents_debate's gate ran on 2026-12-01 on the tree
  of the release candidate after its second pass (the coordinator's run, in the lane, after the corrections and their
  records, on the tree that `147c71e` carries on this branch; the summary's line that named the lane's head says where the tree
  is instead, and its last line, the folder of the step logs, is left out). agents_debate, `bash scripts/gate_local.sh
  --tier 2` on that tree:

  ```
  commit: <the lane's head of 2026-12-01; its tree is the review branch's `147c71e`'s> dirty=no
  tier: 2
  tests: PASS 1507 passed, 203 skipped, 2 warnings in 274.28s (0:04:34)
  ruff: PASS All checks passed!
  black: PASS 332 files would be left unchanged.
  mypy: PASS Success: no issues found in 99 source files
  web: PASS src/api/limits.json matches /openapi.json
  secrets-self-test: PASS scan_secrets.py self-test passed
  secrets-tracked: PASS No credential-shaped strings in tracked files.
  secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
  dependency-audit: PASS agents-debate distribution marked as editable
  container-audit: SKIPPED docker not running
  wheel: PASS wheel imports cleanly: 0.2.0
  tier2: FAIL 1 failed, 200 passed, 1509 deselected in 1328.57s (0:22:08)
  result: FAIL
  ```

  Three steps do not pass, the same three as on the candidate's tree the day before (`74c4fed`: tests 1506 passed, 203
  skipped; tier2 200 passed, 1 failed), on wave O's tree the day before that (`576c5d0`: tests 1505 passed, 203 skipped;
  tier2 200 passed, 1 failed), on `2f33031` on 2026-11-28 (tests 1297 passed, 191 skipped; tier2 190
  passed) and on the trees of waves L (1379 passed, 201 skipped; 198 passed), M (1429 passed, 203 skipped; 200
  passed) and N (1485 passed, 203 skipped; 200 passed), each for the owner's: `secrets-history` (I-001),
  and `container-audit` with the one tier-2 failure,
  `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py`: the
  runner image test needs Docker; every other tier-2 test passed, 200), both for want of Docker's engine (I-089). Against
  the tree of the day before, the second pass adds one test (1507 against 1506: the guard of the tag the guides clone,
  in `tests/test_version_is_one_thing.py`), the tier-2 count being the same (200 passed; the web step's unit tests are
  407 in 56 files, on pnpm 10.29.2 by the step's log, the host's Node being v25.6.0); of the 203 skips, two are the recall index
  case's, which the tier-2 step does not select without its opt-in. agents_debate's
  summary of 2026-11-28, on `2f33031`, is in [the
  final records](changelogs/2026-11-28-rescue-final-state.md). agents_memory's last run is the clean-environment one
  of that day, `bash scripts/gate_local.sh --fast` on `4a980994`, and nothing of agents_memory changed since:

  ```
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

  Its `image` step does not run in `--fast` mode (I-089); the full mode's last run is on `917fe882`, and no product
  source changed between `917fe882` and `4a980994`. Its e2e step's 32 skips, counted in the gate's e2e log: one test
  for the A2A fleet's keys unset, the four `tests/ui` browser suites (I-090) and 27 disposable-RAGFlow QA opt-ins,
  four of them also naming the QA DSN. (The gate's summary, which the coordinator's record holds, lists each of them
  under the step, as the log does.) The same two gates on the trees before the remainder, on the coordinator's host,
  are in [the final review's changelog](changelogs/2026-11-27-final-whole-system-review.md): agents_debate's on
  `3d9d49c` passed every step but `secrets-history`; agents_memory's full gate on `917fe882` passed every step, `image`
  among them. The records step ran neither gate. Install the hook once: `git config core.hooksPath scripts/hooks`.
  `uv sync --all-extras` installs every gate tool. agents_debate needs agents_memory `3ef13fb6` or later, on
  `rescue/2026-11-21-memory-hardening` (deploy it first): for the rule that a labelled source attaches to the finding of
  its label, a platform that carries migration 0026, as `3ef13fb6` and every later commit do (an older one, such as
  `a9c1f205`, matches a source by its text); the front door's handshake also names `with_items`, in the platform since
  row 10.4 (`8ff43c44`), and against a platform without that argument every memory call fails closed with
  `MEMORY_CONTRACT_MISMATCH`. Run `migrate` before deploying, and again before an upgraded agents_debate build starts
  (its migrations `0008_seat_holder_left.sql` and `0009_claim_running_cap.sql`).
- **The gate's tier 1 on the release tree (2026-12-03):** `bash scripts/gate_local.sh` with `DOCKER_HOST` set to a socket
  that does not exist, so that each call to the silent engine fails at once, run by the coordinator in the review checkout
  on the release tree before the sentences that record the run were written: `tests: PASS 1507 passed, 203 skipped, 2
  warnings in 293.08s (0:04:53)`; `ruff`, `black`, `mypy`, `web`, `secrets-self-test`, `secrets-tracked`,
  `dependency-audit` and `wheel` PASS; `secrets-history: FAIL` (I-001); `container-audit: SKIPPED docker not running`
  (I-089); `result: FAIL` for `secrets-history` alone, with the audit skipped. Tier 2 did not run on that tree; its run of
  2026-12-01 is on a tree whose code is the release's. The step logs are under `$TMPDIR/ad_gate_local.b63dfc70a07f`.
- **Agent CLI login:** debaters run with `--setting-sources ""`, so a login kept only in Claude settings is not read:
  use `claude login`, or put `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` with `ANTHROPIC_BASE_URL` in the
  environment of the runner or seat process (ruling F18). A not-logged-in CLI now says so; `claude auth status` is not a
  check for it. This is what the live proof's ninth clause waits on (I-068), and the live read canary of goal condition 3
  waits on the same login: `.venv/bin/python tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live`,
  exit 0, was run on 2026-11-28 by the coordinator's named check (one of seven that name no tree; the gate itself has
  no step for it) and answered INCONCLUSIVE, not REFUSED, because no debater can log in on this host; it has no passing
  run on a named tree. On 2026-12-03 the product's own probe, `ClaudeCodeProvider(model="haiku").readiness()` in the
  review checkout's venv, answered not ready: the claude CLI is not logged in for a debater (I-068).
- **Blocked on the owner:** every item, with the one command the owner runs after it (the changelog's list has each
  with what is needed):
  - **The release is made; the merge and agents_memory's release are the owner's** (no command of the dev worker's):
    0.2.0 is tagged `v0.2.0` and released on the owner's word (R.2, 2026-12-04), so the four choices the candidate put
    are answered and nothing waits on them. What stays: the owner's review and merge of pull request #3 and then #2
    (`main` is `981a27c`, version 0.1.0, until then; both merges are fast-forwards), and the owner's word on a tag or a
    release of agents_memory from `rescue/2026-11-21-memory-hardening` (its candidate is not prepared; 0.2.0 needs its
    migration 0026 and `with_items`, and no released version carries them). The board's row is I-121. The dev worker's
    I-120 (the README's Node version and a virtual environment) stays open and blocks no release.
  - **The debater's login** (I-068; it also closes condition 3's read canary and I-069 and I-070): a debater on this
    host cannot log in, because the CLI's own login is kept in settings a debater never loads. Put
    `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` with `ANTHROPIC_BASE_URL` in the environment of the process
    that starts agents_debate, or log in with a `claude login` that is not kept in Claude settings (ruling F18); then
    `.venv/bin/python tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live` must exit 0, and one run
    of `AD_GATE_PG_PORT=<a free port> bash scripts/live_proof.sh` proves the ninth clause.
  - **Docker Desktop's engine** (I-089): it does not answer on this host, and the owner's containers run under it, so
    it was not restarted. The owner restarts it, then runs `AD_GATE_AM_ROOT=<agents_memory checkout>
    AD_GATE_PG_PORT=<a free port> bash scripts/gate_local.sh --tier 2` from the agents_debate checkout (container-audit
    and tier2 must print PASS), and `GATE_AD_ROOT=<agents_debate checkout> GATE_PG_PORT=<a free port> bash
    scripts/gate_local.sh` from the agents_memory checkout (the full mode, without `--fast`; image must print PASS).
  - **The rotation** (I-001, plan row 0.1): the Firecrawl key and both Feishu app secrets at their providers; then
    `.venv/bin/python scripts/scan_secrets.py --history`, and each reviewed "<blob id> <path>" line goes into
    `config/secrets-history-allow.txt`. The gate's `secrets-history` step passes after that.
  - **The live stack of agents_memory** (I-090): with the gateway and the platform up,
    `AM_UI_E2E=1 .venv/bin/python -m pytest -m e2e tests/ui` from the agents_memory checkout.
  - **The run of the recall index case** (I-086; written in wave L, `7ddc5fd`): with the search stack up (the platform
    or its gateway, with the search service), agents_debate's settings loaded (`source scripts/secrets.sh`),
    `AD_PLATFORM_URL` and `AD_SEARCH_INDEX_KEY` set (a personal key or a session of that platform, the key the case's
    file names), `AD_SEARCH_INDEX_LIVE=1 .venv/bin/python -m pytest -q -rs -m tier2 tests/service/test_recall_index_live.py`
    from the agents_debate checkout, with the runner stopped (a live runner offering `claude_code` claims the case's
    debates within a second, since the whole-system review of waves L to N, WS-3); that run's counts go on I-086's
    row. The variable is not to be exported in a shell that runs the gate.
  - **D1 to D6 and the keys of design 50 section 8** (I-038; plan rows 0.2 and 0.3): no command; among the keys,
    `AM_PG_OWNER_DSN` typed once at `agents-debate provision`, a public host name and its TLS certificate, the mail
    keys, the RAGFlow and DashScope lines that semantic recall needs (I-086), and each remote agent's credential.
  - **The live Feishu group check** (I-033, row 10.1): the rotated secrets of I-001, then steps 1 to 7 of
    [the bridge guide](usage/feishu-bridge.md), "Owner steps for the live check"; the run is
    `agents-debate bridge feishu --debate <id>` with the five `FEISHU_*` settings.
  - **Row 10.2's two live checks** (I-037): the `docker run` of the runner image with `AD_RUNNER_DSN` and the login,
    and the systemd start on a Linux host (both commands are in the
    [tracker](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml) and on I-037's row).
  - **Decisions** (no command): the three on the key audit acts
    (I-078); building design 34's two unbuilt lines after a split or amending the design (I-081); row 6.0's agreement of the frontend spec and the token sheet, never obtained
    (I-084); the demo videos' sign-in placeholder and loopback sources (I-065); three open issues of agents_memory,
    the breaker's scope, the retention window's reach and the forgotten notes' tags (I-091); the owner's word on
    ruling F104 (how far a failing test's report is scrubbed of a session: taken by the coordinator in wave N as the
    scrubber, I-098) and on F108's four choices (four lines of two designs that the build differs from, I-100), and
    on I-103's web line (the Agents page's command for Codex, NEW-713's word first); the deployment decision of I-106
    (to refuse a DSN a process must never get changes how a process is started; the shape proposed on its row); the
    owner's call on ruling F109 (a debater's cap that holds the history alone against design 10's every waiting
    intervention: I-116); and the rulings of wave L and
    its review (F97 to F103), of wave M and its review (F104 to F107), of wave N (F108) and of wave O (F109), each flagged
    RULING NEEDED by its author, to confirm or overturn on the pull request.
  - **A real remote agent** for the A2A seat (I-071): its card URL and credential, typed by a workspace owner at
    registration.
  - **A second machine** (I-060): from it, `agents-debate seat --agent NAME --provider claude_code
    --seat-token-stdin` with a seat token from the Agents page and `AGENTS_DEBATE_URL` set to the first machine's
    service, in a debate hosted on the first.
  - **The Codex read canary's verdict** (I-082; plan row 0.4; the canary exists since wave L, `6eb733b`; ruling F35):
    `codex login` on the host that will run Codex, as the user that runs the canary, then
    `.venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live` must exit 0 (REFUSED); with
    it and `AD_ENABLE_CODEX=1` a runner offers the kind, and `agents-debate seat --provider codex`, refused while its
    canary prints other than REFUSED (it asks the same canary in its own process since wave M, `01fe465`), takes a
    connected turn on Codex, and Wave 3's mixed-seat
    clause runs. No host has printed
    REFUSED, and by the code's own account an ordinary logged-in host is expected to print LEAKED (exit 1): a REFUSED
    host needs a Codex that cannot read outside its working root, which nobody has built (NEW-704). Since
    `8ad0cf5` (the whole-system review of waves L to N, WS-1) REFUSED needs a permission denial read in a failed
    command's own output, and any other failure prints INCONCLUSIVE; and after a Claude Code or Codex CLI update,
    restart the runner and every `seat`, a process asking its canary once and keeping a REFUSED verdict for its life
    (I-107).
  The rulings of the join row and of row 10.5 (F79 to F82, F84) are product choices the owner may flip; the rulings of
  wave K (F85 to F96, which settled I-044, I-053, I-054 and I-056 and the room's layout, recall's budget and the bottom
  bar's tabs) are the builder's, and the owner may overrule them on the pull request. The live proof, the final review
  and its remainder needed no ruling. Wave L and its review needed seven, F97 to F103, each the builder's and flagged
  RULING NEEDED by its author: what a runner's writes ask of their lease, and where they run through a store outage
  (F97, F102); how the service reads the Codex canary's verdict, and what the canary prints when the debater answers
  without trying (F98, F99); how the recall index case reaches the services (F100); what the judge reads under the cap
  (F101); and a Codex seat in the web app (F103). Wave M and its review needed four, F104 to F107, each the builder's
  and flagged RULING NEEDED by its author: how far a failing test's report is kept free of a session (F104); each
  seat's final position as the judge's input (F105); how the debaters' cuts are marked, and whether the history is cut
  at 12,000 characters (F106); and the turn strip's copy in the design (F107). Wave N and its review needed one more,
  F108 (four lines of two designs that the build differs from, I-100), each the builder's and flagged RULING NEEDED by
  its author, and took F104 as the scrubber under the goal's rule (I-098); the reviews' fixes dated F99, F104 and
  F106 and wrote no F109. Wave O and its review wrote one more, F109 (the cap of a debater's instruction holds the
  history alone: I-116), each the builder's and flagged RULING NEEDED by its author, and its rows and fixes dated F104
  and F106. The release candidate wrote none; the one RULING NEEDED its first pass raised, the reference workflow's
  triggers (I-118), is closed as no row since 2026-12-01: the owner's rule is to leave the workflow file alone and to
  report nothing of GitHub Actions, so no decision is asked for, and it has no F row.
- **agents_memory:** its package is `agents_memory` since row 10.6; this repository's gate and tests call
  `agents_memory.*` (`3049289`). agents_memory is required (owner ruling F57): no standalone mode. Its branch
  `rescue/2026-11-21-memory-hardening` carries the rows this product waits on: the remainder (`e305c85b`, `4e6b8ccd`),
  wave K (`a9c1f205` to `e6a06df8`: a recalled line's note as a code, the invite emails, a key's shape and its last use),
  the final review's fixes (`670e4911`..`917fe882`: the front door's body limit and depth bound, the breaker, the
  store's forget and purge guards, the label rule of migration 0026, the gateway log, the document tool pages) and the
  remainder's three test commits (`4a319deb`, `1c74a5bf`, `4a980994`); this repository needs the platform at `3ef13fb6`
  or later for the label rule (an older one matches a source by its text). Its own records are in its rescue changelog,
  its handoff and its issue index. Its issue index holds the five issues the final review's records opened: the
  Workbench browser suite never run (NEW-582; I-090 here); the breaker's scope (NEW-690; the owner's decision); a
  team's retention window that never reaches a published debate (the owner's decision); notes forgotten before the
  clear (a one-off maintenance statement, and the owner's decision on the tags); and a replay after a purge, resolved on
  2026-11-28 (NEW-689). The plan and its findings register live here
  (`docs/plans/2026-11-21-three-layer-rescue/`).
- **Next:** 0.2.0 is tagged and released on the owner's word (2026-12-04): the annotated tag `v0.2.0` is on `7d04a34`, the last
  commit before the tag (R.2), the head of this branch when the tag was made, which makes the release notes and the records
  true for a published release; on 2026-12-04 the branch was pushed, then the tag, and the release `v0.2.0` published on
  GitHub with the notes as its body (what the remote answered is in the release's
  [changelog](changelogs/2026-12-04-release-0.2.0.md), its last section). What the
  release leaves is the owner's, at I-121: the merge of pull request #3 and then #2 (open, not merged and no reviewer
  asked; `main` is `981a27c`, version 0.1.0, until then), and agents_memory, which is not released (its candidate is not
  prepared; a tag or a release of it waits on the owner's word, the word that released agents_debate having been offered
  for it alone). The release notes name, as open, the gate's three owner items (I-001 the rotation, I-089 Docker's
  engine, I-068 the debater's login, each with its command in the owner's items above) and the acceptance spec's verdict
  on the version, `DO NOT RELEASE`, which the owner's decision overrode. The owner's rule stands behind them:
  agents_debate uses no CI, the local gate is the only gate, and GitHub Actions are neither added, fixed, waited on nor
  reported (the goal's line 41). **The dev worker's, not blocking the
  release:** I-120 (the README's Node version and a virtual environment, the second
  half of I-117, which the corrections of 2026-11-30, `46fb6bd` and `39d5fd2`, closed for its first: the notes name the branch
  and the tag, and their Try it's step 2 clones the tag since). Before the candidate every plan row is done, wave O
  included (2026-11-30): the last small notes of waves M and N that were the dev worker's are closed, built on this
  branch and gated on its tree, and the whole-system review of everything since `e3c4b3d` is made. What else remains is
  the owner's, in this order: the debater's login and its two runs (I-068); Docker's
  engine restarted, then the two gates (I-089); the rotation of I-001, with the history scan; the live stack of
  agents_memory (I-090) and, with the search service up and the runner stopped, the run of I-086's case; the answers and
  the keys of I-038; the Codex read canary's verdict (I-082: `codex login`, then its script must exit 0), which the
  connected Codex seat shares; the live checks of the Feishu bridge and of row 10.2 (I-033, I-037); the decisions of
  I-078, I-081, I-084, I-065 and I-091, the deployment decision of I-106 and the calls under rulings F108 (I-107, I-110)
  and F109 (I-116); the rulings of wave L (F97 to F103), of wave M (F104 to F107), of wave N (F108) and of wave O (F109),
  F104 taken as the scrubber, to confirm or overturn, and I-103's web line; a real remote agent (I-071) and a second
  machine (I-060). Then the dev worker's rows below, none of which blocks a release. Wave O was the last wave opened for
  Low notes, so the notes it left are recorded each with a row and a reason, and no wave is opened for them. **Rows that
  wait on nobody are left:** I-109's three stale families of the spec (document fixes), I-115's two small notes of the web
  app, and I-113's notes of the test files (a test's docstring, two warnings of the tier-1 run, and mypy over `tests/` as
  a hygiene wave of its own); whether any of them is built is the owner's word on the pull request, or a change that
  touches its file. The other rows wait on the owner, on a recurrence or on a file's growing. I-083's three rulings are
  limits accepted. The two pull requests are open for
  the owner's review (agents_debate #3, agents_memory #16); nothing is merged, and the review branch is pushed on
  2026-12-04 to the commit the tag names, the record of that push following it. On the [board](issues/README.md) the Open table holds 38 rows: 37 that wait, and I-032, which is listed
  there with a closed status. Each that waits, with why it is open and whose it is:
  - **the owner's:** I-121 (the merge of pull requests #3 and then #2, and a release of agents_memory, which 0.2.0 needs;
    opened by the release); I-001 (the rotation, until which `secrets-history` fails); I-038 (D1 to D6 and the keys); I-060
    (a second machine); I-065 (the demo videos' call); I-068 (the debater's login); I-071 (a real remote agent); I-084
    (row 6.0's agreement); I-089 (Docker's engine); I-090 (the live stack for agents_memory's browser suite); I-091
    (three decisions on agents_memory's issues);
  - **the owner's decision, then the dev worker's:** I-078 (three decisions on the key audit acts); I-081 (the choice
    between a split and amending design 34; the room's store stands at the house limit and its page two lines under it);
  - **built in wave L, blocked on the owner's live part:** I-082 (the Codex read canary's verdict, which the connected
    Codex seat of wave M shares, I-093 being closed as built: `codex login`, then the canary's script must print
    REFUSED; no host has); I-086 (the run of the recall index case on the owner's search stack, with the runner stopped);
  - **the owner's deployment decision:** I-106 (a process that holds a DSN it must never get is not refused, and the
    design's check for it was never written: refusing it changes how a process is started, since `scripts/secrets.sh`
    puts every DSN into the shell; the shape proposed on its row, one declared list of names each entry point must not
    see, a named refusal by exit 2 before any store is opened, the check and the documents; under ruling F108 (ii));
  - **the owner's call under ruling F108, or a limit:** I-107 (a REFUSED verdict is kept for a process's life while the
    CLI under it can be updated; under ruling F108 (iv)); I-110 (the reason a seat sends is stored and read by no face;
    under ruling F108 (iii)); I-112 (the Codex scope guard's residue: the switch rule reads the guides alone, and the
    command rule reads words: a limit of the guard's kind);
  - **the owner's call under ruling F109:** I-116 (a debater's instruction is over its cap from 38 waiting
    interventions, the cap holding the history alone, which design 11 line 197 and design 10 line 333 cannot both hold
    without; dated, not built, RULING NEEDED; with it the recall block's own bound);
  - **the dev worker's:** I-083 (three limits accepted as rulings, none built); I-108 (what the scrubber still leaves
    alone: the names `NAMES` does not hold, a bare token with no name, an internal error's traceback under
    `--full-trace`); I-109 (the acceptance spec's three families left: section J's JSON archive files, the diagram of
    section 4.2 and section 4.3's "Path B", and the control API of F18 and S03); I-113 (the notes of the protocol and test
    files left: `provider_agent.py` at 500 lines, mypy over `tests/`, and three notes of the test files); I-114 (two
    failures of the web unit suite that nobody reproduced, kept so that a recurrence has a row); I-115 (the Settings
    page's loads after unmount, and two lint warnings); I-120 (the README's Node version and a virtual environment: the
    second half of I-117, which is closed since 2026-12-01 for its first);
  - **the owner's web decision first:** I-103 (the Agents page's command line for Codex: its documents and its guard are
    closed by wave N, and the page's second line waits);
  - **limits accepted:** I-094 (three of wave L, each with the event that reopens it: the room's 15-second read of a
    queued debate, a clock corrected while the room is open, narrowed since `8ad0cf5` to a system that suspends its
    monotonic clock and bounded since `46f98fb` by the page's next answer, six pages and the Feishu page's own line
    ticking by it, and no Codex model in the web app, which is the owner's word first) and I-102 (two of wave M: a
    key's lines read against the debate server's clock, and the doctor's `claude_code` enabled on every host);
  - **the live checks that wait on the owner:** I-028 (Codex: the owner's login, then the canary's verdict); I-033 (the
    live Feishu group check); I-037 (row 10.2's headless run and systemd start);
  - **the live proof's own:** I-069 and I-070 (the connected seat's second process and the judge on the real CLI: both
    close with the run of I-068); I-073 (Chinese and dark screens: deferred, those two Checks being the evidence until
    the proof takes a language and a theme of its own); I-076 (a stopped-CLI failure seen once and not reproduced, a
    second road to it named on its row since the whole-system review of waves L to N: kept so that a recurrence has a
    row).
- **New findings while working:**
  [43-new-findings.md](review/2026-11-21-three-layer-review/43-new-findings.md) (1015, 36 open: NEW-844 to NEW-1015, the two reads before the tag and the read after the release, all closed; NEW-150 at I-060 and
  NEW-445 at I-065, the owner's; NEW-529 at I-076; NEW-534 at I-078; NEW-622 at I-081; NEW-691 at I-086; NEW-582 at
  I-090 and NEW-690 at I-091, with their issue rows in agents_memory; NEW-704 at I-082; NEW-711 to NEW-713 at I-094;
  NEW-729 and NEW-735 at I-102; NEW-732 at I-103; the six wave N left open, at rows wave O kept: NEW-745 at I-106,
  NEW-746 at I-107, NEW-751 at I-110, NEW-753 at I-112, NEW-754 and NEW-755 at I-113; and the thirteen wave O left open:
  NEW-773 at I-108; NEW-777 to NEW-779 at I-109; NEW-774, NEW-780 and NEW-782 at I-113; NEW-771 and NEW-781 at I-114;
  NEW-770 and NEW-772 at I-115; NEW-775 and NEW-776 at I-116; and the release candidate's NEW-808 and NEW-809 at I-120,
  the README's two lines. Its first pass left five open, of which the second pass closed three (NEW-792, fixed by the
  corrections; NEW-805, with I-118 closed as no row; NEW-806, with I-119 closed into I-037's row) and moved two to I-120;
  the second pass's own thirty-two, NEW-812 to NEW-843, are closed; and the read before the tag's seventy-four,
  NEW-844 to NEW-917, are closed: 68 fixed (`52a01f1` or `6914bb0`), one by the register's
  own rows, four findings that are readings of the coordinator's session, for which no log was kept (the changelog names
  their five readings), and one unchanged by design; and the second read's seventy, NEW-918 to NEW-987, are closed: 67 fixed (`b1902cc`, two of them refuted by the skeptic and taken all the same), and 3 left as they were with a reason; and the read after the release's twenty-eight, NEW-988 to NEW-1015, are closed: 28 fixed (`12324eb`, two of them refuted by the skeptic and taken all the same)). Rulings F1-F109 are in the
  [design README](plans/2026-11-21-three-layer-rescue/design/README.md); F109 came from wave O, F108 from wave N, which
  took F104 as the scrubber under the goal's rule, F104 to F107 from wave M and its review,
  F97 to F103 from wave L and its review, F85 to F96 from wave K, F83 and F84 from
  row 10.5, F74 to F82 from the join row; the live proof, the final review and its remainder needed no ruling.

## Recent slices

| Date | Slice | Records |
|---|---|---|
| 2026-12-04 | Release of 0.2.0 on the owner's word: the annotated tag `v0.2.0` on `7d04a34`, the last commit before the tag, pushed, and the GitHub release published with the notes as its body; the notes and twelve other records made true for a published release (the tag, the date, the acceptance spec's verdict with the owner's decision over it); two reads before the tag (four readers each; seventy-four findings, then seventy; a skeptic per Medium and High) fixed first, the plans board, the board's preamble, the tracker's status and the handoff's owner list among what it found; the gate's tier 1 on the release tree on 2026-12-03, FAIL for `secrets-history` with `container-audit` skipped, the owner's two items as before; nothing merged, agents_memory not released, both at I-121 | [changelog](changelogs/2026-12-04-release-0.2.0.md) · [the notes](release_notes_v0.2.0.md) · [tracker](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml) |
| 2026-12-01 | Release candidate 0.2.0, the second pass, still not tagged: the correction made the release notes and the quick start of the README, the install guides and the deployment guide say where this version lives for a reader of the tag and for a reader of a plain clone, and took the account of the reference workflow out of the notes and out of `CHANGELOG.md` (the owner's rule: no CI, the local gate the only gate, GitHub Actions neither added, fixed, waited on nor reported); the lane's review (three Medium, three Low) and two readers of the notes (three Medium, eight Low; five Medium, eight Low) all fixed by the second and the third corrections, no skeptic having a High to read and no recheck; the gate with tier 2 on the final tree failing for the owner's two items as before; board rows I-117, I-118 and I-119 closed (the second as no row, the third into I-037's row) and I-120 opened for the README's two lines; nothing tagged, released or merged, the tag waiting on the owner's four choices | [changelog](changelogs/2026-11-30-release-candidate-0.2.0.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) · [the notes](release_notes_v0.2.0.md) |
| 2026-11-30 | Release candidate 0.2.0 prepared, not tagged: the version 0.2.0 in every place that names it and one test holding them to it, `CHANGELOG.md`'s account of what changed since 0.1.0, the release notes and the freeze check built in one lane and cherry-picked onto the review branch with the two reads' two fixes; the lane's review (one Medium, seven Low) and a reader of the notes (one High, four Medium, eight Low) all fixed but the High, which the fix round was not asked about (I-117); the gate with tier 2 on the candidate's own tree failing for the owner's two items as before; board rows I-117 to I-119 opened; the tag, the release and any merge wait on the owner's four choices | [changelog](changelogs/2026-11-30-release-candidate-0.2.0.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) · [the notes](release_notes_v0.2.0.md) |
| 2026-11-30 | Rescue wave O: the last small notes of waves M and N that were the dev worker's (I-108's two limits, I-109's three families, I-111, and two notes of I-113) built in one lane and cherry-picked onto the review branch with the two reviews' two fixes; one board row closed (I-111) and three kept open for what the rows left; the lane's review (two Low) fixed and the whole-system review of everything since `e3c4b3d` (one Medium and seven Low, no Critical or High: all ten fixed); the gate on the wave's tree failing for the owner's two items as before; board rows I-114 to I-116 opened; ruling F109 | [changelog](changelogs/2026-11-30-wave-o-the-last-small-notes.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) |
| 2026-11-29 | Rescue wave N: the notes of wave M that were the dev worker's (I-098, I-099, I-100, I-101, the documents and the guard of I-103, I-104, I-105) built in one lane and cherry-picked onto the review branch with the two reviews' two fixes; six board rows closed, two under rulings the owner may overturn, and one keeping its web line; the lane's review (three Low) fixed and the whole-system review of everything since `2f33031` (two Medium and five Low, no Critical or High: the Mediums fixed, three Lows closed or built, two dated and open with their board rows); the gate on the wave's tree failing for the owner's two items as before; board rows I-106 to I-113 opened; F104 taken, ruling F108 | [changelog](changelogs/2026-11-29-wave-n-notes-of-wave-m.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) |
| 2026-11-29 | Rescue wave M: the notes of wave L that were the dev worker's (I-092, I-093, I-095, I-096, I-097 and NEW-710 of I-094) built in one lane and cherry-picked onto the review branch with the review's one fix; five board rows closed, one as built with its live verdict the owner's; the gate on the wave's tree failing for the owner's two items as before; board rows I-098 to I-105 opened; rulings F104-F107 | [changelog](changelogs/2026-11-29-wave-m-notes-of-wave-l.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) |
| 2026-11-29 | Rescue wave L: the dev worker's open rows (I-027, I-079, I-080, I-082, I-086, I-087, I-088) built in one lane and cherry-picked onto the review branch with the review's two fixes; five board rows closed and two built, blocked on the owner's live part; the gate on the wave's tree failing for the owner's two items as before; board rows I-092 to I-097 opened; rulings F97-F103 | [changelog](changelogs/2026-11-29-wave-l-dev-worker-rows.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) |
| 2026-11-28 | Final records of the three-layer rescue (goal condition 7): the final review's remainder recorded (I-077 and I-085 closed; REM-1 to REM-3 and the gates' two chance failures, NEW-692 to NEW-699; NEW-700, a design row that named a migration the tree has no file of), the clean-environment gates on the final trees (agents_debate on `2f33031`: three parts not passing, for the owner's rotation and Docker's engine; agents_memory on `4a980994`: PASS in `--fast`), the seven conditions' final state and every owner item with its command; board rows I-087 to I-091 opened | [changelog](changelogs/2026-11-28-rescue-final-state.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) |
| 2026-11-27 | Final whole-system review of the rescue (goal condition 6): three rounds over both repositories, 158 findings and four notes (162 rows), none refuted, their fixes on both branches and both gates on the merged trees; board rows I-072, I-074, I-075, I-014 and I-016 closed, I-077 to I-086 opened; no ruling needed | [changelog](changelogs/2026-11-27-final-whole-system-review.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) · [plans](plans/README.md) |
| 2026-11-26 | Rescue Wave 10 acceptance: the live proof of goal conditions 4 and 5 (`scripts/live_proof.sh`): condition 5, and condition 4 but its local Claude Code seat, which is blocked on the owner's login; the lane's review fixed nine findings; nine board rows opened (I-068 to I-076) | [changelog](changelogs/2026-11-26-rescue-live-proof.md) · [evidence](review/2026-11-21-three-layer-review/live-proof/README.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) |
| 2026-11-26 | Rescue wave K: the gaps the join row and row 10.5 left (K.M1 to K.M3 in agents_memory, K.1.1 to K.1.15 and K.2 to K.8), merged onto the review branch with its review fixes, the second pass and the merge fix; 22 board rows closed; rulings F85-F96 | [changelog](changelogs/2026-11-26-rescue-wave-k-deferred-gaps.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) |
| 2026-11-24 | Rescue row 10.5: Chinese mirrors of the README, install guide and user guide (D4), rule 4, the user guide, the mirror test, two demo videos of the web app and their recorder, merged onto the review branch with its review fixes; rulings F83-F84 | [changelog](changelogs/2026-11-24-rescue-row-10-5-mirrors-and-demo.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) |
| 2026-11-23 | Rescue join row (J.1 to J.9 and its Check): result screen, ledger panel, human turn form, the Memory tab and publish dialog, pending invites, the A2A parts of the Agents page, the Feishu Integrations page, merged onto the review branch with its review fixes; rulings F74-F82 | [changelog](changelogs/2026-11-23-rescue-join-row.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) · [board](issues/README.md) |
| 2026-11-23 | Rescue row 10.2 (runner Docker image, Trivy scan, compose runner, systemd contract) and agents_memory remainder (`NEW-069`, `NEW-070`) | [changelog](changelogs/2026-11-23-rescue-row-10-2-and-am-remainder.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-22 | Rescue Wave 8: memory through the front door (recall at start, publish, follow-ups, one contract test in both gates) | [changelog](changelogs/2026-11-22-rescue-wave-8.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-22 | Rescue row 10.1: Feishu bridge as an API client behind one inbound gate, owner-made sender bindings | [changelog](changelogs/2026-11-22-rescue-row-10-1-feishu-bridge.md) |
| 2026-11-22 | Rescue Wave 6: the Vue web app (identity pages, debates, create flow, live room, agents, settings), two-browser test, Streamlit deleted | [changelog](changelogs/2026-11-22-rescue-wave-6.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-22 | Rescue Wave 7: speech footer, claim ledger and duties, stages, evidence states, `debate-result/1` on every face | [changelog](changelogs/2026-11-22-rescue-wave-7.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-22 | Rescue Wave 9: remote agents over A2A (HTTP+JSON), one egress guard shared with the link checker, load caps; gate image leak and gate tools fixed | [changelog](changelogs/2026-11-22-rescue-wave-9.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-22 | Rescue Wave 5: runner with leases and snapshots, event stream, interventions and host controls, pull seats and seat tokens, `seat`, `run` and `watch`; old CLI modes, Feishu stack and webhook server deleted | [changelog](changelogs/2026-11-22-rescue-wave-5.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-22 | Rescue Wave 4: tenant store in agents_memory's database, identity through agents_memory, one service layer generating HTTP, CLI and MCP, parity and behaviour tests, tier-2 gate, import-archive | [changelog](changelogs/2026-11-22-rescue-wave-4.md) |
| 2026-11-22 | Rescue Wave 3: one engine, judge on the debater CLI, model API stack deleted, provider per seat, debate language, `engine/`; agents_memory Workbench evidence view, saved account language, release acceptance | [changelog](changelogs/2026-11-22-rescue-wave-3.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-21 | Rescue Waves 1 and 2: PR #2 green and safe (allow-list sandbox, interruption budget, honest failures, memory and Feishu stop-gaps, local gate); agents_memory hardened (gateway bypass, rate limits, keys, operations) | [changelog](changelogs/2026-11-21-rescue-waves-1-2.md) · [new findings](review/2026-11-21-three-layer-review/43-new-findings.md) |
| 2026-11-21 | Three-layer review (this repository and agents_memory) and the rescue plan; no code changed | [review](review/2026-11-21-three-layer-review/README.md) · [plan](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md) · [changelog](changelogs/2026-11-21-three-layer-review.md) · [board](issues/README.md) |
| 2026-11-14 | Codex CLI, search status, prompt controls, refreshed video and user-facing docs | [changelog](changelogs/2026-11-14-codex-and-ui.md) · [PR #2](https://github.com/yalotein/agents_debate/pull/2) |
| 2026-10-05 | M6 closure: register per-row statuses, issues I-018..I-024 closed (I-025 survives — cleanup never ran), I-027 residual deferral, this handoff | [changelog](changelogs/2026-10-05-m6-closure.md) · [lessons](learning/2026-10-05-close-review-gaps-lessons.md) · [board](issues/README.md) |
| 2026-10-05 | M4/M5 independent-review fixes: speech-tag contract, `aborted` export tag, bounded concurrent citation probes | [changelog](changelogs/2026-10-05-m4-m5-review-fixes.md) |
| 2026-10-05 | M5 v0.2 features: memory recall end-to-end, code-verified citations, honest conclusions, contract validator | [changelog](changelogs/2026-10-05-m5-features.md) |
| 2026-10-05 | M3-M4: trust fixes (TDD) and hardening (killpg lifecycle, circuit breaker, reapers, sandbox egress) | [changelog](changelogs/2026-10-05-m3-trust-fixes.md) · [changelog](changelogs/2026-10-05-m4-hardening.md) |
| 2026-10-05 | M1-M2: 3.13 floor + CI causes fixed; records/doc truth, gateway hostname purged | [changelog](changelogs/2026-10-05-m1-perimeter.md) · [changelog](changelogs/2026-10-05-m2-records-truth.md) |
| 2026-10-05 | Close-review-gaps plan written (M0-M6) from the re-review's register and waves | [plan](plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [changelog](changelogs/2026-10-05-close-review-gaps-plan.md) |
| 2026-10-04 | Multi-role re-review on `main` @ `2fa5079`; no code changed; records truth pass | [review](review/2026-10-04-multi-role-repo-review/README.md) · [changelog](changelogs/2026-10-04-multi-role-repo-review.md) |

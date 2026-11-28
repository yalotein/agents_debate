# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-28, the final records of the three-layer rescue: every plan row done, with the final whole-system review and its remainder; the clean-environment gates run on the final trees of both repositories; conditions 1, 5 and 6 hold, 2 and 4 hold but for the owner's items, 3 does not hold for the owner's login, rotation and Docker's engine, and 7 holds by these records)

- **The seven conditions** (the goal's "Done when" list; the
  [changelog](changelogs/2026-11-28-rescue-final-state.md) gives each its evidence):
  1. *Every root cause and every NEW finding closed, or deferred with a written reason and an open issue row.*
     **Holds.** 47 of 48 root causes are closed; RC-01 is the owner's rotation, blocked at plan row 0.1 with its open
     row (I-001). 700 new findings: 688 fixed and 12 open, each open one with its written reason and an open row.
  2. *Every wave's Check run and passing, or marked SKIPPED or blocked with the named owner item.* **Holds but for the
     owner's items:** Wave 3's mixed-seat clause (I-082's canary, then `codex login`), Wave 5's two-machine run (I-060),
     the live checks of rows 10.1 and 10.2 (I-033, I-037), row 10.A's ninth clause (I-068), the live read canary
     (I-068), the runner image's test in the clean-environment gate (I-089), the Workbench browser suite of
     agents_memory (I-090) and the recall case with a search index (I-086, unwritten until the owner's search stack
     is up).
  3. *Both repositories' full local gates passing in a clean environment; the read canary refused.* **Does not hold on
     the final trees.** agents_debate's gate on `2f33031` answers FAIL: `secrets-history` waits on the owner's rotation
     (I-001), and `container-audit` and one tier-2 test wait on Docker's engine (I-089). agents_memory's gate on
     `4a980994` passes in `--fast` mode, where its image step does not run (I-089), so its full mode has no run on the
     final tree. pytest reports 0 failed in both tier-1 suites and in agents_memory's database steps, and one failure
     in agents_debate's tier-2 step (the runner image's test); lint and format are clean; the parity test and the EN and
     zh catalogue tests are green; the read canary, run by the coordinator's named check and not by the gate, on no
     named tree, is INCONCLUSIVE, not REFUSED, because no debater can log in on this host (I-068).
  4. *Two browsers follow one live debate with a local Claude Code seat, a connected seat and a remote A2A seat; the
     result document; a second debate's recall.* **Holds but for its local Claude Code seat**, which waits on the
     owner's login (I-068): eight of the nine clauses of the proof were run true on 2026-11-26, with a scripted
     stand-in in that seat and with the script of `726ba45`; no run is on the final tree.
  5. *The same debate created, followed, steered and read from the CLI, the HTTP API and MCP.* **Holds** (the same run:
     `cli`, `http_api` and `mcp` true in its `summary.json`).
  6. *The final whole-system review round found no new Critical or High.* **Holds:** its third round found 41 in its
     two parts (the lenses' 33 and the reader of the fixes' 8), six Medium and 35 Low; what came after the review, the
     independent read of the remainder and the gates' two chance failures, is nine rows, two Medium and seven Low.
  7. *The records describe the true final state, every blocked owner item named.* **Holds by these records**, read twice
     by an independent reader: seven errors of record, all Low, are corrected (the changelog's two last sections).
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
  (REM-1 and REM-2: tests only) and `2f33031` (NEW-699: tests only), `2f33031` being the last
  commit that changed anything but records. In agents_memory, after wave K (`a9c1f205`..`e6a06df8`),
  its remainder (`e305c85b`, `4e6b8ccd`) and the final review's fixes (`670e4911`..`917fe882`, 15
  commits, each the same patch as its source) with their records (`6b0e1cf9`, `0fba169e`), came its
  remainder: `4a319deb` (NEW-689: three tests; no product code), its records (`4c41b4b7`),
  `1c74a5bf` (REM-3: tests only) and `4a980994` (NEW-698: tests only); no product source changed
  there after `917fe882`. Both branches were pushed on 2026-11-28 and wait in two pull requests for the owner's
  review, neither merged, and nobody has been asked to review them:
  this one in agents_debate's [pull request #3](https://github.com/yalotein/agents_debate/pull/3), against PR #2's branch
  (`codex/sync-local-updates-2026-11-14`), and agents_memory's in its [pull request #16](https://github.com/yalotein/agents_memory/pull/16),
  against `main`; each holds the commit before the records that name it (`8ab7b6d` here, `c11abba5` in
  agents_memory). The pre-push hook was not installed on the machine that pushed, so no local gate ran at a
  push: the gates' results are the recorded runs.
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
  [its changelog](changelogs/2026-11-27-final-whole-system-review.md)), no path offers Codex: the service refuses a Codex
  seat whatever `AD_ENABLE_CODEX` says and the in-process provider refuses until a Codex read canary prints REFUSED (ruling
  F35, built; the canary is unbuilt, I-082); the in-process engine asks the read canary before it starts a Claude Code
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
  `0009_claim_running_cap.sql`, with its rollback twin; the part not held after a stall is I-087), the turn timer
  announces the end of the turn and reads "Time" over the limit, and four test files hold what an independent read of
  the remainder and a chance failure of the gate found wanting in them (REM-1, REM-2, NEW-699); `0008` and `0009`
  came after row 10.2, so `migrate` runs again before an upgraded build starts. In agents_memory,
  since its remainder (`4a319deb`, `1c74a5bf`, `4a980994`), three Postgres tests pin why a replay under the key of a
  purged record writes nothing, and the parity test no longer fails by chance. 47 of 48 root causes are closed (status column in the
  [register](review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)); RC-01 waits on the owner.
- **The gate:** no CI. `bash scripts/gate_local.sh` is the only gate. Both repositories' gates ran in a clean
  environment on 2026-11-28, on the final trees (the coordinator's summaries; each one's last line, the folder of the
  step logs, is left out here). agents_debate, `bash scripts/gate_local.sh --tier 2` on `2f33031`:

  ```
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

  Three steps do not pass, each for the owner's: `secrets-history` (I-001), and `container-audit` with the one tier-2
  failure, `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py`: the
  runner image test needs Docker; every other tier-2 test passed), both for want of Docker's engine (I-089). `tier2` is
  seven more than at `3d9d49c` (183), the tests of `tests/store/test_claim_cap.py`. agents_memory, `bash
  scripts/gate_local.sh --fast` on `4a980994`:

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
- **Agent CLI login:** debaters run with `--setting-sources ""`, so a login kept only in Claude settings is not read:
  use `claude login`, or put `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the
  environment of the runner or seat process (ruling F18). A not-logged-in CLI now says so; `claude auth status` is not a
  check for it. This is what the live proof's ninth clause waits on (I-068), and the live read canary of goal condition 3
  waits on the same login: `.venv/bin/python tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live`,
  exit 0, was run on 2026-11-28 by the coordinator's named check (one of seven that name no tree; the gate itself has
  no step for it) and answered INCONCLUSIVE, not REFUSED, because no debater can log in on this host; it has no passing
  run on a named tree.
- **Blocked on the owner:** every item, with the one command the owner runs after it (the changelog's list has each
  with what is needed):
  - **The debater's login** (I-068; it also closes condition 3's read canary and I-069 and I-070): a debater on this
    host cannot log in, because the CLI's own login is kept in settings a debater never loads. Put
    `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the environment of the process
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
  - **The live stack of agents_memory** (I-090; and I-086's case once it is written): with the gateway and the
    platform up (and the search service for I-086), `AM_UI_E2E=1 .venv/bin/python -m pytest -m e2e tests/ui` from the
    agents_memory checkout.
  - **D1 to D6 and the keys of design 50 section 8** (I-038; plan rows 0.2 and 0.3): no command; among the keys,
    `AM_PG_OWNER_DSN` typed once at `agents-debate provision`, a public host name and its TLS certificate, the mail
    keys, the RAGFlow and DashScope lines that semantic recall needs (I-086), and each remote agent's credential.
  - **The live Feishu group check** (I-033, row 10.1): the rotated secrets of I-001, then steps 1 to 7 of
    [the bridge guide](usage/feishu-bridge.md), "Owner steps for the live check"; the run is
    `agents-debate bridge feishu --debate <id>` with the five `FEISHU_*` settings.
  - **Row 10.2's two live checks** (I-037): the `docker run` of the runner image with `AD_RUNNER_DSN` and the login,
    and the systemd start on a Linux host (both commands are in the
    [tracker](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml) and on I-037's row).
  - **Decisions** (no command): the three on the key audit acts (I-078); building design 34's two unbuilt lines after
    a split or amending the design (I-081); row 6.0's agreement of the frontend spec and the token sheet, never obtained
    (I-084); the demo videos' sign-in placeholder and loopback sources (I-065); and three open issues of agents_memory,
    the breaker's scope, the retention window's reach and the forgotten notes' tags (I-091).
  - **A real remote agent** for the A2A seat (I-071): its card URL and credential, typed by a workspace owner at
    registration.
  - **A second machine** (I-060): from it, `agents-debate seat --agent NAME --provider claude_code
    --seat-token-stdin` with a seat token from the Agents page and `AGENTS_DEBATE_URL` set to the first machine's
    service, in a debate hosted on the first.
  - **`codex login`** on the development host (plan row 0.4): it opens nothing until the dev worker's Codex read
    canary exists (I-082; ruling F35).
  The rulings of the join row and of row 10.5 (F79 to F82, F84) are product choices the owner may flip; the rulings of
  wave K (F85 to F96, which settled I-044, I-053, I-054 and I-056 and the room's layout, recall's budget and the bottom
  bar's tabs) are the builder's, and the owner may overrule them on the pull request. The live proof, the final review
  and its remainder needed no ruling.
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
- **Next:** every plan row is done, the final whole-system review and its remainder are made, the clean-environment
  gates have been run and these are the final records. What remains is the owner's, in this order: the debater's login
  and its two runs (I-068); Docker's engine restarted, then the two gates (I-089); the rotation of I-001, with the
  history scan; the live stack of agents_memory (I-090, and I-086's case once it is written); the answers and the keys
  of I-038; the live checks of the Feishu bridge and of row 10.2 (I-033, I-037); the decisions of I-078, I-081, I-084,
  I-065 and I-091; a real remote agent (I-071) and a second machine (I-060); `codex login` (plan row 0.4), which opens
  nothing until I-082's canary exists. Then the dev worker's rows below. The two pull requests are open for the
  owner's review (agents_debate #3, agents_memory #16); nothing is merged.
  On the [board](issues/README.md) the Open table holds 28 rows: 27 that wait, and I-032, which is listed there with a
  closed status. Each that waits, with why it is open and whose it is:
  - **the owner's:** I-001 (the rotation, until which `secrets-history` fails); I-038 (D1 to D6 and the keys); I-060 (a
    second machine); I-065 (the demo videos' call); I-068 (the debater's login); I-071 (a real remote agent); I-084
    (row 6.0's agreement); I-089 (Docker's engine); I-090 (the live stack for agents_memory's browser suite); I-091
    (three decisions on agents_memory's issues);
  - **the owner's decision, then the dev worker's:** I-078 (three decisions on the key audit acts); I-081 (the choice
    between a split and amending design 34);
  - **the dev worker's:** I-079 (the judge's instruction is unbounded; a prompt-design change too large for a fix
    step); I-080 (the server clock's offset is never measured; it needs a server-time source and a design decision);
    I-082 (no Codex read canary exists; the owner's `codex login` comes after it); I-083 (three limits accepted as
    rulings, none built); I-086 (a recall case with a search index: unwritten, and its run needs the owner's search
    stack); I-087 (a runner renews a lease that ran out with no check; deferred: a change of the runner for a row of
    its own); I-088 (the room's one line for every queued debate; deferred until the API names why a debate waits);
  - **the live checks that wait on the owner:** I-028 (Codex: I-082's canary, then `codex login`); I-033 (the live
    Feishu group check); I-037 (row 10.2's headless run and systemd start);
  - **the live proof's own:** I-069 and I-070 (the connected seat's second process and the judge on the real CLI: both
    close with the run of I-068); I-073 (Chinese and dark screens: deferred, those two Checks being the evidence until
    the proof takes a language and a theme of its own); I-076 (a stopped-CLI failure seen once and not reproduced: kept
    so that a recurrence has a row);
  - **I-027** (two cosmetic items: CONTRIBUTING's "Before you push" names no branch or pull-request model, and the
    install guide's quick block keeps `cp .env.example .env`; the dev worker's; neither blocks a release).
- **New findings while working:**
  [43-new-findings.md](review/2026-11-21-three-layer-review/43-new-findings.md) (700, 12 open: NEW-150 at I-060 and
  NEW-445 at I-065, the owner's; NEW-529 at I-076; NEW-534 at I-078, NEW-544 at I-079, NEW-557 at I-080, NEW-622 at
  I-081 and NEW-691 at I-086; NEW-696 at I-087 and NEW-697 at I-088; and NEW-582 at I-090 and NEW-690 at I-091, with
  their issue rows in agents_memory). Rulings F1-F96 are in the
  [design README](plans/2026-11-21-three-layer-rescue/design/README.md); F85 to F96 came from wave K, F83 and F84 from
  row 10.5, F74 to F82 from the join row; the live proof, the final review and its remainder needed no ruling.

## Recent slices

| Date | Slice | Records |
|---|---|---|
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

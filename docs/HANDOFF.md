# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-27, rescue plan Waves 1-10, the join row, wave K and the final whole-system review done; the live proof of goal conditions 4 and 5 run: condition 5 proven, and condition 4 but its local Claude Code seat, which is blocked on the owner; Wave 0 and the live 10.1/10.2 checks blocked on the owner)

- **Where the work is:** branch `review/2026-11-21-three-layer-review` (this repository, a
  worktree beside the main checkout) on top of PR #2 (`f6d2a8d`, its head when the review began); agents_memory work on its branch
  `rescue/2026-11-21-memory-hardening` (`917fe882`). Waves 1 to 10 and the join row (`J.1`-`J.9`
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
  defects only), `3d9d49c` being the last commit that changed anything but records; agents_memory's
  wave K (`a9c1f205`..`e6a06df8`) is on its branch, after its remainder (`e305c85b`, `4e6b8ccd`,
  closing `NEW-069` and `NEW-070`), and the final review's fixes follow it there (`670e4911`..`917fe882`,
  15 commits, each the same patch as its source). Nothing is pushed or merged yet.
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
  debater; a start is refused while the workspace already has ten debates queued (`WORKSPACE_RUN_LIMIT`; two running is
  not enforced, I-077); both Markdown exports keep an agent's source title inside its own link and write only http(s)
  addresses as links; a workspace switch leaves nothing of the earlier workspace on the screen; the judge takes its seat's
  model and is not asked for a verdict over a debate in which no speech was accepted; a human seat whose holder left the
  workspace by any road fails its turn at once (migration `0008_seat_holder_left.sql`, so `migrate` runs again before an
  upgraded build starts) and a leave the platform refuses gives the seats back; a follow-up copies a seat whose agent is
  gone as a Claude Code seat; recall trusts the memory platform's real answer and waits for the search 1.5 s at most; a
  claim another seat examined and that stays open is published as an open finding; the text catalogues are split by area
  (five files per language on the web, three on the server) under the 500-line rule; `serve --with-runner --kinds` passes
  its kinds to the runner, `serve` stops within 5 s of SIGTERM, and each debater spawn is logged with its executable and
  flags. In agents_memory: the front door answers 400 to every body the parser cannot take and bounds how deep a body may
  nest (64 levels), the breaker opens on a dead store alone and judges each answer by its code, `forget` leaves no text and
  a purged memory is not written again, a source attaches to the finding of its label (migration 0026), the gateway log
  names a personal workspace as personal, and the document tool pages teach `warnings[]`, not the removed `degraded` flag.
  47 of 48 root causes are closed (status column in the
  [register](review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)); RC-01 waits on the owner.
- **The gate:** no CI. `bash scripts/gate_local.sh --tier 2` on `3d9d49c` (the merged tree with the final review's fixes
  and its merge fix) passes every step (tests 1296 passed, tier2 183 passed, web, container-audit, wheel) except
  `secrets-history`, which waits on I-001, so its result is FAIL. The coordinator's summary:

  ```
  commit: 3d9d49cda0e46832a12867a851667760cebab389 dirty=no; tier: 2; tests: PASS 1296 passed, 183 skipped, 2 warnings in 198.53s (0:03:18); ruff: PASS All checks passed!; black: PASS 314 files would be left unchanged.; mypy: PASS Success: no issues found in 99 source files; web: PASS src/api/limits.json matches /openapi.json; secrets-self-test: PASS; secrets-tracked: PASS No credential-shaped strings in tracked files.; secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1); dependency-audit: PASS; container-audit: PASS; wheel: PASS wheel imports cleanly: 0.1.0; tier2: PASS 183 passed, 1296 deselected in 1270.12s (0:21:10); result: FAIL (that step alone)
  ```

  The same gate on `726ba45` (the live proof with its review fixes) is in its
  [changelog](changelogs/2026-11-26-rescue-live-proof.md), and the one on `3da4be0` (wave K with its merge fix) in
  [wave K's](changelogs/2026-11-26-rescue-wave-k-deferred-gaps.md). agents_memory's full `scripts/gate_local.sh` on
  `917fe882` (its tree with the final review's fixes) passed every step. The coordinator's summary:

  ```
  commit: 917fe882eb364863b3c95fdc0f175f5f18a8f8b2 dirty=no; mode: full; ruff: PASS; lock: PASS; secrets: PASS; collect: PASS; unit: PASS 1266 passed, 1268 skipped, 49 deselected, 7 warnings in 66.21s; memory-gates: PASS 12 passed in 5.35s; platform-db: PASS 1283 passed, 19 skipped, 49 deselected in 177.05s; e2e: PASS 14 passed, 32 skipped, 2537 deselected in 4.37s; restore: PASS restore drill: PASS 26 migrations, restored dump equals the source, PUBLIC cannot connect; ad-contract: PASS 11 passed in 10.50s (agents_debate 3d9d49cda0e4 dirty=no); coverage: PASS TOTAL 10377 / 996 / 90%; js: PASS 8 passed in 5.74s; image: PASS; result: PASS
  ```

  (Its e2e step's skips, by its e2e log: one test for the A2A fleet's keys unset, the four `tests/ui` browser suites
  and 27 disposable-RAGFlow QA opt-ins; the browser suite is an open issue in agents_memory's issue index.) The records
  step ran neither gate. Install the hook once: `git config core.hooksPath scripts/hooks`. `uv sync --all-extras`
  installs every gate tool. agents_debate needs agents_memory `3ef13fb6` or later, on
  `rescue/2026-11-21-memory-hardening` (deploy it first): for the rule that a labelled source attaches to the finding of
  its label, a platform that carries migration 0026, as `3ef13fb6` and every later commit do (an older one, such as
  `a9c1f205`, matches a source by its text); the front door's handshake also names `with_items`, in the platform since
  row 10.4 (`8ff43c44`), and against a platform without that argument every memory call fails closed with
  `MEMORY_CONTRACT_MISMATCH`. Run `migrate` before deploying, and again before an upgraded agents_debate build starts
  (its migration 0008).
- **Agent CLI login:** debaters run with `--setting-sources ""`, so a login kept only in Claude settings is not read:
  use `claude login`, or put `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the
  environment of the runner or seat process (ruling F18). A not-logged-in CLI now says so; `claude auth status` is not a
  check for it. This is what the live proof's ninth clause waits on (I-068), and the live read canary of goal condition 3
  waits on the same login: `.venv/bin/python tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live`,
  exit 0, has no run on the final review's tree.
- **Blocked on the owner:** the local Claude Code seat of the live proof (I-068): the debater's login on the host that
  runs the proof, which is `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the
  environment of the process that starts agents_debate, or a `claude login` that is not kept in Claude settings; after
  that one run of the same script, `AD_GATE_PG_PORT=<a free port> bash scripts/live_proof.sh`, proves the ninth clause,
  and the live read canary of condition 3 closes with the same login (the command above); a real remote agent for the
  A2A seat (I-071); I-001 rotation (Wave 0); D1-D6 (defaults in use; D4's default is what the tree follows); plan row
  6.0's agreement of the frontend spec and the token sheet, never obtained (I-084); the three decisions on the key audit
  acts (I-078); the choice between building design 34's two unbuilt lines after a split and amending the design (I-081);
  optional `codex login`, which opens nothing until a Codex read canary exists (the dev worker's, I-082; ruling F35); a
  second machine for the two-machine seat run (I-060, NEW-150); live Feishu group check (row 10.1,
  [steps](usage/feishu-bridge.md)); live headless `CLAUDE_CODE_OAUTH_TOKEN` `docker run` and real Linux systemd start
  for row 10.2 (commands in
  [tracker](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml)); one-time move or drop of
  rows the removed database path wrote into agents_memory (SQL in
  [agents_memory integration](agents_memory_integration.md)); and row 10.5's call, I-065 (the demo videos' sign-in
  placeholder and loopback sources). The rulings of the join row and of row 10.5 (F79 to F82, F84) are product choices
  the owner may flip; the rulings of wave K (F85 to F96, which settled I-044, I-053, I-054 and I-056 and the room's
  layout, recall's budget and the bottom bar's tabs) are the builder's, and the owner may overrule them on the pull
  request. The final review needed no ruling.
- **agents_memory:** its package is `agents_memory` since row 10.6; this repository's gate and tests call
  `agents_memory.*` (`3049289`). agents_memory is required (owner ruling F57): no standalone mode. Its branch
  `rescue/2026-11-21-memory-hardening` carries the rows this product waits on: the remainder (`e305c85b`, `4e6b8ccd`),
  wave K (`a9c1f205` to `e6a06df8`: a recalled line's note as a code, the invite emails, a key's shape and its last use)
  and the final review's fixes (`670e4911`..`917fe882`: the front door's body limit and depth bound, the breaker, the
  store's forget and purge guards, the label rule of migration 0026, the gateway log, the document tool pages); this
  repository needs the platform at `3ef13fb6` or later for the label rule (an older one matches a source by its text).
  Its own records of the review are in its rescue changelog, its handoff and its issue index (three issue rows opened
  by these records: the browser suite never run, a replay after a purge, the breaker's scope). The plan and its findings
  register live here (`docs/plans/2026-11-21-three-layer-rescue/`).
- **Next:** every plan row is done, wave K and the final whole-system review included, and the live proof of goal
  conditions 4 and 5 has been run: condition 5 is proven, and condition 4 but its local Claude Code seat, which waits
  on the owner's login. What remains: the owner's login and the two runs it unblocks (the ninth clause of the proof,
  I-068, and the live read canary of condition 3), clean-environment full gates in both repositories, the final
  records of those runs, and the PRs. On the [board](issues/README.md) wait 25 rows: the owner's (I-001, I-038, I-060,
  I-065, I-068, I-071, I-084, with the decisions of I-078 and the choice of I-081); the dev worker's, before or after
  the owner's part (I-077 to I-083, I-085, I-086); the rows whose live checks wait on the owner (I-028, I-033, I-037);
  the live proof's own (I-069, I-070, I-073, I-076); I-027 with its two cosmetic items; and I-032, which is listed
  there with a closed status.
- **New findings while working:**
  [43-new-findings.md](review/2026-11-21-three-layer-review/43-new-findings.md) (691, 14 open: NEW-150 at I-060 and
  NEW-445 at I-065, the owner's; NEW-529 at I-076; the final review's eleven: NEW-530 and NEW-545 at I-077, NEW-534 at
  I-078, NEW-544 at I-079, NEW-557 at I-080, NEW-622 at I-081, NEW-688 at I-085, NEW-691 at I-086, and NEW-582, NEW-689
  and NEW-690 at three issue rows of agents_memory). Rulings F1-F96 are in the
  [design README](plans/2026-11-21-three-layer-rescue/design/README.md); F85 to F96 came from wave K, F83 and F84 from
  row 10.5, F74 to F82 from the join row; the live proof and the final review needed no ruling.

## Recent slices

| Date | Slice | Records |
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

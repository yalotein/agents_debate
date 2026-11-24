# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-24, rescue plan Waves 1-10 and the join row done; Wave 0 and the live 10.1/10.2 checks blocked on the owner)

- **Where the work is:** branch `review/2026-11-21-three-layer-review` (this repository, a
  worktree beside the main checkout) on top of PR #2 (`3ae56bf`); agents_memory work on its branch
  `rescue/2026-11-21-memory-hardening` (`4e6b8ccd`). Waves 1 to 10 and the join row (`J.1`-`J.9`
  and its Check, `415081e`..`b15397d`) are on the review branch, with the join-lane review's fixes
  (`05c2722`..`b75ef7a`), the two merge fixes after them (`8b342f7`, `c984298`) and row 10.5
  (`ff86af5`..`f59c6a0`, the last commit that changed anything but records; only records follow
  it); agents_memory's remainder (`e305c85b`, `4e6b8ccd`, closing `NEW-069` and `NEW-070`) is
  fast-forwarded onto its branch. Nothing is pushed or merged yet.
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
  (`scripts/record_demo.sh`). 47 of 48 root causes are closed (status column in the
  [register](review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)); RC-01
  waits on the owner.
- **The gate:** no CI. `bash scripts/gate_local.sh --tier 2` on `f59c6a0` (the merged tree, row
  10.5 with its review fixes) passes every step (tests 1009 passed, tier2 146 passed, web,
  container-audit, wheel) except `secrets-history`, which waits on I-001, so its result is FAIL.
  The coordinator's summary:

  ```
  commit: f59c6a0098f9561096e45dee9cdf44dfdd47b4cc dirty=no; tier: 2; tests: PASS 1009 passed, 146 skipped, 2 warnings in 184.61s; ruff: PASS; black: PASS 274 files; mypy: PASS 92 source files; web: PASS src/api/limits.json matches /openapi.json; secrets-self-test: PASS; secrets-tracked: PASS; secrets-history: FAIL (I-001, plan row 0.1); dependency-audit: PASS; container-audit: PASS; wheel: PASS 0.1.0; tier2: PASS 146 passed, 1009 deselected in 862.30s; result: FAIL
  ```

  agents_memory's full gate on `4e6b8ccd` prints `result: PASS` (ad-contract 8 passed, coverage
  90%, restore 24 migrations, js 8 passed, image PASS). Install the hook once:
  `git config core.hooksPath scripts/hooks`. `uv sync --all-extras` installs every gate tool.
  agents_debate needs agents_memory `073737f0` or later (deploy it first).
- **Agent CLI login:** debaters run with `--setting-sources ""`, so a login kept only in Claude
  settings is not read: use `claude login`, or put `CLAUDE_CODE_OAUTH_TOKEN` (from
  `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the environment of the runner or seat
  process (ruling F18). A not-logged-in CLI now says so; `claude auth status` is not a check
  for it.
- **Blocked on the owner:** I-001 rotation (Wave 0); D1-D6 (defaults in use; D4's default is what
  the tree follows); optional `codex login` (Codex seats stay off until a Codex read canary
  passes, F35); a second machine for the two-machine seat run (I-060, NEW-150); live Feishu group
  check (row 10.1, [steps](usage/feishu-bridge.md));
  live headless `CLAUDE_CODE_OAUTH_TOKEN` `docker run` and real Linux systemd start for row 10.2
  (commands in [tracker](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml));
  one-time move or drop of rows the removed database path wrote into agents_memory (SQL in
  [agents_memory integration](agents_memory_integration.md)); the join row's decisions, each a
  [board row](issues/README.md): I-044 (who may start a follow-up on the service), I-053 (where
  a late joiner's catch-up card sits), I-054 (raw HTML in the Markdown exports beyond the image
  tags), I-056 (who holds a human seat in a follow-up); and row 10.5's call, I-065 (the demo
  videos' sign-in placeholder and loopback sources). Rulings F79 to F82 and F84 are product
  choices the owner may flip.
- **agents_memory:** its package is `agents_memory` since row 10.6; this repository's gate and
  tests call `agents_memory.*` (`3049289`). agents_memory is required (owner ruling F57): no
  standalone mode. The records of its remainder are on its branch (`c2316e6c`, after
  `4e6b8ccd`).
- **Next:** every plan row is done. What remains: the DONE WHEN 4 and 5 live proof (two browsers
  follow one debate with a local, a connected and an A2A seat, and a second debate recalls the
  first; the same debate created, followed, steered and read from the CLI, the HTTP API and MCP),
  clean-environment full gates in both repositories, the final whole-system review rounds, and
  the PRs; and the plan rows on the [board](issues/README.md): from the join row I-039 to I-041,
  I-043, I-046, I-048, I-050, I-051, I-055, I-057 to I-059 (I-048 and I-055 are fields
  agents_memory must send, and they hold NEW-278 open); from row 10.5 I-061 to I-064, I-066 and
  I-067 (the engine's cap, the CLI's help text, two Chinese labels, links to the mirrors, a duty
  the turn form may offer and the hub drops, the English reason of a concession).
- **New findings while working:**
  [43-new-findings.md](review/2026-11-21-three-layer-review/43-new-findings.md) (462, 28 open:
  NEW-150, NEW-278, 17 found by the join row and 9 by row 10.5, each named by its board row).
  Rulings F1-F84 are in the
  [design README](plans/2026-11-21-three-layer-rescue/design/README.md); F83 and F84 came from
  row 10.5, F74 to F82 from the join row.

## Recent slices

| Date | Slice | Records |
|---|---|---|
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

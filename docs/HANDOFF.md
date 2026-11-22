# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-22, rescue plan Waves 1-9 and row 10.1 done; the join row next)

- **Where the work is:** branch `review/2026-11-21-three-layer-review` (this repository, a
  worktree beside the main checkout) on top of PR #2; agents_memory work on its branch
  `rescue/2026-11-21-memory-hardening`. Waves 6 and 7 run in their own worktrees on branches
  `rescue/w6-frontend` and `rescue/w7-protocol` and come onto the review branch when their
  checks pass; Waves 6 to 9 and row 10.1 are on it; agents_memory's Wave 8 lane is fast-forwarded onto its
  branch (`fbc29138`). Nothing is pushed or merged yet.
- **Done:** Waves 1 to 9 of the
  [rescue plan](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md), plus the
  agents_memory rows 8.5, 10.3, 10.4, 10.6, 10.7 and 9.3. One engine, no model API key anywhere: the judge is a
  seat on the debate's own agent CLI. Debates are rows in schema `agents_debate` inside
  agents_memory's Postgres behind row-level security; identity comes from agents_memory; HTTP,
  CLI and MCP are generated from one registry with a parity test. Since Wave 5,
  `agents-debate runner` runs debates with a lease and resumes them from a snapshot; members
  follow a debate live over the event stream (`debates watch` on the CLI), post interventions,
  and steer it (start, pause, resume, stop); an agent on another machine takes a connected seat
  with `agents-debate seat` and a seat token, and since Wave 9 a remote agent takes an `a2a`
  seat over A2A (HTTP+JSON) behind one egress guard. Since Wave 7 a speech carries a JSON
  footer, the claim ledger holds claims, replies, questions and blind spots, and every debate
  ends in `debate-result/1`. The old CLI modes, the Feishu stack and the
  webhook server are deleted. Since Wave 6 the web app in `web/` (Vue, red and bilingual, light and dark) is the
  only GUI; Streamlit is deleted. Since Wave 8 a debate recalls earlier debates at start and a
  host publishes a finished one, both through agents_memory's HTTP front door with the caller's
  own credential; one contract test runs in both repos' gates. 44 of 48
  root causes are closed (status column in the
  [register](review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)).
- **The gate:** no CI. `bash scripts/gate_local.sh` passes every step except
  `secrets-history`, which waits on I-001. Install the hook once:
  `git config core.hooksPath scripts/hooks`. Tier 2:
  `AD_GATE_AM_ROOT=<agents_memory checkout> bash scripts/gate_local.sh --tier 2` starts a
  throwaway Postgres and the memory platform, provisions both, runs the tier-2 tests and tears
  down; set `AD_GATE_PG_PORT` when two gates run at once. `uv sync --all-extras` installs every
  gate tool. agents_debate needs agents_memory `073737f0` or later (deploy it first).
- **Agent CLI login:** debaters run with `--setting-sources ""`, so a login kept only in Claude
  settings is not read: use `claude login`, or put `CLAUDE_CODE_OAUTH_TOKEN` (from
  `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the environment of the runner or seat
  process (ruling F18). A not-logged-in CLI now says so; `claude auth status` is not a check
  for it.
- **Blocked on the owner (Wave 0):** I-001 rotation; D1-D6 (defaults in use); optional
  `codex login` (Codex seats stay off until a Codex read canary passes, F35); a second machine
  for the two-machine seat run.
- **agents_memory:** its package is `agents_memory` since row 10.6; this repository's gate and
  tests call `agents_memory.*` (`3049289`).
- **agents_memory is required** (owner ruling F57): no standalone mode.
- **Feishu:** `agents-debate bridge feishu` is an API client; the live group check waits on
  the owner ([steps](usage/feishu-bridge.md)).
- **Owner, memory:** move or drop the rows the removed database path wrote into agents_memory
  (SQL in [agents_memory integration](agents_memory_integration.md)).
- **Next:** the join row (result screen, ledger panel, human duties F53, NEW-173, memory screens,
  the Wave 6 leftovers), rows 10.2 and 10.5, then the final review rounds.
- **New findings while working:**
  [43-new-findings.md](review/2026-11-21-three-layer-review/43-new-findings.md) (324, 22 open,
  each with its plan row). Rulings F1-F73 are in the
  [design README](plans/2026-11-21-three-layer-rescue/design/README.md).

## Recent slices

| Date | Slice | Records |
|---|---|---|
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

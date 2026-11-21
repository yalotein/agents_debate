# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-22, rescue plan Waves 1-4 done)

- **Where the work is:** branch `review/2026-11-21-three-layer-review` (this repository, a
  worktree beside the main checkout) on top of PR #2; agents_memory work on its branch
  `rescue/2026-11-21-memory-hardening`. Nothing is pushed or merged yet.
- **Done:** Waves 1, 2 and 3 of the
  [rescue plan](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md), plus the
  agents_memory rows 8.5, 10.4 and 10.7. There is one engine and no model API key anywhere in
  this repository: the judge is a seat on the debate's own agent CLI. Debate language (`en`,
  `zh`) is a config field. The code lives under `agents_debate/engine/`. Since Wave 4,
  debates are rows in schema `agents_debate` inside agents_memory's Postgres, behind
  row-level security; identity comes from agents_memory; `agents-debate serve` serves HTTP and
  MCP, and the CLI, HTTP and MCP are generated from one registry (`service/`, `faces/`) with a
  parity test. Nothing runs a debate through the new path yet: that is Wave 5's runner. The
  old CLI modes run as `agents-debate legacy`. 25 of 48 root causes are closed (status column in the
  [register](review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)).
- **The gate:** no CI. `bash scripts/gate_local.sh` passes every step except
  `secrets-history`, which waits on I-001. Install the hook once:
  `git config core.hooksPath scripts/hooks`.
- **Agent CLI login:** debaters run with `--setting-sources ""`, so the CLI must log in from the
  environment (`CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`, or the login variables the
  CLI already uses). Readiness makes one sandboxed call and says what to do if it fails
  (ruling F18).
- **Blocked on the owner (Wave 0):** I-001 rotation; D1-D6 (defaults in use); optional
  `codex login`, which the mixed Claude+Codex checks wait on.
- **Tier 2 gate:** `AD_GATE_AM_ROOT=<agents_memory checkout> bash scripts/gate_local.sh --tier 2`
  starts a throwaway Postgres and the memory platform, provisions both, runs the tier-2 tests
  and tears down.
- **Next:** Wave 5 (the runner, the event stream, turns and seat tokens, live rooms).
- **New findings while working:**
  [43-new-findings.md](review/2026-11-21-three-layer-review/43-new-findings.md) (105, 5 open,
  all Low, each with its plan row). Rulings F1-F24 are in the
  [design README](plans/2026-11-21-three-layer-rescue/design/README.md).

## Recent slices

| Date | Slice | Records |
|---|---|---|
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

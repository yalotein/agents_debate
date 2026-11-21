# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-21 late, rescue plan Waves 1 and 2 done)

- **Where the work is:** branch `review/2026-11-21-three-layer-review` (this repository, a
  worktree beside the main checkout) on top of PR #2. The sibling repository agents_memory has
  its Wave 2 work on `rescue/2026-11-21-memory-hardening`. Nothing is pushed or merged yet.
- **Done:** Waves 1 and 2 of the
  [rescue plan](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
  `pytest` in a clean environment reports 0 failed; `scripts/gate_local.sh` passes every step
  except `secrets-history`; the live read canary is refused (debaters get WebSearch only);
  agents_memory's full gate passes, restore drill included. 16 of 48 root causes are closed;
  the rest have stop-gaps or open plan rows (status column in the
  [register](review/2026-11-21-three-layer-review/01-findings-register.md#root-causes)).
- **The gate:** this repository has no CI. Run `bash scripts/gate_local.sh` before pushing;
  install the hook once with `git config core.hooksPath scripts/hooks`.
- **Blocked on the owner (Wave 0):** rotate the Firecrawl key and Feishu app secrets (I-001),
  then list the dead blobs in `config/secrets-history-allow.txt`; answer D1-D6 (defaults are in
  use); optional `codex login`. Exact steps are in the plan tracker.
- **Next:** Wave 3 (one engine: the judge on a debater CLI, the legacy direct-API stack and its
  keys deleted, a provider per seat, one run lifecycle, debate language, `engine/` split).
- **New findings while working:** [43-new-findings.md](review/2026-11-21-three-layer-review/43-new-findings.md)
  (57 so far, 6 open, each with its plan row).
- **Deferred board:** I-014, I-015, I-016, I-026, I-027 (unchanged); the rescue rows I-028..I-038.

## Recent slices

| Date | Slice | Records |
|---|---|---|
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

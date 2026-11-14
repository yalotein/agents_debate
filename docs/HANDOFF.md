# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-14, PR open)

- **Where the code is:** the recent provider and UI work is pushed to
  [`codex/sync-local-updates-2026-11-14`](https://github.com/yalotein/agents_debate/tree/codex/sync-local-updates-2026-11-14)
  and awaits review in [PR #2](https://github.com/yalotein/agents_debate/pull/2).
  It is not merged to `main` yet. The `v0.1.0` release and the 2026-10-05
  review-closure milestones remain historical release records.
- **Current capabilities added on this branch:** Claude Code and Codex CLI
  debaters; configurable live search with visible activity status; a shared
  decision brief; per-agent editable fixed system rules; and a Mandarin UI
  walkthrough recorded from the current configuration page.
- **Verification for this branch:** 171 targeted tests passed, including
  provider, search-status, GUI prompt controls, examples, and README media
  checks. One existing deprecation warning was emitted. The full suite was not
  run for this update. `git diff --check` and `scripts/scan_secrets.py` should
  be repeated after any further edits.
- **Security follow-up:** confirm rotation of the Firecrawl key and Feishu app
  secrets at their providers (I-001, not verifiable from the source tree).
  Keep the repository private while credentials from old Git history remain
  unrotated.
- **Deferred board:** mypy cleanup + CI job (I-025), residual polish verified
  unfixed at closure (I-027), module splits (I-014), Docker (I-015), durable
  checkpoints (I-016), and legacy `DebateConfig` fields (I-026).

## Recent slices

| Date | Slice | Records |
|---|---|---|
| 2026-11-14 | Codex CLI, search status, prompt controls, refreshed video and user-facing docs | [changelog](changelogs/2026-11-14-codex-and-ui.md) · [PR #2](https://github.com/yalotein/agents_debate/pull/2) |
| 2026-10-05 | M6 closure: register per-row statuses, issues I-018..I-024 closed (I-025 survives — cleanup never ran), I-027 residual deferral, this handoff | [changelog](changelogs/2026-10-05-m6-closure.md) · [lessons](learning/2026-10-05-close-review-gaps-lessons.md) · [board](issues/README.md) |
| 2026-10-05 | M4/M5 independent-review fixes: speech-tag contract, `aborted` export tag, bounded concurrent citation probes | [changelog](changelogs/2026-10-05-m4-m5-review-fixes.md) |
| 2026-10-05 | M5 v0.2 features: memory recall end-to-end, code-verified citations, honest conclusions, contract validator | [changelog](changelogs/2026-10-05-m5-features.md) |
| 2026-10-05 | M3-M4: trust fixes (TDD) and hardening (killpg lifecycle, circuit breaker, reapers, sandbox egress) | [changelog](changelogs/2026-10-05-m3-trust-fixes.md) · [changelog](changelogs/2026-10-05-m4-hardening.md) |
| 2026-10-05 | M1-M2: 3.13 floor + CI causes fixed; records/doc truth, gateway hostname purged | [changelog](changelogs/2026-10-05-m1-perimeter.md) · [changelog](changelogs/2026-10-05-m2-records-truth.md) |
| 2026-10-05 | Close-review-gaps plan written (M0-M6) from the re-review's register and waves | [plan](plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [changelog](changelogs/2026-10-05-close-review-gaps-plan.md) |
| 2026-10-04 | Multi-role re-review on `main` @ `2fa5079`; no code changed; records truth pass | [review](review/2026-10-04-multi-role-repo-review/README.md) · [changelog](changelogs/2026-10-04-multi-role-repo-review.md) |

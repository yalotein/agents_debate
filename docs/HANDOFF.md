# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-10-05, released)

- **Where the code is:** `main` pushed to `origin` (through the M6-closure and
  plan-close commits); CI green on GitHub (run 37286077965: test/secrets/wheel
  pass; the audit job's X is the deliberate non-blocking pip-audit). `v0.1.0`
  is tagged and published as a GitHub release from the corrected notes. All
  milestones M1-M6 of the
  [close-review-gaps plan](plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md)
  are done: perimeter (3.13 floor, lint scope, deps truth), records truth
  (gateway hostname purged + scanner rule), trust fixes, hardening, v0.2
  features (memory recall, code-verified citations, honest conclusions).
- **What works:** suite **212 passed, 1 skipped** on Python 3.13.15 (`.venv313`);
  ruff/black clean incl. `tests/`; `scripts/scan_secrets.py` green with the
  hostname rule. Every register row of the
  [2026-10-04 re-review](review/2026-10-04-multi-role-repo-review/01-findings-register.md)
  now says fixed-with-commit or deferred-with-issue (65 fixed, the rest
  deferred — see its closure summary).
- **Verify before anything else:** from the repo root —
  `.venv313/bin/pytest tests/ -q`; `.venv313/bin/ruff check agents_debate/`;
  `.venv313/bin/black --check agents_debate/ gui/ tests/`;
  `python3 scripts/scan_secrets.py --self-test && python3 scripts/scan_secrets.py`.
- **Frank-owned open items (M0):** (1) *resolved 2026-10-05* — the repo stays
  private and the README now addresses the in-house dev worker ("Yalotein
  fella") and collaborators (register C-02 closed); (2) confirm rotation of the Firecrawl key + both Feishu app secrets
  at the providers (I-001, unverifiable from the tree) — **the repo must stay
  private until this rotation is done: the old literals live in git history**.
  Push, tag `v0.1.0` and the GitHub release (I-002) are done.
- **Next steps after M0:** the deferred board — mypy cleanup + CI job (I-025),
  residual polish verified unfixed at closure (I-027), module splits (I-014,
  re-test the deferral now that a GUI test exists), Docker (I-015), durable
  checkpoints (I-16 → I-016), legacy `DebateConfig` fields (I-026).
- **Environment:** `.venv313` (Python 3.13.15) is the floor-correct venv; the
  older `.venv` (3.11) predates the floor decision and is kept only as I-018
  evidence.

## Recent slices

| Date | Slice | Records |
|---|---|---|
| 2026-10-05 | M6 closure: register per-row statuses, issues I-018..I-024 closed (I-025 survives — cleanup never ran), I-027 residual deferral, this handoff | [changelog](changelogs/2026-10-05-m6-closure.md) · [lessons](learning/2026-10-05-close-review-gaps-lessons.md) · [board](issues/README.md) |
| 2026-10-05 | M4/M5 independent-review fixes: speech-tag contract, `aborted` export tag, bounded concurrent citation probes | [changelog](changelogs/2026-10-05-m4-m5-review-fixes.md) |
| 2026-10-05 | M5 v0.2 features: memory recall end-to-end, code-verified citations, honest conclusions, contract validator | [changelog](changelogs/2026-10-05-m5-features.md) |
| 2026-10-05 | M3-M4: trust fixes (TDD) and hardening (killpg lifecycle, circuit breaker, reapers, sandbox egress) | [changelog](changelogs/2026-10-05-m3-trust-fixes.md) · [changelog](changelogs/2026-10-05-m4-hardening.md) |
| 2026-10-05 | M1-M2: 3.13 floor + CI causes fixed; records/doc truth, gateway hostname purged | [changelog](changelogs/2026-10-05-m1-perimeter.md) · [changelog](changelogs/2026-10-05-m2-records-truth.md) |
| 2026-10-05 | Close-review-gaps plan written (M0-M6) from the re-review's register and waves | [plan](plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [changelog](changelogs/2026-10-05-close-review-gaps-plan.md) |
| 2026-10-04 | Multi-role re-review on `main` @ `2fa5079`; no code changed; records truth pass | [review](review/2026-10-04-multi-role-repo-review/README.md) · [changelog](changelogs/2026-10-04-multi-role-repo-review.md) |

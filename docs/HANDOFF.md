# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-10-04)

- **Where the code is:** `main` @ `2fa5079` (default branch, full tree, pushed
  2026-09-26). The 2026-09-04 hardening landed here; the branch dance is over.
- **What works:** the GUI/CLI debate engine on Claude Code debaters with real
  pause/stop/@mention interrupts; hermetic suite 62 passed / 1 skipped; the
  2026-09-04 review's eight Criticals are fixed or closed by decision (re-review
  verified each fix in-tree).
- **What is broken right now:** CI on `main` is red since 2026-09-26 — the
  wheel job dies at pip's Requires-Python refusal and lint at 418 ruff errors;
  the Python floor is 5-way inconsistent (pyproject says >=3.13, README/
  CONTRIBUTING/Dockerfile/CI say 3.11); no `v0.1.0` tag exists though the
  CHANGELOG says "First tagged release"; the repo is private while the README
  addresses a stranger.
- **Re-review 2026-10-04** scored 5.85/10 (critic-adjusted 5.45): the
  differentiators are one wiring step short — citation `verified` is a regex
  (0 citations in all 56 archives), @mention replies never see the mention,
  consensus is an LLM float or word-overlap, memory recall is computed then
  discarded. Full register and waves in
  [`docs/review/2026-10-04-multi-role-repo-review/`](review/2026-10-04-multi-role-repo-review/README.md).
- **Secrets: rotation still unconfirmed (I-001, Frank).** The Firecrawl key and
  both Feishu app secrets remain in git history; `scripts/scan_secrets.py`
  guards the working tree (but has no hostname rule — see I-023).
- **Work queue:** active plan
  [`docs/plans/2026-10-05-close-review-gaps/`](plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md)
  (M0-M6, carries the re-review's waves); issues I-018..I-024 map onto its
  milestones in [`docs/issues/README.md`](issues/README.md).
- **First actions:** Frank — record the Python-floor decision (recommendation
  3.13) and the visibility decision, confirm the three rotations (M0); then
  tag `v0.1.0` once M1 is green. Dev worker — plan-eng-review gate, then M1
  (`ruff --fix`, floor alignment, CI matrix, pyproject optional-deps truth),
  then M3 trust fixes (I-020).
- **Environment that runs the hermetic tests and the fake-agent harness:** the
  repo `.venv` (Python 3.11.14, suite green in ~3-30s). Note it predates the
  3.13 floor — itself evidence for issue I-018.

## Recent slices

| Date | Slice | Records |
|---|---|---|
| 2026-10-05 | Close-review-gaps plan written (M0-M6) from the re-review's register and waves; 2026-09-04 plan closed with its M0 remainder moved here | [plan](plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [changelog](changelogs/2026-10-05-close-review-gaps-plan.md) · [board](plans/README.md) |
| 2026-10-04 | Multi-role re-review on `main` @ `2fa5079`; no code changed; records updated (issues board truth pass, this handoff refresh) | [review](review/2026-10-04-multi-role-repo-review/README.md) · [changelog](changelogs/2026-10-04-multi-role-repo-review.md) · [issues](issues/README.md) |
| 2026-09-26 | Harden branch landed on `main` (default branch, full tree); Python 3.13 enablement wave half-landed — CI red since | GitHub push 2026-09-26 · [I-018](issues/README.md) |
| 2026-09-04 | M1-M6 pushed to `fix/harden-from-review-2026-09-04` rather than `final-version`, to keep clear of rebeccaz4's live README work | [lessons](learning/2026-09-04-check-the-ref-before-you-quote-it.md) · [I-017](issues/README.md) · [board](plans/README.md) |
| 2026-09-04 | Hardening M5-M6: Docker removed, checkpoint threads, license, stance, docs truth | [changelog](changelogs/2026-09-04-hardening-m5-m6.md) · [lessons](learning/2026-09-04-docs-truth-pass-finds-code-bugs.md) · [issues](issues/README.md) |
| 2026-09-04 | Hardening M1-M4: pause, recursion, rounds, auth, tool sandbox, tests and CI | [changelog](changelogs/2026-09-04-hardening-m1-m4.md) · [lessons](learning/2026-09-04-a-scanner-that-carries-the-secret.md) · [plan](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) |
| 2026-09-04 | Hardening plan written from the review; seven milestones, tracker, plans board | [plan](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) · [board](plans/README.md) · [changelog](changelogs/2026-09-04-hardening-plan.md) |
| 2026-09-04 | Multi-role repository review; no code changed, nothing committed | [changelog](changelogs/2026-09-04-multi-role-repo-review.md) · [review](review/2026-09-04-multi-role-repo-review/README.md) · [lessons](learning/2026-09-04-review-lessons.md) · [issues](issues/README.md) |
| 2026-09-01 | Plan Phase 1–6: memory rewrite, lint pass, docs, GUI, README | [plan](plans/20260901_plan_completion_and_docs.md) · [code quality report](review/code_quality_report_20260901.md) |

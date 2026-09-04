# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-09-04)

- **Where the code is:** branch `final-version` @ `995ce76`. GitHub default `main`
  is empty (two files). Check out `final-version` before doing anything.
- **What works:** Streamlit GUI (`streamlit run gui/app.py`) driving Claude Code
  CLI debaters, with Stop and @mention interrupts that kill the process group.
  Requires `claude` logged in and `streamlit` installed by hand.
- **Fixed 2026-09-04 (M1-M4, commits `597a07b`..`1fe66f6`):** Pause, the
  recursion crash, the wheel, round counting, the stage ladder, webhook and
  control-plane auth, the debater tool sandbox, and the test suite (62 pass
  with `claude` absent). CI added.
- **Still broken as documented:** clone from `main` (still empty), Docker,
  and the docs-truth items in M6.
- **Secrets: literals are replaced, ROTATION IS STILL REQUIRED.** The
  Firecrawl key and both Feishu app secrets remain in git history. Rotate at
  the providers; `python3 scripts/scan_secrets.py` guards the working tree.
- **Open decisions for the owner:** license (MPL vs MIT), keep or drop Docker for
  v0.1, keep or drop the stance selector.
- **Active plan:** [`docs/plans/2026-09-04-harden-and-fix-from-review/`](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md),
  seven milestones M0..M6 with a tracker; status pending. The 2026-09-01 plan's
  release step is superseded by M0.
- **Work queue:** [`docs/plans/README.md`](plans/README.md) board; issues in
  [`docs/issues/README.md`](issues/README.md) map onto the plan's milestones.
- **First actions, Frank only:** rotate the three credentials at their
  providers, then push `final-version` to `main` and tag `v0.1.0`. License is
  decided (MPL-2.0); applying it is folded into M6.
- **Environment that runs the hermetic tests and the fake-agent harness:** conda
  env `aiart` (Python 3.11, langgraph 1.0.5, pytest 8.3.4); the `agents_debate`
  conda env named in docs no longer exists.

## Recent slices

| Date | Slice | Records |
|---|---|---|
| 2026-09-04 | Hardening M1-M4: pause, recursion, rounds, auth, tool sandbox, tests and CI | [changelog](changelogs/2026-09-04-hardening-m1-m4.md) · [lessons](learning/2026-09-04-a-scanner-that-carries-the-secret.md) · [plan](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) |
| 2026-09-04 | Hardening plan written from the review; seven milestones, tracker, plans board | [plan](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) · [board](plans/README.md) · [changelog](changelogs/2026-09-04-hardening-plan.md) |
| 2026-09-04 | Multi-role repository review; no code changed, nothing committed | [changelog](changelogs/2026-09-04-multi-role-repo-review.md) · [review](review/2026-09-04-multi-role-repo-review/README.md) · [lessons](learning/2026-09-04-review-lessons.md) · [issues](issues/README.md) |
| 2026-09-01 | Plan Phase 1–6: memory rewrite, lint pass, docs, GUI, README | [plan](plans/20260901_plan_completion_and_docs.md) · [code quality report](review/code_quality_report_20260901.md) |

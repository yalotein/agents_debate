# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-09-04)

- **Where the code is:** branch `fix/harden-from-review-2026-09-04`, code through
  `5cb3ac3`, pushed and awaiting review. It branches cleanly off
  `final-version` @ `995ce76` and merges as a fast-forward. It was kept off
  `final-version` because rebeccaz4 is actively editing `README.md`,
  `README_zh.md` and `gui/app.py` there, which this work also touches. GitHub
  default `main` is still empty (two files).
- **What works:** Streamlit GUI (`streamlit run gui/app.py`) driving Claude Code
  CLI debaters, with Stop and @mention interrupts that kill the process group.
  Requires `claude` logged in and `streamlit` installed by hand.
- **Fixed 2026-09-04 (M1-M6, commits `597a07b`..`5cb3ac3`):** Pause, the
  recursion crash, the wheel, round counting, the stage ladder, webhook and
  control-plane auth, the debater tool sandbox, the test suite (62 pass with
  `claude` absent) and CI. Then per-debate checkpoint threads, Docker removed
  from the README, one license across six files, `ProviderAgent` as the
  default, agent stance reaching the prompt, and a docs pass that removed the
  claims the code did not implement.
- **Known gaps, each with a written issue:** clone from `main` (still empty,
  I-002), the Docker image (I-015, removed from the README rather than fixed),
  checkpoints not surviving a restart (I-016), and two modules over the
  500-line rule (I-014, deferred until a GUI smoke test exists).
- **Secrets: literals are replaced, ROTATION IS STILL REQUIRED.** The
  Firecrawl key and both Feishu app secrets remain in git history. Rotate at
  the providers; `python3 scripts/scan_secrets.py` guards the working tree.
- **Decisions taken:** license is MPL-2.0; Docker is out of v0.1; the stance
  selector is kept and now reaches the agent prompt.
- **Active plan:** [`docs/plans/2026-09-04-harden-and-fix-from-review/`](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md).
  M1 through M6 are complete; only M0 (rotate, push, tag) is open, and it is
  Frank's. The 2026-09-01 plan's release step is superseded by it.
- **Work queue:** [`docs/plans/README.md`](plans/README.md) board; issues in
  [`docs/issues/README.md`](issues/README.md) map onto the plan's milestones.
- **First actions, Frank only:** review and merge `fix/harden-from-review-2026-09-04`
  into `final-version` (coordinate with rebeccaz4 on the README overlap),
  rotate the three credentials at their providers, then `final-version` →
  `main` and tag `v0.1.0`.
- **Environment that runs the hermetic tests and the fake-agent harness:** conda
  env `aiart` (Python 3.11, langgraph 1.0.5, pytest 8.3.4); the `agents_debate`
  conda env named in docs no longer exists.

## Recent slices

| Date | Slice | Records |
|---|---|---|
| 2026-09-04 | M1-M6 pushed to `fix/harden-from-review-2026-09-04` rather than `final-version`, to keep clear of rebeccaz4's live README work | [lessons](learning/2026-09-04-check-the-ref-before-you-quote-it.md) · [I-017](issues/README.md) · [board](plans/README.md) |
| 2026-09-04 | Hardening M5-M6: Docker removed, checkpoint threads, license, stance, docs truth | [changelog](changelogs/2026-09-04-hardening-m5-m6.md) · [lessons](learning/2026-09-04-docs-truth-pass-finds-code-bugs.md) · [issues](issues/README.md) |
| 2026-09-04 | Hardening M1-M4: pause, recursion, rounds, auth, tool sandbox, tests and CI | [changelog](changelogs/2026-09-04-hardening-m1-m4.md) · [lessons](learning/2026-09-04-a-scanner-that-carries-the-secret.md) · [plan](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) |
| 2026-09-04 | Hardening plan written from the review; seven milestones, tracker, plans board | [plan](plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) · [board](plans/README.md) · [changelog](changelogs/2026-09-04-hardening-plan.md) |
| 2026-09-04 | Multi-role repository review; no code changed, nothing committed | [changelog](changelogs/2026-09-04-multi-role-repo-review.md) · [review](review/2026-09-04-multi-role-repo-review/README.md) · [lessons](learning/2026-09-04-review-lessons.md) · [issues](issues/README.md) |
| 2026-09-01 | Plan Phase 1–6: memory rewrite, lint pass, docs, GUI, README | [plan](plans/20260901_plan_completion_and_docs.md) · [code quality report](review/code_quality_report_20260901.md) |

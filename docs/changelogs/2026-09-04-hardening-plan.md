# 2026-09-04 · Hardening plan written from the review

Type: docs only, no code changed · Branch: `final-version` @ `995ce76`

## What was done

- Wrote [`docs/plans/2026-09-04-harden-and-fix-from-review/`](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md):
  seven milestones (M0 secrets/branch/license, M1 one-line correctness, M2 round
  advance, M3 control plane and tool policy, M4 tests and CI, M5 Docker decision,
  M6 docs truth), each with register IDs, file-level steps, an owner, and one
  observable acceptance check. Dependencies and parallel lanes are drawn.
- Added the progressive-development tracker and history beside the plan, with
  eight plan items, all pending.
- Created [`docs/plans/README.md`](../plans/README.md) as the plans board and
  indexed the eleven older plan files.
- Linked the plan from the issues index (issue-to-milestone map), the handoff,
  and the docs index.

## Decisions the owner must make before execution

1. License: keep MPL-2.0 (recommended) or switch to MIT.
2. Docker for v0.1: remove from README now (recommended) or fix the image.

## Not done

No code was changed. No secrets were rotated. Nothing committed.

Related: [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix plan]], [[apps/agents_debate/docs/review/2026-09-04-multi-role-repo-review/01-findings-register|2026-09-04 findings register]], [[apps/agents_debate/docs/changelogs/2026-09-04-multi-role-repo-review|multi-role review changelog]], [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m1-m4|M1-M4 changelog]]

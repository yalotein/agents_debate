# Plans

Live plans for agents_debate. Create one before multi-step work starts, keep
it current while the work runs, and link the closing changelog.

## Format

Compact plans are `YYYY-MM-DD-title.md`. A plan that carries a
progressive-development tracker uses the folder form, so each plan's state
stays in its own scope and every file repeats the slug:

```
docs/plans/YYYY-MM-DD-title/
  YYYY-MM-DD-title.md                     plan
  YYYY-MM-DD-title.track.yaml             durable state
  YYYY-MM-DD-title.track.history.jsonl    append-only history
```

Older plans in this folder use `YYYYMMDD_title.md` and Chinese prose; new
plans follow the dated-hyphen form and the repo's English-only docs rule.

## Board

| Plan | Status | Owner | Next action |
|---|---|---|---|
| [2026-09-04 Harden and fix from review](2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) | M1–M6 done `597a07b`..`5cb3ac3`; M0 open | Frank (M0) | Review and merge [`fix/harden-from-review-2026-09-04`](https://github.com/yalotein/agents_debate/tree/fix/harden-from-review-2026-09-04) into `final-version`; rotate the three credentials at their providers; then `final-version` → `main` and tag `v0.1.0` |
| [2026-09-01 Plan completion and docs](20260901_plan_completion_and_docs.md) | Phases 1–6 done; Phase 4.4 release superseded by the plan above | Frank | none; see the 2026-09-04 plan |

## Older records

- [20260818 weekly plan: frontend, RAG, open source](20260818_weekly_plan_frontend_rag_open_source.md)
- [20260817 frontend tech selection](20260817_frontend_tech_selection.md)
- [20260807 HITL Feishu optimization](20260807_hitl_feishu_optimization.md)
- [feat: HITL Feishu integration](feat_hitl_feishu_integration.md)
- Progress and meeting summaries: [0814](progress_summary_20260814.md), [0817](progress_summary_20260817.md),
  [implementation summary](implementation_summary.md), [meeting requirements](meeting_requirements_completion_report.md),
  [post-meeting plan](post_meeting_implementation_plan.md), [post-meeting report](post_meeting_completion_report.md)

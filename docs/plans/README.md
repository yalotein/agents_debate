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
| [2026-11-21 Rescue and harden the three-layer system](2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md) · [folder](2026-11-21-three-layer-rescue/README.md) · [design](2026-11-21-three-layer-rescue/design/README.md) | proposed 2026-11-21; not started; 11 waves closing 48 root causes from the 2026-11-21 review | Frank (Wave 0), dev worker (Waves 1 to 10) | Frank: rotate the leaked credentials (I-001) and answer D1 to D6; then Wave 1 on PR #2 |
| [2026-10-05 Close the review gaps](2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [folder](2026-10-05-close-review-gaps/README.md) | closed 2026-10-05 for the dev-worker scope — M1-M6 done `c720cab`..M6 closure; register 65 rows fixed / rest deferred with reasons | Frank (M0 remainder) | Frank's M0: visibility decision (C-02), rotation confirmations (I-001), push + `v0.1.0` tag + GitHub release (I-002); deferred board: I-025, I-027, I-014, I-015, I-016, I-026 |
| [2026-09-04 Harden and fix from review](2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md) · [folder](2026-09-04-harden-and-fix-from-review/README.md) | closed 2026-10-05 — M1-M6 done `597a07b`..`5cb3ac3`; the work landed on `main` 2026-09-26; the M0 remainder (rotations, `v0.1.0` tag) moved to the 2026-10-05 plan | Frank | none; see the 2026-10-05 plan |
| [2026-09-01 Plan completion and docs](20260901_plan_completion_and_docs.md) | Phases 1–6 done; Phase 4.4 release superseded by the plan above | Frank | none; see the 2026-09-04 plan |

## Older records

- [20260818 weekly plan: frontend, RAG, open source](20260818_weekly_plan_frontend_rag_open_source.md)
- [20260817 frontend tech selection](20260817_frontend_tech_selection.md)
- [20260807 HITL Feishu optimization](20260807_hitl_feishu_optimization.md)
- [feat: HITL Feishu integration](feat_hitl_feishu_integration.md)
- Progress and meeting summaries: [0814](progress_summary_20260814.md), [0817](progress_summary_20260817.md),
  [implementation summary](implementation_summary.md), [meeting requirements](meeting_requirements_completion_report.md),
  [post-meeting plan](post_meeting_implementation_plan.md), [post-meeting report](post_meeting_completion_report.md)

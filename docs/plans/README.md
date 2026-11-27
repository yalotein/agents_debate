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
| [2026-11-21 Rescue and harden the three-layer system](2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md) · [folder](2026-11-21-three-layer-rescue/README.md) · [design](2026-11-21-three-layer-rescue/design/README.md) | in progress: every plan row done, Waves 1 to 10, the join row (J.1 to J.9 and its Check; 2026-11-24, [row 10.5 changelog](../changelogs/2026-11-24-rescue-row-10-5-mirrors-and-demo.md), [join-row changelog](../changelogs/2026-11-23-rescue-join-row.md)) and wave K (K.M1 to K.M3, K.1.1 to K.1.15, K.2 to K.8; 2026-11-26, [wave K changelog](../changelogs/2026-11-26-rescue-wave-k-deferred-gaps.md)), which closed the 22 board rows the two had left; the live proof of goal conditions 4 and 5 (step 10.A; 2026-11-26, [changelog](../changelogs/2026-11-26-rescue-live-proof.md), [evidence](../review/2026-11-21-three-layer-review/live-proof/README.md)) proves condition 5, and condition 4 but its local Claude Code seat, which is blocked on the owner's login (I-068); the final whole-system review (goal condition 6; 2026-11-27, [changelog](../changelogs/2026-11-27-final-whole-system-review.md)): three rounds over the final trees of both repositories, 158 findings and four notes (162 rows, NEW-530 to NEW-691), none refuted, the third round without a Critical or High, their fixes on both branches and both gates on the merged trees; 47 of 48 root causes closed; Wave 0 and live 10.1/10.2 checks blocked on the owner; what remains is the owner's login and the two runs it unblocks (the ninth clause of the live proof and the live read canary of condition 3), the clean-environment gates, the final records and the PRs | Frank (Wave 0, the login for the live proof and for the live read canary, the review's own owner items I-081, I-084 and the decisions of I-078), dev worker (Waves 1 to 10, the live proof, the final review) | dev worker: clean-environment full gates, the final records of those runs, the PRs, and the Codex read canary (I-082); Frank: rotate the leaked credentials (I-001); the debater's login for the live proof's ninth clause (I-068) and for the live read canary of condition 3, then one run of `scripts/live_proof.sh`; row 6.0's agreement of the frontend spec and the token sheet (I-084); the three decisions on the key audit acts (I-078); the choice in I-081; the call on the demo videos (I-065); a second machine (I-060); a real remote agent (I-071); rulings F85 to F96 and the rulings of the join row are product choices the owner may flip on the pull request |
| [2026-10-05 Close the review gaps](2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [folder](2026-10-05-close-review-gaps/README.md) | closed 2026-10-05 for the dev-worker scope — M1-M6 done `c720cab`..M6 closure; register 65 rows fixed / rest deferred with reasons | Frank (M0 remainder) | Frank's M0: visibility decision (C-02), rotation confirmations (I-001), push + `v0.1.0` tag + GitHub release (I-002); deferred board at the close: I-025, I-027, I-014, I-015, I-016, I-026, of which the 2026-11-21 rescue plan closed I-025 (Wave 1), I-026 (row 3.2) and I-015 (row 10.2); its final review closed I-014 and I-016 on 2026-11-27 (re-tested item by item: none of I-014's items stands, and I-016's snapshot is built in row 5.2), and I-027 stays open with two cosmetic items |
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

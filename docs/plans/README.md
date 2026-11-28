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
| [2026-11-21 Rescue and harden the three-layer system](2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md) · [folder](2026-11-21-three-layer-rescue/README.md) · [design](2026-11-21-three-layer-rescue/design/README.md) | the final records are written (2026-11-28, [changelog](../changelogs/2026-11-28-rescue-final-state.md)): every plan row is done, Waves 1 to 10, the join row (J.1 to J.9 and its Check; 2026-11-24, [row 10.5 changelog](../changelogs/2026-11-24-rescue-row-10-5-mirrors-and-demo.md), [join-row changelog](../changelogs/2026-11-23-rescue-join-row.md)) and wave K (K.M1 to K.M3, K.1.1 to K.1.15, K.2 to K.8; 2026-11-26, [wave K changelog](../changelogs/2026-11-26-rescue-wave-k-deferred-gaps.md)), which closed the 22 board rows the two had left; the live proof of goal conditions 4 and 5 (step 10.A; 2026-11-26, [changelog](../changelogs/2026-11-26-rescue-live-proof.md), [evidence](../review/2026-11-21-three-layer-review/live-proof/README.md)) proves condition 5, and condition 4 but its local Claude Code seat, which waits on the owner's login (I-068); the final whole-system review (goal condition 6; 2026-11-27, [changelog](../changelogs/2026-11-27-final-whole-system-review.md)): three rounds over the final trees of both repositories, 158 findings and four notes (162 rows, NEW-530 to NEW-691), none refuted, the third round without a Critical or High, their fixes on both branches; its remainder (2026-11-28): I-077 and I-085 closed, REM-1 to REM-3 and the gates' two chance failures fixed (NEW-692 to NEW-699), and NEW-700, a design row that named a migration the tree has no file of, dated; the clean-environment gates have been run on the final trees (agents_debate on `2f33031`: FAIL, for the owner's rotation and Docker's engine; agents_memory on `4a980994`: PASS in `--fast` mode); of the goal's seven conditions 1, 5 and 6 hold, 2 and 4 hold but for the owner's items, 3 does not hold for the owner's login, rotation and Docker's engine, and 7 holds by these records; 47 of 48 root causes closed; 700 new findings, 12 open; wave L (2026-11-29, [changelog](../changelogs/2026-11-29-wave-l-dev-worker-rows.md)): the dev worker's open rows built on the review branch with its review's two fixes (`c09eb97`..`598f31b`; I-027, I-079, I-080, I-087 and I-088 closed; I-082 and I-086 built, their live part the owner's), and the gate with tier 2 on the wave's tree failing for the owner's two items as before (tests 1379 passed, 201 skipped; tier2 198 passed, 1 failed); 719 new findings, 24 open; the plan stays open for the owner's items and the six rows the wave's notes opened (the board's Open table holds 29 rows, 28 that wait) and the pull requests | Frank (Wave 0, the debater's login, Docker's engine, the live stack of agents_memory, the review's own owner items I-078, I-081, I-084, I-091 and I-096), dev worker (Waves 1 to 10, the live proof, the final review and its remainder, wave L) | in order, the owner's: the debater's login, then the live read canary (`.venv/bin/python tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live`) and one run of `scripts/live_proof.sh` (I-068; it closes I-069 and I-070); Docker Desktop's engine restarted, then both gates (I-089); the leaked credentials rotated (I-001); the live stack of agents_memory up, then `AM_UI_E2E=1 .venv/bin/python -m pytest -m e2e tests/ui` (I-090); D1 to D6 and the keys (I-038); the live Feishu group check and the two checks of row 10.2 (I-033, I-037); the decisions on the key audit acts (I-078), on I-081, on the frontend spec and the token sheet (I-084), on the demo videos (I-065) and on three issues of agents_memory (I-091); a real remote agent (I-071); a second machine (I-060); `codex login`, then the Codex read canary's verdict (I-082: `.venv/bin/python tests/acceptance/scripts/codex_debater_read_canary.py --confirm-live`, exit 0) and the run of I-086's case with the search stack up (`AD_SEARCH_INDEX_LIVE=1 .venv/bin/python -m pytest -q -rs -m tier2 tests/service/test_recall_index_live.py`); then the dev worker's six rows the wave left (I-092 to I-097), none of which blocks a release, and I-083's three rulings; the pull requests against PR #2's branch and agents_memory's `main` (both open since 2026-11-28: #3 and #16, neither merged); rulings F85 to F96, F97 to F103 (wave L, each flagged RULING NEEDED by its author) and the rulings of the join row are product choices the owner may flip on the pull request
| [2026-10-05 Close the review gaps](2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [folder](2026-10-05-close-review-gaps/README.md) | closed 2026-10-05 for the dev-worker scope — M1-M6 done `c720cab`..M6 closure; register 65 rows fixed / rest deferred with reasons | Frank (M0 remainder) | Frank's M0: visibility decision (C-02), rotation confirmations (I-001), push + `v0.1.0` tag + GitHub release (I-002); deferred board at the close: I-025, I-027, I-014, I-015, I-016, I-026, of which the 2026-11-21 rescue plan closed I-025 (Wave 1), I-026 (row 3.2) and I-015 (row 10.2); its final review closed I-014 and I-016 on 2026-11-27 (re-tested item by item: none of I-014's items stands, and I-016's snapshot is built in row 5.2), and I-027's two cosmetic items stayed open until the 2026-11-21 plan's wave L closed them on 2026-11-29 |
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

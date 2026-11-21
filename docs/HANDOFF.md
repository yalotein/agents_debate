# Handoff

Current state of the repository for whoever picks it up next. Replace the
**State** block on every handoff; append one line to **Recent slices**.

## State (as of 2026-11-21, PR #2 open and red, rescue plan proposed)

- **Where the code is:** the product is on
  [`codex/sync-local-updates-2026-11-14`](https://github.com/yalotein/agents_debate/tree/codex/sync-local-updates-2026-11-14),
  open as [PR #2](https://github.com/yalotein/agents_debate/pull/2), not merged.
  On that branch `pytest tests` reports 24 failed and 979 passed, and the CI jobs
  `test`, `secrets` and `container-audit` fail. `main` has been red since 2026-11-02.
- **What the 2026-11-21 review found:** the memory layer (agents_memory v0.3.1) is
  sound; this repository runs local debates but yields a transcript, not a vetted
  result; no remote agent and no second person can join a debate. 48 root causes,
  3 Critical. Read the
  [review](review/2026-11-21-three-layer-review/README.md) first.
- **Do first (Wave 0 and Wave 1 of the
  [rescue plan](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md)):**
  rotate the Firecrawl key and both Feishu app secrets (I-001, owner); put the
  Claude debater on an allow list (I-028: with today's flags a debater read a file
  outside its scratch folder); give human interruptions their own step budget
  (I-029: the fourth one ends a debate); make PR #2 green (I-030).
- **Direction:** this product becomes a tenant of the memory platform (its
  accounts, sessions, teams and keys), with one capability registry generating
  HTTP, CLI and MCP, live shared rooms, a Vue frontend, a claim ledger and remote
  agents over A2A 1.0. Design:
  [plans/2026-11-21-three-layer-rescue/design/](plans/2026-11-21-three-layer-rescue/design/README.md).
- **Owner decisions open:** D1 to D6 in the rescue plan (I-038). The plan proceeds
  on the default of each.
- **Do not:** extend the Streamlit GUI beyond the Wave 1 safety fixes, add an
  account system here, add a model API key surface, or enable Codex seats before
  its read canary is refused on the runner.
- **Uncommitted:** the review, the plan and these records sit uncommitted on the
  local branch `review/2026-11-21-three-layer-review`.
- **Deferred board (unchanged):** I-014, I-015, I-016, I-025 (corrected: the mypy
  job exists and reports 9 errors), I-026, I-027.

## Recent slices

| Date | Slice | Records |
|---|---|---|
| 2026-11-21 | Three-layer review (this repository and agents_memory) and the rescue plan; no code changed | [review](review/2026-11-21-three-layer-review/README.md) · [plan](plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md) · [changelog](changelogs/2026-11-21-three-layer-review.md) · [board](issues/README.md) |
| 2026-11-14 | Codex CLI, search status, prompt controls, refreshed video and user-facing docs | [changelog](changelogs/2026-11-14-codex-and-ui.md) · [PR #2](https://github.com/yalotein/agents_debate/pull/2) |
| 2026-10-05 | M6 closure: register per-row statuses, issues I-018..I-024 closed (I-025 survives — cleanup never ran), I-027 residual deferral, this handoff | [changelog](changelogs/2026-10-05-m6-closure.md) · [lessons](learning/2026-10-05-close-review-gaps-lessons.md) · [board](issues/README.md) |
| 2026-10-05 | M4/M5 independent-review fixes: speech-tag contract, `aborted` export tag, bounded concurrent citation probes | [changelog](changelogs/2026-10-05-m4-m5-review-fixes.md) |
| 2026-10-05 | M5 v0.2 features: memory recall end-to-end, code-verified citations, honest conclusions, contract validator | [changelog](changelogs/2026-10-05-m5-features.md) |
| 2026-10-05 | M3-M4: trust fixes (TDD) and hardening (killpg lifecycle, circuit breaker, reapers, sandbox egress) | [changelog](changelogs/2026-10-05-m3-trust-fixes.md) · [changelog](changelogs/2026-10-05-m4-hardening.md) |
| 2026-10-05 | M1-M2: 3.13 floor + CI causes fixed; records/doc truth, gateway hostname purged | [changelog](changelogs/2026-10-05-m1-perimeter.md) · [changelog](changelogs/2026-10-05-m2-records-truth.md) |
| 2026-10-05 | Close-review-gaps plan written (M0-M6) from the re-review's register and waves | [plan](plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) · [changelog](changelogs/2026-10-05-close-review-gaps-plan.md) |
| 2026-10-04 | Multi-role re-review on `main` @ `2fa5079`; no code changed; records truth pass | [review](review/2026-10-04-multi-role-repo-review/README.md) · [changelog](changelogs/2026-10-04-multi-role-repo-review.md) |

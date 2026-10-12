# 2026-10-05 · Close-review-gaps plan (M0-M6)

## What was done

- Created the tracked plan
  [`docs/plans/2026-10-05-close-review-gaps/`](../plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md)
  turning the 2026-10-04 re-review's 82 register rows into milestones:
  - **M0 (Frank)** — Python-floor decision (recommendation 3.13),
    public-vs-private decision, rotation confirmation, `v0.1.0` tag + release
    after M1 is green.
  - **M1** — perimeter: floor alignment everywhere, `ruff --fix` + black,
    CI matrix, pyproject optional-deps truth (wheel must not silently disable
    the webhook server), mypy decision.
  - **M2** — records/doc truth: CHANGELOG corrections, memory-prerequisite
    wording, LONGPOLL/api.md/README_zh/HOW_TO_DEBATE/ENVIRONMENT fixes,
    hostname placeholder + scanner hostname rule, I-014 update.
  - **M3 (TDD)** — trust fixes: citation flag honesty, mention-context wiring,
    webhook fail-close + example bind, ingest timeouts, Feishu entrypoint
    migration, send-failure handling.
  - **M4** — hardening: fake-claude provider tests, circuit breaker,
    stop_all_providers + reaper, abort-path export, ordered dedup, sandbox
    egress, GUI fixes, logging/pydantic/precheck cleanups.
  - **M5** — v0.2 key features: memory recall end-to-end (two-debate
    acceptance test), code-verified citations, data-derived conclusion,
    contract validator, user-path polish.
  - **M6** — closure: register row statuses, issues closed with commits,
    HANDOFF, learning, indexes.
- Durable tracker and history seeded (`*.track.yaml`, `*.track.history.jsonl`).
- Plans board: new plan active; the 2026-09-04 harden plan closed (its M0
  remainder — rotations, tag — moved into M0 here).
- Issues board: execution order and issue-to-milestone map now point at the
  plan; HANDOFF State and slices updated.

## What was not done

- No code changes; M1 starts after the M0 decisions and the plan-eng-review
  gate (per the workspace coding baseline).
- The review's "not in scope yet" list (Codex, plugin API, Docker debates,
  durable checkpoints, gateway scoping, module splits) stays out of scope,
  each with its existing issue and a written reason.

Related: [[apps/agents_debate/docs/plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps|close-review-gaps plan]], [[apps/agents_debate/docs/review/2026-10-04-multi-role-repo-review/01-findings-register|2026-10-04 findings register]], [[apps/agents_debate/docs/changelogs/2026-10-04-multi-role-repo-review|2026-10-04 re-review changelog]], [[apps/agents_debate/docs/changelogs/2026-10-05-m6-closure|M6 closure changelog]]

# 2026-10-04 · Multi-role re-review of agents_debate

## What was done

- Ran the multirole-review skill against the whole tree on `main` @ `2fa5079`
  (the product branch, pushed 2026-09-26): 5 role reviewers + 5 dimension
  reviewers under one schema, every cheap lead run by the lead first.
- Reproduced the top findings by execution: CI on `main` red since 2026-09-26
  (wheel job fails at pip's Requires-Python refusal; lint at 418 ruff errors);
  `pip install .` refused on Python 3.11; fake arXiv/DOI ids stamped
  `verified=True`; 0 citations across all 56 archives in `outputs/`;
  `state["context"]` has no readers; `create_initial_state` scrambles the
  configured speaker order; no `v0.1.0` tag exists; the repo is private.
- Sent all 25 deduplicated High/Critical findings to five skeptics: 18
  CONFIRMED, 7 DOWNGRADED with quoted reasons, 0 refuted.
- Ran the completeness critic: 8 new findings (CRIT-01..08) added to the
  register; three score corrections argued (security, testing, user).
- Wrote the report folder
  [`docs/review/2026-10-04-multi-role-repo-review/`](../review/2026-10-04-multi-role-repo-review/README.md)
  (15 files: index, executive summary, register, 5 role files, 5 dimension
  files, critic, remediation plan) and linked it from `docs/review/README.md`
  and `docs/README.md`.
- Records pass: issue board made truthful (I-017 closed — the push to main
  happened; I-002 shrunk to tag+release; new rows I-018..I-024 mapped to the
  remediation waves); `docs/HANDOFF.md` State block rewritten as of 2026-10-04.

## What was not done

- No code, config, or CI changes — the review is read-only by design; fixes
  belong to the remediation waves (I-018..I-024).
- Credential rotation (I-001) remains Frank's and unverifiable from the repo.
- Not run: live Feishu tenants, real debates, Docker builds, mypy (absent from
  CI) — no environment in scope; limits recorded in the critic file.

## Verdict

Fleet mean 5.85/10 (critic-adjusted 5.45), up from 4.4 on 2026-09-04. The
September code fixes hold; the perimeter (release, CI, install floor) broke
while nobody watched, and the four product differentiators are each one wiring
step short of true. Start at remediation wave 1.

Related: [[apps/agents_debate/docs/review/2026-10-04-multi-role-repo-review/01-findings-register|findings register]], [[apps/agents_debate/docs/changelogs/2026-10-05-close-review-gaps-plan|close-review-gaps plan changelog]], [[apps/agents_debate/docs/plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps|close-review-gaps plan]], [[apps/agents_debate/docs/changelogs/2026-09-04-multi-role-repo-review|2026-09-04 review changelog]]

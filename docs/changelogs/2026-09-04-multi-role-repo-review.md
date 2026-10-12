# 2026-09-04 · Multi-role repository review written

**Branch:** `final-version` @ `995ce76` · **Author:** Claude (Fable 5.1) with Frank Ji · **Type:** docs only, no code changed

## What was done

- Reviewed the whole tree from five roles (architect, AI software developer, project
  manager, first-time user, full-stack developer) and five dimension specialists
  (feature implementation, code quality, security, testing, reliability). Ten
  reviewer agents, three adversarial verifier clusters, one completeness critic.
- Reproduced the headline bugs by running the code in a Python 3.11 environment:
  Pause no-op, GraphRecursionError at `max_rounds >= 9` (3 agents), round advance
  firing on every speech after opening, `pytest tests/` red on a clean checkout,
  wheel omitting subpackages, advertised ruff/black gate failing.
- Wrote the report to
  [`docs/review/2026-09-04-multi-role-repo-review/`](../review/2026-09-04-multi-role-repo-review/README.md):
  README index, executive summary, 66-finding register, ten role/dimension files,
  completeness critic, and a six-wave remediation plan.
- Added [`docs/review/README.md`](../review/README.md) as the reviews index and
  linked it from [`docs/README.md`](../README.md).
- Created this `docs/changelogs/` folder, [`docs/issues/`](../issues/README.md),
  and [`docs/HANDOFF.md`](../HANDOFF.md) as closure records.

## Findings summary

8 Critical, 26 High, 24 Medium, 8 Low after dedup. 57 of 62 High/Critical claims
confirmed by skeptics, 5 downgraded, 0 refuted. One scouting lead (the `skipif`
string) was refuted and is marked as a correction in three role files.

## Immediate actions for the owner

1. Rotate the Firecrawl key in `.mcp.json` and both Feishu app secrets in
   `docs/DEPLOYMENT.md`.
2. Push `final-version` to `main` and tag `v0.1.0`; the default branch is empty.
3. Pick one license.

Full order: [`40-remediation-plan.md`](../review/2026-09-04-multi-role-repo-review/40-remediation-plan.md).

## Not done

No code was changed. No secrets were rotated. Nothing was committed or pushed.

Related: [[apps/agents_debate/docs/review/2026-09-04-multi-role-repo-review/01-findings-register|findings register]], [[apps/agents_debate/docs/review/2026-09-04-multi-role-repo-review/40-remediation-plan|remediation plan]], [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-plan|hardening plan changelog]]

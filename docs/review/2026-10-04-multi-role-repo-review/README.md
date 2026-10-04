# Multi-role Re-review — 2026-10-04

**Repository:** `agents_debate` · **Branch:** `main` @ `2fa5079` (the product; pushed 2026-09-26)
**Method:** 5 roles + 5 dimension specialists, one schema; every cheap lead run by the lead first; 25 High/Critical findings sent to 5 skeptics (0 refuted, 7 downgraded with reasons); top findings reproduced by execution; one completeness critic.

## Bottom line

**5.85 / 10 fleet mean (5.45 critic-adjusted), up from 4.4 in September.** The September code findings are genuinely closed and the suite is green — but the perimeter broke while nobody watched: pip now refuses the interpreter the README blesses, **CI on main has been red since 2026-09-26** (two independent causes, unrecorded), the "tagged" v0.1.0 release never happened, and the repo is private while the README addresses a stranger. The four product differentiators (verified citations, @mention replies, consensus scoring, memory recall) are each one wiring step short of true — the code exists and is 60-80% wired, then stops.

**Start here:** [40-remediation-plan.md](40-remediation-plan.md) Wave 1 row 1.1 (the visibility decision), then the floor decision (1.3) and the CI repair (1.4).

## Score table

| Lens | Score | Verdict one-liner |
|---|:---:|---|
| Architect | 6.0 | Engine honest; install floor, dual deps, stale topology doc |
| AI developer | 5.0 | Citations laundered, mentions blind, webhook fails open |
| Full-stack | 6.0 | GUI/worker contract textbook; packaging and Docker config drift |
| Project manager | 5.5 | M1-M6 executed; tag, visibility, CI, boards open |
| First-time user | 4.0 | GUI works; road breaks at clone/floor/login-check |
| Feature implementation | 6.5 | 9/14 IMPLEMENTED; gaps are differentiators one wire short |
| Code quality | 5.5 | Real tests, zero bare excepts; 258 prints, dual stacks drifting |
| Security | 6.5* | Control plane closed; documented path open, sandbox permits egress |
| Testing | 6.5* | Hermetic suite; citation layer + provider untested; CI red |
| Reliability/ops | 6.5 | Old fixes hold; ingest can wedge, no reaper, no breaker |
| **Mean** | **5.85** | *Critic-adjusted 5.45 (security ~3.5, testing ~5.0, user 5.0)* |

## Criticals (2)

1. **The release does not exist.** CHANGELOG.md:7 says "First tagged release"; no v0.1.0 tag locally or on origin; GitHub shows no release. ([C-01](01-findings-register.md))
2. **The audience cannot get in.** The repo is private with no tarball; README.md:112's first command fails for the stranger the README (and its ⭐ ask) addresses. ([C-02](01-findings-register.md))

## Reproduced (commands run by the lead, 2026-10-04)

| Claim | Command | Result |
|---|---|---|
| CI red on main | `gh run list --limit 5` + `gh run view 36234252931 --log-failed` | 5 consecutive failures since 2026-09-26; wheel job dies at pip Requires-Python refusal; test job at Lint — 418 ruff errors, 301 auto-fixable |
| Documented install refused | `.venv/bin/pip install . --dry-run` | `ERROR: Package 'agents-debate' requires a different Python: 3.11.14 not in '>=3.13'` |
| Fake citations stamped verified | `extract_resources_from_text("...arxiv.org/abs/9999.99999 ... DOI: 10.9999/fake.999")` | Both resources returned with `verified=True` |
| Citations never captured | count `resources` across `outputs/debate_*.json` | 56 archives, **0** total message resources |
| Mention context dead | `grep '\["context"\]' agents_debate/` | Only the writer (agent_node.py:92); zero readers |
| Memory recall discarded | read `provider_agent.py:89` | Docstring: "memory_context: Optional memory context (not used for provider agents)" |
| Release artifacts | `git tag -l`; `gh repo view` | No tags; private; latestRelease null |
| Speaker order scrambled | `create_initial_state` with X,Y,Z,W | `agent_order == ['Y_support', 'W_neu', 'X_support', 'Z_opp']` |
| Suite state | `.venv/bin/python -m pytest tests/ -q` | 62 passed, 1 skipped |

Not run: live Feishu tenant behavior, real debates, Docker build, mypy (absent from CI) — no credentials/environment in scope; see [30-completeness-critic.md](30-completeness-critic.md).

## Reading order

1. [00-executive-summary.md](00-executive-summary.md) — top ten, effort table, key features left
2. [01-findings-register.md](01-findings-register.md) — 82 deduplicated rows with skeptic verdicts
3. [40-remediation-plan.md](40-remediation-plan.md) — 4 waves, row one is startable today
4. Role files: [10-architect](10-architect.md) · [11-ai-developer](11-ai-developer.md) · [12-fullstack](12-fullstack.md) · [13-project-manager](13-project-manager.md) · [14-user](14-user.md)
5. Dimension files: [20-feature-implementation](20-feature-implementation.md) · [21-code-quality](21-code-quality.md) · [22-security](22-security.md) · [23-testing](23-testing.md) · [24-reliability-ops](24-reliability-ops.md)
6. [30-completeness-critic.md](30-completeness-critic.md) — what the fleet missed, score corrections, 8 new findings

## Methodology and conventions

- Same skill, schema, and 0-10 anchors as the [2026-09-04 review](../2026-09-04-multi-role-repo-review/README.md); this run re-checks that review's fixes and grades the current tree.
- Every finding cites `file:line` with a verbatim quote; claims that failed verification would be listed, not deleted (none were).
- Dedup on `(file, summary[:60])`; skeptics refute-by-default in clusters with the lead's run results attached; verdicts CONFIRMED / DOWNGRADED / REFUTED / UNVERIFIED.
- Secrets and deployment identifiers are named by location only; the private gateway hostname found in `.env.example:17` / `utils/llm.py:212` is redacted throughout (fix in Wave 2.7).
- Runs executed against the project `.venv` (Python 3.11.14) — itself evidence for the floor mismatch (H-01).

# Issues

Open follow-ups with an owner and a source. Close by moving the row to the
Closed table with the commit that fixed it.

Execution order and acceptance checks live in the
[2026-09-04 hardening plan](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md).
Issue-to-milestone map: I-001, I-002, I-003 = M0; I-005, I-006, I-008 = M1;
I-007 = M2; I-004, I-009 = M3; I-011 = M4; I-015, I-016 = M5 (decided and deferred); I-003, I-012, I-013 = M6; I-014 deferred.
M1 through M6 are complete; the open rows below are all that remain.

## Open

| ID | Priority | Issue | Source | Owner | Status |
|---|---|---|---|---|---|
| I-001 | P0 | **Rotate** the Firecrawl key and both Feishu app secrets at their providers. The literals are already replaced with environment references, but the values remain in git history | [review C-02, C-03](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical) | Frank | open; code half done in `6ebeb01` |
| I-017 | P1 | Review and merge [`fix/harden-from-review-2026-09-04`](https://github.com/yalotein/agents_debate/tree/fix/harden-from-review-2026-09-04) into `final-version`. It is a strict fast-forward today; that decays as `final-version` moves. `README.md`, `README_zh.md` and `gui/app.py` overlap rebeccaz4's 2026-09-03 work, so those hunks need reading, not accepting | this session, 2026-09-04 | Frank (with rebeccaz4 on the README) | open, pushed and awaiting review |
| I-002 | P0 | Push `final-version` to `main`, tag `v0.1.0`; the default branch is still two files. Blocked on I-017 | [review C-01](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical) | Frank | open, needs `gh auth` |
| I-014 | P3 | [Split `gui/app.py` and `core/state.py`](2026-09-04-split-oversized-modules.md) under the 500-line rule. Deferred: no GUI test exists to catch a regression; the issue names the target structure and the smoke test to write first | [review M-05](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#medium) | unassigned | open, deferred |
| I-015 | P2 | [Docker image cannot run a debate](2026-09-04-docker-image-cannot-run-debates.md): no Claude CLI, `curl` healthcheck, `README.md` excluded yet copied, wrong Feishu variable names | [review C-07](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical) | unassigned | open, deferred past v0.1; removed from the README instead |
| I-016 | P3 | [Checkpoints do not survive a restart](2026-09-04-durable-checkpoint-store.md). The per-debate thread id is fixed; the durable store is deliberately deferred | [review H-22](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#high) | unassigned | open, deferred past v0.1 |

## Closed

| ID | Issue | Closed by |
|---|---|---|
| I-004 | Feishu token required when configured; control-route secret; loopback bind | `05e9daa` |
| I-005 | `request_pause` clears `pause_event`; `resume()` added; dead flag removed | `597a07b` |
| I-006 | `recursion_limit` passed at both `graph.invoke` sites | `597a07b` |
| I-007 | Round advance counts speakers in the round; stage derived from position | `52e1b52` |
| I-008 | `packages.find`; wheel built and imported in CI | `597a07b` |
| I-009 | Debaters deny Bash, Write, Edit and Task; speeches run in a scratch dir | `05e9daa` |
| I-010 | Superseded by I-015 once the decision was taken to remove Docker from v0.1 | decision, 2026-09-04 |
| I-011 | Script tests moved to `examples/`; gateway, graph and auth tests; CI | `6ebeb01` |
| I-003 | License aligned to MPL-2.0 across README, README_zh, pyproject, CONTRIBUTING, DEPLOYMENT | `5cb3ac3` |
| I-012 | `use_provider_agent=True` is the default; CLI probes `claude`; `overview.md` deleted; codex unregistered; stance reaches the prompt | `5cb3ac3` |
| I-013 | Docs truth: dead links, `config/`, Python floor 3.11, "enforced", "data never leaves" | `5cb3ac3` |

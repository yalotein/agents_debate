# Issues

Open follow-ups with an owner and a source. Close by moving the row to the
Closed table with the commit that fixed it.

Execution order now lives in the
[2026-10-05 close-review-gaps plan](../plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md)
(M0-M6), which carries the re-review's remediation waves; the waves themselves stay in the
[2026-10-04 re-review remediation plan](../review/2026-10-04-multi-role-repo-review/40-remediation-plan.md).
Issue-to-milestone map (2026-10-05 plan): I-001 = M0 (open, Frank);
I-018, I-021 = M1; I-019, I-023 = M2; I-020 = M3; I-022, I-024 = M4;
v0.2 features = M5; closure = M6 — all closed 2026-10-05 except I-002
(closed 2026-10-12, see the Closed table) and I-001 (rotation, Frank).
I-014, I-015, I-016, I-025, I-026, I-027 stay deferred with written reasons.
Historical issue-to-milestone map (2026-09-04 plan): I-001, I-002, I-003 = M0; I-005, I-006, I-008 = M1;
I-007 = M2; I-004, I-009 = M3; I-011 = M4; I-015, I-016 = M5 (decided and deferred); I-003, I-012, I-013 = M6; I-014 deferred.

New rows I-018..I-024 come from the
[2026-10-04 re-review register](../review/2026-10-04-multi-role-repo-review/01-findings-register.md);
IDs in their Source column are that register's finding IDs. I-027 collects the
residues M6's closure verification found unfixed in-tree (per-row statuses in
the register).

## Open

| ID | Priority | Issue | Source | Owner | Status |
|---|---|---|---|---|---|
| I-001 | P0 | **Rotate** the Firecrawl key and both Feishu app secrets at their providers. The literals are already replaced with environment references, but the values remain in git history | [review C-02, C-03](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical) | Frank | open; code half done in `6ebeb01`; rotation confirmable only at the providers (M0.3) |
| I-025 | P3 | Make mypy clean and add the CI job: 120 errors in 24 files at the 3.13 target (orchestrator typing first). mypy stays configured in pyproject as documented intent; adding the job before the cleanup would keep main red. Not closed at M6: the cleanup itself never ran | [M-34](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-as-filed), M1 decision 2026-10-05 | dev worker | open; deferred from M1, survives plan closure |
| I-027 | P3 | Residual polish verified unfixed at M6 closure (register rows L-06, L-07, L-08, L-11 whole; M-E, M-09, M-17, L-05 remainders): `parse_structured_response` still slices the first-to-last fence; silent `except: pass` blocks remain in `utils/memory.py` + `gui/app.py`; Chinese default strings at `core/config.py` / `core/persona.py`; ghost-mode raise still keys off gateway flags at kill-instant; `webhook_server.py` keeps 22 prints with no logging; `FeishuProviderAgent` mention loop hardcodes `Bot_1..3`; CONTRIBUTING's "Before you push" has no branch/PR model and its conda name (`agents_debate`) drifts from `environment.yml` (`agents-debate`); README-vs-installation `.env` step-count drift | M6 closure verification of [the register](../review/2026-10-04-multi-role-repo-review/01-findings-register.md) | dev worker | open, deferred with written reason (none block v0.1.0) |
| I-014 | P3 | [Split `gui/app.py` and `core/state.py`](2026-09-04-split-oversized-modules.md) under the 500-line rule. Deferred: no GUI test exists to catch a regression. Re-review: three more files now exceed 500 (feishu_longpoll_client.py, moderator_node.py, memory.py) — update the issue to name all five | [review M-05](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#medium) + [M-F](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-downgraded-from-high-by-skeptics) | unassigned | open, deferred; five files named since `cd5941a`; tests/test_gui_hardening.py (`6e1504a`) now exists, re-test the deferral before splitting |
| I-015 | P2 | [Docker image cannot run a debate](2026-09-04-docker-image-cannot-run-debates.md): the GUI shell has no Claude CLI or authenticated provider session. Historical build/healthcheck defects are fixed; Path B removes unused integration settings rather than implying support | [review C-07](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical) + [M-D](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-downgraded-from-high-by-skeptics) | unassigned | open; explicitly unsupported for v0.1 and blocking any Docker/remote-Docker claim |
| I-016 | P3 | [Checkpoints do not survive a restart](2026-09-04-durable-checkpoint-store.md). The per-debate thread id is fixed; the durable store is deliberately deferred. The abort-path export (`38fff29`, tagged `aborted` by `dc6bcd9`) now bounds the loss without the dependency | [review H-22](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#high) + [M-32](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-as-filed) | unassigned | open, deferred past v0.1 |
| I-026 | P3 | [Legacy provider fields still on `DebateConfig`](2026-10-05-legacy-debateconfig-provider-fields.md): `ai_provider`/`model`/`api_key` have live readers (flow-control LLM fallback + examples), so M4.8's "drop them" is deferred until flow control has one configuration surface | [plan M4.8](../plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) + 2026-10-05 independent review of M4/M5 | dev worker | open, deferred with written reason |

## Closed

| ID | Issue | Closed by |
|---|---|---|
| I-002 | Tag `v0.1.0` and create the GitHub release. Done 2026-10-05: main pushed with CI green, tag `v0.1.0` (`f824c9e`) cut, GitHub release published on the corrected tree; origin/main == main (verified 2026-10-12 when this row moved here). The old row's "local main carries M1-M6 unpushed" was stale | push + tag + release, 2026-10-05 (`f824c9e`); row moved to Closed 2026-10-12 by the parent docs-consistency pass |
| I-018 | CI red + 5-way floor inconsistency: floor decided 3.13 and aligned everywhere; lint scope pinned (the 418 errors were ruff 0.16's widened defaults); matrix 3.13-only; wheel job installs `whl[server]` and asserts `FASTAPI_AVAILABLE`. The green GitHub run lands with Frank's push | `c720cab` (M1) |
| I-021 | Wheel deps incomplete: `server`/`gui`/`memory` extras in pyproject, requirements.txt is `-e .[...]`, `cryptography` dropped (imported nowhere) | `c720cab` (M1) |
| I-019 | Release-adjacent doc lies: CHANGELOG/release notes corrected with dated strikethroughs; LONGPOLL paths, api.md argv claim, README_zh header, memory-prerequisite truth | `cd5941a` (M2) |
| I-023 | Private gateway hostname purged from `.env.example`, both `utils/llm.py` defaults, and the historical review record; scanner gained the hostname/URL allowlist rule with self-test fixtures | `cd5941a` (M2) |
| I-020 | Trust-claim fixes (TDD): honest `format_valid`/`verified` split, @mention context + resources wired, webhook fail-closed off-loopback + loopback example bind, ingest timeouts, Feishu entrypoint on the provider stack, send failures raise | `d1b63a9` (M3) |
| I-022 | Test debt: citation layer (`d1b63a9`, `40d6bd9`), `ClaudeCodeProvider` behavioral tests (`38fff29`), @mention tests (`d1b63a9`), lint+black over `tests/` (`85bc0fc`); the mypy half was split out as I-025 (open) | `d1b63a9`, `38fff29`, `85bc0fc` (M3/M4; mypy → I-025) |
| I-024 | Send failures raise after real retries (`d1b63a9`); circuit breaker, abort-path export, ordered dedup (`38fff29`) | `d1b63a9`, `38fff29` (M3/M4) |
| I-017 | Review and merge `fix/harden-from-review-2026-09-04`: the work landed on `main` (default branch, full tree, pushed 2026-09-26 per GitHub; local main @ `2fa5079` carries it) | push to main, 2026-09-26; closed by the 2026-10-04 re-review's records pass |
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

# Issues

Open follow-ups with an owner and a source. Close by moving the row to the
Closed table with the commit that fixed it.

Execution order now lives in the
[2026-10-05 close-review-gaps plan](../plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md)
(M0-M6), which carries the re-review's remediation waves; the waves themselves stay in the
[2026-10-04 re-review remediation plan](../review/2026-10-04-multi-role-repo-review/40-remediation-plan.md).
Issue-to-milestone map (2026-10-05 plan): I-001, I-002 = M0; I-018, I-021 = M1;
I-019, I-023 = M2; I-020 = M3; I-022, I-024 = M4; v0.2 features = M5; closure = M6.
I-014, I-015, I-016 stay deferred with written reasons.
Historical issue-to-milestone map (2026-09-04 plan): I-001, I-002, I-003 = M0; I-005, I-006, I-008 = M1;
I-007 = M2; I-004, I-009 = M3; I-011 = M4; I-015, I-016 = M5 (decided and deferred); I-003, I-012, I-013 = M6; I-014 deferred.

New rows I-018..I-024 come from the
[2026-10-04 re-review register](../review/2026-10-04-multi-role-repo-review/01-findings-register.md);
IDs in their Source column are that register's finding IDs.

## Open

| ID | Priority | Issue | Source | Owner | Status |
|---|---|---|---|---|---|
| I-001 | P0 | **Rotate** the Firecrawl key and both Feishu app secrets at their providers. The literals are already replaced with environment references, but the values remain in git history | [review C-02, C-03](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical) | Frank | open; code half done in `6ebeb01`; re-review could not verify rotation |
| I-002 | P0 | Tag `v0.1.0` and create the GitHub release (push-to-main half completed 2026-09-26). CHANGELOG.md:7 says "First tagged release"; no tag exists | [C-01](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#critical) | Frank | open, shrunk to tag + release |
| I-018 | P0 | CI on `main` red since 2026-09-26 (run 36234252931): wheel job fails at pip's Requires-Python refusal, lint at 418 ruff errors; and the Python floor is 5-way inconsistent (pyproject >=3.13 vs README/CONTRIBUTING/Dockerfile/CI 3.11 vs installation.md both). Decide the floor, `ruff --fix`, fix the matrix | [H-01, H-02](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#high) | dev worker | open; remediation wave 1.3-1.4 |
| I-019 | P0 | Release-adjacent doc lies: CHANGELOG.md:22 lists Docker as shipped, CHANGELOG.md:32 claims recall "via the API/CLI", README.md:94,174 says memory is "one env var" (needs the private agents_memory package), LONGPOLL_STATUS.md:17,19,43 dead/doubled paths, docs/api.md:60 nonexistent CLI arg | [H-13, H-16, M-16, M-36, M-37](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-as-filed) | dev worker | open; remediation wave 1.6-1.7 |
| I-020 | P1 | Trust-claim fixes: citation `verified` flag is regex-only (fake DOIs pass; 0 citations in all 56 archives); @mention replies blind (`temp_state["context"]` has no readers, resources dropped); webhook fails open for token-less bots + example binds `0.0.0.0`; no timeouts on the Feishu ingest path; documented Feishu entrypoint runs the legacy minimax stack | [H-04..H-09](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#high) | dev worker | open; remediation wave 2 |
| I-021 | P1 | Wheel deps incomplete: pyproject omits fastapi/uvicorn/streamlit/requests/psycopg2-binary/cryptography, so `pip install agents-debate` silently disables the webhook server; requirements == pins vs pyproject >= floors drift | [H-03](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#high) | dev worker | open; remediation wave 1 (packaging) |
| I-022 | P1 | Test debt for the differentiators: zero tests for the citation layer, for `ClaudeCodeProvider` (killpg/timeout/streaming), and for the @mention branch; mypy configured but never run; lint excludes `tests/` | [H-14, H-15, M-33..M-35](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#high) | dev worker | open; remediation wave 3.1 |
| I-023 | P2 | Provider-identifier hygiene: private gateway hostname shipped as the `MINIMAX_BASE_URL` default in `.env.example:17` and `utils/llm.py:212` (redacted in the report); scanner has no hostname/URL rule, which is why it passed CI | [M-20, M-29](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-as-filed) | dev worker | open; remediation wave 2.7 |
| I-024 | P2 | Feishu send failures swallowed (transcript diverges from the group); no failure circuit-breaker (dead CLI burns 300s per slot); abort path exports nothing; dedup trim on an unordered set re-processes messages | [H-10, M-30, M-32, M-11](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#high) | dev worker | open; remediation waves 2.6, 3.2, 3.4-3.5 |
| I-025 | P3 | Make mypy clean and add the CI job: 120 errors in 24 files at the 3.13 target (orchestrator typing first). mypy stays configured in pyproject as documented intent; adding the job before the cleanup would keep main red | [M-34](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-as-filed), M1 decision 2026-10-05 | dev worker | open; deferred from M1 |
| I-014 | P3 | [Split `gui/app.py` and `core/state.py`](2026-09-04-split-oversized-modules.md) under the 500-line rule. Deferred: no GUI test exists to catch a regression. Re-review: three more files now exceed 500 (feishu_longpoll_client.py, moderator_node.py, memory.py) — update the issue to name all five | [review M-05](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#medium) + [M-F](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-downgraded-from-high-by-skeptics) | unassigned | open, deferred |
| I-015 | P2 | [Docker image cannot run a debate](2026-09-04-docker-image-cannot-run-debates.md): no Claude CLI, `curl` healthcheck, wrong Feishu variable names (re-review: compose still forwards singular names and the GUI never load_dotenvs in-container) | [review C-07](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#critical) + [M-D](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-downgraded-from-high-by-skeptics) | unassigned | open, deferred past v0.1; removed from the README instead |
| I-016 | P3 | [Checkpoints do not survive a restart](2026-09-04-durable-checkpoint-store.md). The per-debate thread id is fixed; the durable store is deliberately deferred. Re-review adds: export on the abort path bounds the loss without the dependency | [review H-22](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#high) + [M-32](../review/2026-10-04-multi-role-repo-review/01-findings-register.md#medium-as-filed) | unassigned | open, deferred past v0.1 |
| I-026 | P3 | [Legacy provider fields still on `DebateConfig`](2026-10-05-legacy-debateconfig-provider-fields.md): `ai_provider`/`model`/`api_key` have live readers (flow-control LLM fallback + examples), so M4.8's "drop them" is deferred until flow control has one configuration surface | [plan M4.8](../plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps.md) + 2026-10-05 independent review of M4/M5 | dev worker | open, deferred with written reason |

## Closed

| ID | Issue | Closed by |
|---|---|---|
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

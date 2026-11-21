# 29 · Memory testing and operations

**Lens:** gate, deploy, backup and restore
**Score:** **6.2 / 10**
**Bottom line:** agents_memory has a strong test suite and an honest local gate, and both pass on 5677bdf. But the parts an operator runs in production are the least tested: the Docker retention job silently skips documents, the restore runbook fails on a fresh host, the documented rate-limit setting never reaches the container, and the release check is re-run until it passes. Safe for a developer on one Mac; not yet safe to run for a pilot team without the fixes below.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Memory layer: testing and operations

**Role:** QA and operations engineer for agents_memory. **Tree:** `the AM checkout`, branch main, commit `5677bdf` (`git describe`: `v0.3.1-30-g5677bdf`). **Score: 6.2 / 10.**

### Scope read

`scripts/gate_local.sh`, `scripts/ci/run_memory_gates.sh`, `scripts/acceptance/` (main, stack, surfaces, cleanup, the retention scenario), `tests/_support/agents_memory_policy.py`, `extensions/memory/conftest.py`, `tests/conftest.py`, the pytest block of `pyproject.toml`, `deploy/Dockerfile.platform`, both platform compose files, `scripts/platform_deploy.py`, `start_all.sh`, `stop_all.sh`, `extensions/memory/migrate.py`, `retention.py`, `retention_job.py`, `retention_documents.py`, `ragflow_index.py`, `ragflow_noop.py`, the health routes in `extensions/platform/app.py` and `gateway/app.py`, `rate_limit.py`, and the docs for acceptance, operations, platform deployment, upgrading to 0.3, testing, contributing, the handoff and the newest changelogs. The vendored `ragflow/` tree was not reviewed.

What I ran: test collection (2,241 tests), the whole suite without a database (1,031 passed, 1,215 skipped, exit 0), the browser suite with `AM_UI_E2E=1`, two small Python checks against the compose file and the retention code, and git history queries. I started no server and no container and made no paid call.

### What is good

- **Tests cannot hit a real database by accident.** `tests/_support/agents_memory_policy.py` strips every ambient DSN (database address) and accepts only a loopback database with `qa` or `test` in its name.
- **Row-level security is rehearsed for real.** `scripts/ci/run_memory_gates.sh` rolls migration 0019 back, checks the result, applies it again and re-runs the isolation tests on every gate run.
- **Acceptance drives real surfaces.** `scripts/acceptance/surfaces.py` calls the HTTP API, both MCP transports, the `am` CLI, the Skill and the gateway as real processes. `kit.py` scans the evidence for leaked secrets.
- **Migrations are careful.** `extensions/memory/migrate.py` is forward-only, one transaction, tracked by file name. Twelve per-migration test files seed old rows and apply each file twice. Released files were changed only in comments.
- **Retention deletes in a safe order.** `extensions/memory/retention.py` removes the index copy first and keeps the row when that fails.
- **The record is honest.** The 0.3.1 changelog lists three failed acceptance runs beside the two that passed.

### Findings, worst first

| Id | Severity | Where | What |
|---|---|---|---|
| MTO-01 | High | `deploy/docker-compose.platform.yml:140` | The Docker retention job gets no tenant key ring. Every document step is skipped and the job exits 0. Quote: `command: ["python", "-m", "extensions.memory.retention_job", "--by", "ops-retention"]`. Executed. |
| MTO-02 | High | `docs/usage/platform-deployment.md:684` | Restore loads the dump before the database roles exist. Quote: `pg_restore --exit-on-error -U am_admin -d agents_memory`. Broken since role creation moved to the `provision` service (commit `91ddeb6`). Its 12 tests use a fake docker and skip on macOS. |
| MTO-03 | High | `deploy/docker-compose.platform.yml:81` | Docs say to set `RATE_LIMIT_PER_MINUTE` in `secrets.env`; compose never passes it. The platform stays at 100 requests per minute in total. Quote: `AGENT_TRUSTED_PROXIES: ${AGENT_TRUSTED_PROXIES:-gateway}` is the only limiter setting passed. Executed. |
| MTO-04 | High | `docs/changelogs/2026-11-21-release-0.3.1.md:57` | The release check is re-run until two passes. Quote: 'The same check failed in 5 of the 32'. A retrieval check that returned 0 chunks with no provider fault shipped unexplained. |
| MTO-05 | High | `tests/ui/test_workbench_content.py:13` | Quote: `pytest.importorskip("playwright.sync_api")`. The browser suite exits 0 with 4 skipped because playwright is not a declared dependency. Eight `ragflow`-only tests run in no gate step. Executed. |
| MTO-06 | Medium | `scripts/gate_local.sh:2` | No hook, no CI. Quote: `# The local release gate (owner decision 4: no hosted CI).` A plain `pytest` is green with 54 percent skipped. Main is 30 commits past the last tag. |
| MTO-07 | Medium | `scripts/gate_local.sh:107` | The gate never runs maintenance jobs as `am_maint`, the production role. |
| MTO-08 | Medium | `scripts/gate_local.sh:153` | The image is built but never started. Quote: `docker run --rm --entrypoint ls agents-memory-platform:gate /app/ragflow/web/dist/index.html &&`. |
| MTO-09 | Medium | `scripts/start_all.sh:40` | Quote: `conda activate "$CONDA_ENV"`. No doc creates that conda environment; the replayed step fails with 'conda: command not found'. The secrets rotation runbook depends on this script. |
| MTO-10 | Medium | `scripts/acceptance/cleanup.py:199` | Retired tenants keep their Elasticsearch index; `residue=0` does not count it; nothing caps tenants (docs say about 250 per node). |
| MTO-11 | Medium | `scripts/gate_local.sh:93` | Quote: `C=${C:-$HOME/.codex/apple-container/Payload/bin/container}`. Any other contributor loses the database half of the gate. |
| MTO-12 | Low | `docs/architecture/testing-and-development.md:146` | The release rule says `scenarios=8/8`; the suite has 10. A partial run satisfies the written rule. |

The three High findings on the operations path share one cause: the acceptance suite starts the platform as native processes with its own environment. Nothing tests the Docker services the way an operator runs them. The acceptance retention scenario even says so: 'the all-teams `retention_job` is never run'.

### Lead verification

| Lead | Result |
|---|---|
| M1 local gate passes | Confirmed and extended. `<review-scratch>/am-gate-db.log` shows fast mode PASS on `5677bdf` with the database: unit 1028, memory gates 1108 plus 12 rehearsal, platform-db 1060, e2e 14 passed and 19 skipped, coverage 90 percent. |
| 1155 tests skip without a database | Confirmed: 1,166 database skips of 1,215 skips in my run. The run prints the count and still exits 0. |
| 41 deselected tests | They are the `e2e` and `ragflow` markers. 33 are selected again by the e2e step (14 run, 19 skip). 8 `ragflow`-only tests run nowhere. |
| Acceptance: real or fake | Real processes and real RAGFlow. But native, not Docker, and no browser. |
| Quick start matches compose | Mostly. Compose 2.20 is checked by `platform_deploy.py`. This machine has Compose 2.15.1, so `check` refuses here. CONTRIBUTING says 2.24.1. |
| Migrations | Forward-only, one transaction, tested per file with old data. No full-chain upgrade test from a 0.2 dump. |
| Backup and restore | Two recipes, one broken, none exercised on a real database since 2026-11-02. |
| Health | `/health` is liveness, `/ready` checks schema and tenancy settings, gateway `/healthz` also needs RAGFlow. So `up --wait` fails when RAGFlow is down even if memory works. |
| RAGFlow absent | `ragflow_noop` returns empty results. Memory save and recall are covered; document search, tenancy, retention of documents and the gateway are not. |
| M2 gateway allowlist | Not checked by this role. |

### Recommendations

1. Fix the Docker retention service and make the job fail loudly when tenancy is not configured.
2. Repair the restore runbook and run one real drill.
3. Pass the rate-limit settings through compose and pick pilot values.
4. Add one compose parity test for every documented setting.
5. Bound the acceptance oracle and keep evidence of failed runs.
6. Add a pre-push hook and let the gate use docker.
7. Make browser and `ragflow` tests fail, not skip, when asked to run.
8. Run maintenance jobs as `am_maint` in the gate and smoke-start the image.

### Three tests that would have caught real bugs

1. **Compose parity test.** Every service that builds a RAGFlow index must receive the tenant key ring and salt. Catches MTO-01, and would have caught the `ragflow-tenants` network bug fixed on 2026-11-21.
2. **Real restore drill.** Dump the gate database, restore it into an empty Postgres exactly as the runbook says. Catches MTO-02 on the day provisioning moved.
3. **Documented-setting passthrough test.** For each setting the docs tell operators to put in `secrets.env`, assert the service lists it. Catches MTO-03.

### Two operational limits to set before a pilot

1. **Request rate.** Choose `RATE_LIMIT_PER_MINUTE` and `RATE_LIMIT_IP_PER_MINUTE` for people plus agents. Today it is 100 per minute for everyone together and cannot be changed in Docker.
2. **Tenant count.** Cap workspaces per Elasticsearch node (about 200, under the documented 250) and alert on shard count, because every user and team is a tenant and retired ones keep their index.

### What this role would do first

Fix MTO-01 today. It is eight lines, it is the only finding where the system tells the operator that data was deleted when it was not, and the same change adds the parity test that guards the other Docker services. Then run one real restore drill before anyone stores pilot data.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| One gate, enforced by a hook, on any container runtime | scripts/gate_local.sh is run by hand. Its database steps need Apple Container at one fixed path under ~/.codex. Without it a contributor sees four FAIL lines or uses --no-db and skips 1,177 tests. | Three tiers with clear owners. Tier 1, every push: pre-push hook runs `gate_local.sh --fast` (lint, secret scan, unit, database steps, coverage, JS). Tier 2, every merge to main: full gate including image smoke. Tier 3, every tag: full gate plus bounded acceptance. The gate starts its throwaway Postgres with `container` or `docker`, whichever exists. | Add scripts/hooks/pre-push (3 lines) and one `git config core.hooksPath` line in CONTRIBUTING. Change gate_local.sh line 93 to look up `container`, then `docker`. Export AM_MAINT_PW and AGENTS_MEMORY_MAINT_DSN in setup_db. |
| Compose parity as a test, not a review habit | tests/test_compose_env.py checks services one by one. Two bugs of the same kind slipped through in one week: ragflow-tenants missing the RAGFlow network (fixed 2026-11-21) and retention missing the tenant key ring (MTO-01). Rate-limit settings are documented but not wired (MTO-03). | One table in the test file: service name, the settings it must receive, the networks it must join. Rules: every service whose command builds a RAGFlow index gets the tenancy names; every setting that config/secrets.env.example documents for the platform appears in the platform environment; every ops job that fails to find its settings exits non-zero. | Add the table and two loops to tests/test_compose_env.py (about 20 lines). Add the six missing environment lines to deploy/docker-compose.platform.yml. Add the tenants-is-None exit to retention_job.main. |
| Restore drill as a gate step | Two different restore recipes exist (operations.md and platform-deployment.md). The second fails on a fresh host. Its only test uses a fake docker and is skipped on macOS, the only platform the gate runs on. | One runbook. One gate step `restore`: dump the gate's throwaway database with pg_dump -Fc, start a second empty Postgres, provision roles, pg_restore --exit-on-error, then read one seeded row as am_app and run `migrate --status`. The step's log is pasted into the release record once per minor release. | Fix the runbook order (one compose run line). Delete the recipe in operations.md and link to the other. Add a `restore` case to gate_local.sh that reuses setup_db and the same container CLI (about 25 lines of shell). |
| A bounded acceptance oracle with failure classes | The rule is two passes in a row with unlimited retries. Pass rate was 2 of 5 for 0.3.1 and 3 of 8 for 0.3.0. Cleanup deletes the index of a failed run, so a 0-chunk retrieval failure cannot be inspected. Residue ignores Elasticsearch indexes. | Each failed check records a class: provider_fault (with the logged provider error) or product. A release needs two passes within three runs and zero product-class failures. A failed run keeps its tenant and index and prints the cleanup command. Residue counts leftover ragflow_* indexes. The summary line says selected=all or partial. | Add a `fault` field to kit.check calls in the assistant and documents scenarios. Add --keep-on-fail to main.py that skips cleanup.retire_tenants when any check failed. Add the index count to cleanup.residue when AM_ACCEPT_ES_URL is set and make that setting required by --require all. Update the rule text in CONTRIBUTING and testing-and-development.md. |
| Named operational limits with one place to read them | Limits exist but are scattered or silent: 100 requests per minute for the whole platform, 50 per address, 20 datasets per workspace, about 250 tenants per Elasticsearch node, 8-hour sessions, 180-second start wait. Only some can be set, and `ragflow_tenants_cli status` does not show how close the deployment is to any of them. | A short limits table in docs/usage/operations.md with setting name, default and pilot value. `am admin status` (or ragflow_tenants_cli status --json) prints current tenants against AM_MAX_TENANTS and the rate-limit values in force. Creating a workspace past the tenant limit answers a clear error instead of failing inside RAGFlow. | Wire RATE_LIMIT_* through compose (MTO-03). Add a tenant count and limit to the existing status JSON (about 10 lines). Add one check in request_tenant that refuses with a catalog error when the count reaches the limit. Write the table. |

## Keys this role needs (names only)

- `AGENTS_MEMORY_TEST_QA_DSN`: Runs the 1,166 database-backed tests; must be loopback with qa or test in the database name. Not needed if the gate starts its own throwaway Postgres.
- `SUPERUSER_DSN, AGENTS_MEMORY_MIGRATE_DSN, AGENTS_MEMORY_DSN, AM_MIGRATE_PW, AM_APP_PW`: Required by scripts/ci/run_memory_gates.sh when a fixed QA Postgres (for example the Pigsty one) is used instead of the throwaway container.
- `AM_MAINT_PW, AGENTS_MEMORY_MAINT_DSN`: Runs retention and tenant jobs as am_maint in the gate (closes MTO-07).
- `RAGFLOW_API_KEY, RAGFLOW_BASE_URL`: Acceptance scenarios repros, documents and retention, and the live ragflow-marked tests.
- `RAGFLOW_PROVISIONER_EMAIL, RAGFLOW_PROVISIONER_PASSWORD, AM_RAGFLOW_TOKEN_KEYS, AM_RAGFLOW_TENANT_SALT`: Per-workspace tenants: the tenancy and datasets scenarios, /ready, and the fixed Docker retention job.
- `DASHSCOPE_API_KEY, DASHSCOPE_EMBED_MODEL`: The embedding model RAGFlow uses to parse and search documents in acceptance runs (paid calls).
- `RAGFLOW_LLM_API_KEY or OPENAI_API_KEY, AM_ACCEPT_LLM_MODEL (or OPENROUTER_CHAT_MODEL)`: The assistant and investigations-narrative acceptance checks (up to 15 paid model calls per run).
- `A2A_ALPHA_KEY, A2A_BETA_KEY, A2A_GAMMA_KEY, A2A_WEB_KEY, A2A_FLEET_PG_PASSWORD`: The three-agent A2A test fleet and the a2a acceptance scenario; generated by scripts/gen_secrets.sh.
- `AM_ACCEPT_ES_URL`: Lets acceptance cleanup drop retired tenants' Elasticsearch indexes and lets us measure the index leak (MTO-10).
- `AM_UI_E2E, AM_UI_OWNER_KEY, AM_UI_MEMBER_KEY, AM_UI_EMPTY_KEY`: The browser suite in tests/ui against a running gateway (also needs playwright installed).
- `MAIL_BACKEND with RESEND_API_KEY and MAIL_FROM, or SMTP_HOST and MAIL_FROM`: The login acceptance scenario sends one real email; also invites and password reset in a pilot.
- `AM_POSTGRES_PASSWORD, AM_APP_PASSWORD, AM_MIGRATE_PASSWORD, AM_MAINT_PASSWORD`: The Docker platform stack and a real restore drill; generated by `platform_deploy.py init`, nothing to supply by hand.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| MTO-01 | CONFIRMED | Could not refute. The retention service environment (lines 141-145) lists only AGENTS_MEMORY_MAINT_DSN, RAGFLOW_BASE_URL and RAGFLOW_API_KEY; the overlay file adds only a network. RagflowTenants.from_env returns None without AM_RAGFLOW_TOKEN_KEYS and AM_RAGFLOW_TENANT_SALT (ragflow_tenants.py:119-120), for_scope then raises 'preparing' (ragflow_index.py:141-142), and retention_documents.py:92-93 swallows it. I ran enforce_documents with that environment: tenants None, is_noop False, result corpus_failures 0 and live_document_ids None. retention.py:360 counts only index_failures + corpus_failures, so retention_job exits 0. For an archived team purge_archived_team deletes the Postgres rows, then skips dataset deletion because the listing is incomplete (line 274) and skips tenant retirement because tenants is None (line 289). No guard exists: tests/test_compose_env.py:102 checks only platform and ragflow-tenants, and the acceptance scenario says the all-teams job is never run. scripts/platform_deploy.py:220 runs exactly this service. High fits: wrong behavior on the documented nightly path. |
| MTO-02 | CONFIRMED | Could not refute by reading; pg_restore itself was not run (no containers allowed). Line 684 is as quoted, and lines 675-676 start only the postgres service. The postgres service today has only POSTGRES_USER and POSTGRES_PASSWORD (compose lines 7-11); roles are created by the one-shot provision service (lines 21-33), which the runbook never runs before the load. Commit 91ddeb6 deleted docker/postgres-init.sh, which used to create the roles inside the postgres container, and the restore lines date from 1fc9fa9 (2026-11-02), before that change. The dump is a plain `pg_dump -Fc` (line 593) with owners and grants; the schema and tables are owned by am_migrate (provision.py:126-144 connects as the migrate role to create the schema) with default privileges to am_app. Restoring that into a server without those roles fails on the first OWNER TO statement. The only test is the fake-docker mock, skipped off Linux (tests/test_d05_runbook_mock.py:65-66). No prior review record closes this. The second recipe in docs/usage/operations.md:103-104 (psql -f, no role step) has the same missing step, though psql would continue past the errors instead of stopping. High fits: documented disaster-recovery path is broken; the dump itself is not lost, so not Critical. |
| MTO-03 | CONFIRMED | Could not refute. I parsed the compose file: platform has no RATE_LIMIT_* key and no service has env_file; the image excludes secrets.env (.dockerignore) and platform_deploy.py passes it only as --env-file for interpolation. The limiter reads RATE_LIMIT_PER_SECOND, RATE_LIMIT_PER_MINUTE, RATE_LIMIT_BURST_SIZE and RATE_LIMIT_IP_PER_MINUTE from the process environment (rate_limit.py:168-181, rate_limit_buckets.py:54-60), with defaults 100 per minute for the whole process and 50 per address; the global limiter is one bucket shared by every request (rate_limit.py:204-210, 249). It is wired into the app (app.py:196-200). Three current documents tell operators to set these in secrets.env: upgrading-to-0.1.3-and-0.2-rc.md:77, config/secrets.env.example:107-113 ('a multi-user deployment ... raises the last two') and docs/architecture/agent-services.md:71-72. The project's own suite raises both to 6000 (scripts/acceptance/stack.py:57). No test asserts the pass-through. High is at the upper edge but holds: a documented operator setting is silently ignored on the Docker path, and the default is a 100-per-minute cap for the whole team. The workaround is a compose edit. |
| MTO-04 | **[Correction]** High → Medium | Every quoted fact checks out: line 44 'Five runs, two passed', line 57 as quoted, docs/HANDOFF.md:61 're-run until two consecutive passes', and the issue file records 3 of 8 passes on the final 0.3.0 commit and that run 3's 0-chunk retrieval is not explained by a logged provider fault. The acceptance suite has no keep-on-failure option. But the High rests on an unproven product defect. The 'race between indexing and search, one time in six' is a guess: only one instance (run 3) is recorded as unexplained, and the issue file attributes earlier failures of the same check to a failed query embedding. The record does not lie: the changelog discloses the failed runs and the unexplained check, and the issue file already carries the same next step (keep the tenant index and inspect the chunk on the next failure). What is proven is a release oracle with no retry bound, which cannot block an intermittent bug. That is process debt, so Medium. It returns to High if the reviewer's first check (20 assistant runs with cleanup off) shows a 0-citation miss while the chunk is present in Elasticsearch. |
| MTO-05 | **[Correction]** High → Medium | Partly refuted. Confirmed: line 13 is as quoted; playwright is absent from pyproject.toml and uv.lock and from the venv; the gate e2e step (scripts/gate_local.sh:178) does not set AM_UI_E2E, so the four modules always skip there; the 0.3.1 record lists no browser run; and tests marked ragflow but not e2e are selected by no gate step (I collected 13, not 8). Refuted: the claim that the run 'reports success' with exit 0. I ran `AM_UI_E2E=1 pytest -m e2e tests/ui -rs` in the project venv: it printed '4 skipped' with reason 'could not import playwright.sync_api' and exited 5 (no tests collected), not 0. A maintainer sees '4 skipped in 0.01s', never 'passed', and a script sees a non-zero exit. The skip is also a recorded design choice, not an accident: the rescue plan (phase-5-human-ui.md:748-749) specifies importorskip and a live check outside the gate, and tests/README.md:46 says the suite runs only with AM_UI_E2E=1 and a live gateway. Also, item R4 (c5a0207) changed the RAGFlow web fork with its own vitest tests, not the Workbench. So this is not a test that lies; it is an undeclared dependency plus an opt-in suite and 13 live tests that no gate or release rule requires. That is a coverage gap: Medium. |

# Harden and fix agents_debate from the 2026-09-04 review

Date: 2026-09-04
Status: M1 through M6 complete (2026-09-04, commits `597a07b`..`5cb3ac3`);
M0 open and Frank's

| Milestone | Status | Record |
|---|---|---|
| M0 secrets, branch, ownership | open, Frank | [I-001, I-002](../../issues/README.md) |
| M1 one-line correctness | done `597a07b` | [changelog](../../changelogs/2026-09-04-hardening-m1-m4.md) |
| M2 round advance and stages | done `52e1b52` | [changelog](../../changelogs/2026-09-04-hardening-m1-m4.md) |
| M3 control plane and tool policy | done `05e9daa` | [changelog](../../changelogs/2026-09-04-hardening-m1-m4.md) |
| M4 tests and CI | done `6ebeb01`, `772af9f`, `1fe66f6` | [changelog](../../changelogs/2026-09-04-hardening-m1-m4.md) |
| M5 Docker and checkpoints | done `8efde24`, durable store deferred as [I-016](../../issues/2026-09-04-durable-checkpoint-store.md) | [changelog](../../changelogs/2026-09-04-hardening-m5-m6.md) |
| M6 docs truth and cleanup | done `5cb3ac3`, module split deferred as [I-014](../../issues/2026-09-04-split-oversized-modules.md) | [changelog](../../changelogs/2026-09-04-hardening-m5-m6.md) |

Three items were deferred with a written reason rather than dropped: the
Docker image ([I-015](../../issues/2026-09-04-docker-image-cannot-run-debates.md),
removed from the README instead), the durable checkpoint store (I-016, adds a
dependency for a resume path nobody asked for) and the oversized-module split
(I-014, no GUI test exists to catch a regression).
Branch: `fix/harden-from-review-2026-09-04` @ `5cb3ac3`, off `final-version` @ `995ce76`
(merge order: this branch → `final-version` → `main` + tag)
Owner: Frank (P0 decisions and credential rotation); dev worker for code milestones
Source: [2026-09-04 multi-role review](../../review/2026-09-04-multi-role-repo-review/README.md),
[finding register](../../review/2026-09-04-multi-role-repo-review/01-findings-register.md),
[remediation waves](../../review/2026-09-04-multi-role-repo-review/40-remediation-plan.md),
[issue board](../../issues/README.md)

## Goal statement (set 2026-09-04)

Make `agents_debate` a repository a stranger can clone from `main`, install
with `pip install .`, run from the README, pause and resume, and trust: no
committed secrets, no open control plane, debaters without shell access by
default, a test suite green on a clean checkout, and docs that match the code.
Evidence of done is the eight-item main outcome in the tracker, and every
finding in the review register is either fixed, deliberately deferred with a
reason in `docs/issues/`, or refuted.

Decisions taken 2026-09-04: keep MPL-2.0 and align the five MIT/Apache
mentions; remove Docker from the v0.1 README and keep the Dockerfile with a
GUI-only note; code milestones M1..M6 are executed in-session by Claude with
a stop at each milestone commit point for Frank's review; M0 credential
rotation, push to `main`, and the tag stay with Frank.

## Goal and scope

Turn `final-version` into a v0.1 that a stranger can clone, install, run, pause,
and trust, with no committed secrets, no open control plane, and a test suite
that is green on a clean checkout. The review's 66 findings are grouped here
into seven milestones with one observable acceptance outcome each. Out of
scope for this plan: Codex provider, GUI memory recall, plugin API, and any new
agent stack (see the review's "What not to do yet").

## Existing docs used as input

- The review folder above, in particular the register IDs cited per step.
- `CLAUDE.md` golden rules (ProviderAgent only; no LLM API keys; docs in English).
- The 2026-09-01 plan
  [`20260901_plan_completion_and_docs.md`](../20260901_plan_completion_and_docs.md),
  whose Phase 4.4 release step is superseded by M0 here.

## Milestones

Each milestone is one coherent behavior. Checkpoints inside a milestone gather
evidence; they do not require a commit. Commit at milestone acceptance.

### M0 · Secrets, branch, license, ownership (P0, Frank, ~1 h)

Register: C-01, C-02, C-03, C-04, H-17. Issues I-001, I-002, I-003.

| Step | Change | Owner |
|---|---|---|
| 0.1 | Rotate the Firecrawl key; replace the literal in `.mcp.json` with `${FIRECRAWL_API_KEY}` | Frank |
| 0.2 | Rotate both Feishu apps' secrets; replace the values in `docs/DEPLOYMENT.md` (two blocks) with `<app-secret>` | Frank |
| 0.3 | License decided 2026-09-04: keep MPL-2.0; change the five MIT/Apache mentions | dev |
| 0.4 | `pyproject.toml` authors and URLs to Yalotein | dev |
| 0.5 | After M1 lands: `git push origin final-version:main`, tag `v0.1.0`, push the tag | Frank |

Acceptance: `git grep -nE 'fc-[0-9a-f]{20,}|APP_SECRET_[0-9]=[A-Za-z0-9]{16,}'`
returns nothing; `rg -n "MIT|Apache" README.md README_zh.md pyproject.toml
CONTRIBUTING.md docs/DEPLOYMENT.md` returns nothing; `origin/main` file count
equals `final-version`; tag exists.

Decision needed before 0.3 can run: license. Decision needed before 0.5: none,
but 0.5 waits for M1 so `main` never carries the pause bug.

### M1 · One-line correctness, one commit (P1, dev, ~1 h)

Register: H-01, H-02, C-08, H-07, H-08, H-25, L-01, H-19, H-09.
Issues I-005, I-006, I-008.

| Step | File | Change |
|---|---|---|
| 1.1 | `agents_debate/core/message_gateway.py` | `request_pause` calls `self.pause_event.clear()`; add `resume()` that sets it; delete `pause_requested` and `check_pause`; `gui/app.py` resume button calls `resume()` |
| 1.2 | `agents_debate/orchestrator.py`, `gui/app.py` | Pass `{"recursion_limit": 2 * len(agents) * max_rounds + 10}` in both `graph.invoke` configs |
| 1.3 | `pyproject.toml` | `[tool.setuptools.packages.find] include = ["agents_debate*"]` |
| 1.4 | `requirements.txt` | Add `streamlit>=1.40` |
| 1.5 | `agents_debate/__init__.py` | Export `TerminationConfig`, `FlowControlConfig`, `MemoryConfig` |
| 1.6 | `agents_debate/core/config.py`, `orchestrator.py` | Add `enable_research: bool = True`; read the field, not `model_dump().get` |
| 1.7 | `agents_debate/orchestrator.py` | `export_path = None` before the try; drop the `locals()` guard |
| 1.8 | `agents_debate/prompts/__init__.py` | Termination prompt keys become `consensus_level` / `convergence_score` |
| 1.9 | `tests/test_provider_agent.py` | Remove the nonexistent `AgentType` import (file moves in M4) |

Acceptance, all in a clean venv with `claude` absent from PATH:
- `pip wheel . --no-deps -w /tmp/w && pip install /tmp/w/*.whl && python -c "import agents_debate.core.config"` exits 0.
- A threaded check: start `wait_if_paused()` in a thread, call `request_pause()`, assert the thread is still alive after 0.3 s, call `resume()`, assert it exits.
- Fake-agent harness (three fakes, `prebuilt_agents=`, `max_rounds=20`) runs without `GraphRecursionError`.
- `pytest tests/test_basic.py tests/test_memory_integration.py` green.

### M2 · Round advance and stage ladder (P1, dev, ~2 h)

Register: H-03, H-04, M-01, H-20. Issue I-007.

| Step | File | Change |
|---|---|---|
| 2.1 | `agents_debate/nodes/moderator_node.py` `_select_next_speaker` | "Everyone has spoken" means every name in `agent_order` has a message with `round_number == current_round` and role AGENT; Human and system messages do not count |
| 2.2 | `moderator_node.py` `_advance_stage` | Round increments only on a full rotation; stage is derived from round position (opening on 1, closing on `max_rounds`, rebuttal/counter/additional cycling between); delete the fixed ladder that ends at CONCLUDED |
| 2.3 | `moderator_node.py` heuristic | Either read `consensus_threshold` and `idle_rounds` and compute a real overlap metric, or delete the three unused `TerminationConfig` fields and stop showing "Consensus 50%" |

Acceptance: fake-agent harness with three agents, five rounds, early stop off
yields 15 agent speeches, five per agent, three per round, and the transcript's
`round_number` sequence is 1,1,1,2,2,2,…,5,5,5. This harness becomes
`tests/test_graph.py` in M4.

### M3 · Control plane and tool policy (P1, dev, ~4 h)

Register: C-05, C-06, H-13, H-21, H-05, H-14, H-11. Issues I-004, I-009.

| Step | File | Change |
|---|---|---|
| 3.1 | `server/webhook_server.py`, `providers/feishu_provider.py` | When a verification token is configured for a bot, reject requests that omit or mismatch it; load `FEISHU_VERIFICATION_TOKEN_{i}` in `from_env`; implement Lark AES event decryption or delete `encrypt_key` from `.env.example` |
| 3.2 | `server/webhook_server.py` | FastAPI dependency checking `X-Debate-Token` against `DEBATE_CONTROL_TOKEN` on every `/api/*` route |
| 3.3 | `server/webhook_server.py` | Default `host="127.0.0.1"`; `0.0.0.0` only when `WEBHOOK_HOST` says so |
| 3.4 | `providers/feishu_longpoll_client.py` | Skip messages whose sender type is `app` |
| 3.5 | `providers/claude_code_provider.py`, `orchestrator.py` | Default `disallowed_tools=["Bash","Write","Edit","Task"]` unless `provider_config` overrides; run each speech in a temp `work_dir`; policy lives in `DebateOrchestrator.setup`, not the GUI |
| 3.6 | `docker-compose.yml` | Publish `127.0.0.1:8501:8501` |
| 3.7 | `nodes/agent_node.py` | Catch the "speech aborted by interrupt" `RuntimeError` and route silently to the moderator instead of appending "(Speech failed)" |

Acceptance: `tests/test_webhook_auth.py` (written here, four `TestClient`
cases: token-less webhook 401, wrong token 401, control route without secret
401, with secret 200) is green; `claude --help` argv captured from a fake
provider shows `--disallowedTools Bash,Write,Edit,Task`.

### M4 · Tests and CI (P2, dev, ~4 h)

Register: H-09, H-10, H-24, M-19, H-23, M-17, M-18. Issue I-011.

| Step | Change |
|---|---|
| 4.1 | Move `tests/test_orchestrator_provider.py` and `tests/test_provider_agent.py` to `examples/run_*.py`; rewrite `tests/test_human.py` as two assert-based tests |
| 4.2 | `tests/test_message_gateway.py`: pause blocks, resume releases, stop-while-paused returns True, interrupt round-trip |
| 4.3 | `tests/test_graph.py`: the M2 harness plus the M1 recursion check |
| 4.4 | `tests/test_webhook_auth.py` from M3 |
| 4.5 | `.github/workflows/ci.yml`: clean venv, wheel build and import, `pytest tests/` with `claude` absent, `ruff check agents_debate/`, `black --check agents_debate/ gui/` |
| 4.6 | Fix the 8 ruff findings (move `load_dotenv()` into `main()`, replace bare excepts); run black |

Acceptance: CI green on the branch; `pytest tests/` green locally with `claude`
absent from PATH; ruff and black clean.

### M5 · Docker (P2, decision then ~2 h or 10 min)

Register: C-07, H-22. Issue I-010.

Decided 2026-09-04: remove Docker from the README now, keep the Dockerfile
with a "GUI only, bring your own CLI" note, and file the full image fix (Node +
Claude CLI, urllib healthcheck, drop `./config` mount, `FEISHU_*_1..4` env
names, stop ignoring `README.md` in `.dockerignore`) as a deferred issue.

Acceptance if removed: README and README_zh no longer promise "one-command
Docker". Acceptance if fixed: `docker compose up` reports healthy and the GUI
Start button is enabled inside the container.

Separately, H-22 (in-process `MemorySaver`, constant `thread_id`) moves to
`SqliteSaver` under `outputs/` with a per-debate UUID. Acceptance: a debate
survives a Streamlit restart at the checkpoint boundary.

### M6 · Docs truth and architecture cleanup (P3, dev, ~2 h)

Register: H-06, H-26, H-16, H-15, H-12, M-14, M-15, L-05, M-20, M-21, M-22,
L-07, L-08, H-18, M-02, M-03, M-04, M-05. Issues I-012, I-013, I-014.

| Step | Change |
|---|---|
| 6.1 | `use_provider_agent=True` as the orchestrator default; CLI probes `shutil.which("claude")` instead of API keys; delete `docs/architecture/overview.md` and the OpenRouter recommendation in `CLAUDE.md` |
| 6.2 | Pass `stance` through `create_provider_agent` into the system prompt, or remove the GUI stance selector and the README stance example |
| 6.3 | Rebuild `examples/feishu_debate.py` on `FeishuProviderAgent`; abort under two bots; read bot display names from env |
| 6.4 | README wording: citations are format-checked, not verified; drop "enforced"; say where data goes |
| 6.5 | One Python floor (3.11), real paths, no `config/`, no conda env, links that resolve, roadmap without the Docker double entry, drop the stale LangGraph 0.3 pin note |
| 6.6 | Wire `TerminationNode` with typed edges or delete it and the diagram; delete `PersonaAgentV2`, `AgentStateV2`, `create_initial_state_v2`; unregister `codex` until implemented |
| 6.7 | Split `gui/app.py` into `gui/i18n.py`, `gui/runtime.py`, `gui/pages/*.py`; move citation helpers out of `core/state.py` |

Acceptance: every link in `README.md`, `CLAUDE.md`, `docs/README.md` resolves;
no file over 500 lines; `rg -n "PersonaAgentV2|create_initial_state_v2"` is
empty; a fresh reader of the README reaches a running debate without hitting a
false statement.

## Sequencing and dependencies

```
M0 (0.1-0.4)  ──┐
M1 ──────────────┼──► M0 step 0.5 (push main, tag)
M2 ──────────────┤
M3 ──────────────┼──► M4 (tests wrap M1, M2, M3)
M5 decision ─────┤
M6 ──────────────┘
```

M1, M2, M3, M6 touch different files and can run in parallel by different
workers; M4 consumes their harnesses. M0 steps 0.1 and 0.2 are independent of
everything and should happen first. M5 waits on one decision.

## Verification strategy

Fine-grained checks only where the review found silent failures: the pause
event, the round counter, the webhook auth, the wheel contents. Everything else
is one coherent change plus the milestone acceptance check. The fake-agent
harness used in the review is the primary tool; it runs in 0.2 s with no CLI
and no keys.

## Privacy risk

Steps 0.1 and 0.2 handle live credentials. Values are never pasted into this
plan, the tracker, or commits. History rewrite is optional once rotated; the
repo is private.

## Records

- Tracker: `2026-09-04-harden-and-fix-from-review.track.yaml` (this folder)
- Issues: [`docs/issues/README.md`](../../issues/README.md) I-001 through I-014
  map onto the milestones above
- Changelog on acceptance of each milestone: `docs/changelogs/YYYY-MM-DD-<milestone>.md`
- Handoff: [`docs/HANDOFF.md`](../../HANDOFF.md) points here

Related: [[apps/agents_debate/docs/review/2026-09-04-multi-role-repo-review/01-findings-register|2026-09-04 findings register]], [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m1-m4|hardening M1-M4 changelog]], [[apps/agents_debate/docs/learning/2026-09-04-review-lessons|2026-09-04 review lessons]], [[apps/agents_debate/docs/plans/20260901_plan_completion_and_docs|2026-09-01 completion-and-docs plan]]

# Close the 2026-10-04 review gaps: green perimeter, honest claims, v0.2 wired

Date: 2026-10-05
Status: complete for the dev-worker scope — M1-M6 landed 2026-10-05 (register: 65 rows fixed with commits, the rest deferred with written reasons in `docs/issues/`); the M0 release operations (visibility decision, rotations, push + `v0.1.0` tag + GitHub release) remain Frank-owned
Source: [2026-10-04 multi-role re-review](../../review/2026-10-04-multi-role-repo-review/README.md) ·
[findings register](../../review/2026-10-04-multi-role-repo-review/01-findings-register.md) ·
[remediation waves](../../review/2026-10-04-multi-role-repo-review/40-remediation-plan.md) ·
[issue board](../../issues/README.md)
Branch: `main` @ `b32b373` (work lands on `main`; no branch dance this time)
Owner: Frank (M0 decisions and release operations); dev worker for M1-M5; M6 closes records

## Goal statement (set 2026-10-05)

Close every gap the 2026-10-04 re-review confirmed: CI green on one decided
Python floor, a real `v0.1.0` release on a repo whose visibility matches its
README, trust claims the code can back (citation flags, @mention replies,
consensus labeling, memory enablement), a hardened runtime (timeouts, reaper,
circuit breaker), and the v0.2 differentiators actually wired (recall,
code-verified citations, a conclusion worth reading). Evidence of done: every
row of the review register (2 Critical, 16 High, 45 Medium, 19 Low) is fixed
with a closing commit, or deferred with a written reason in `docs/issues/`;
CI on `main` is green; the two-debate memory-recall test passes; no
register-sourced issue remains open without a deferral note.

Decisions pending (Frank, gate M0): (a) Python floor — recommendation **3.13**,
the direction of the 2026-09-26 wave (`environment.yml`, psycopg2 2.9.11,
install guide); the alternative is reverting `requires-python` to 3.11, which
the three deliberate floor-raise commits argue against; (b) repo visibility —
public (matching the README's stranger audience) or private (README rewritten
to internal). These gate M1 verification and the M0 tag respectively.

## Scope

All 82 register rows, grouped into milestones M0-M6. The review's "not in
scope yet" list stays out of scope here too (see below), each with its
existing issue.

## Milestones

Each milestone is one coherent outcome. Code milestones (M3-M5) are TDD:
write the failing test named in the step first. Commit at milestone
acceptance; a `docs/changelogs/` entry lands with each commit. The workspace
eng-review gate runs on this plan before M1 starts coding.

### M0 · Decisions and release operations (P0, Frank)

Issues: I-001, I-002. Register: C-01, C-02.

| Step | Change | Owner |
|---|---|---|
| 0.1 | Decide the Python floor (recommendation 3.13) and record it in the plan tracker | Frank |
| 0.2 | Decide public-vs-private; if private, commission the README audience rewrite (M2) | Frank |
| 0.3 | Confirm rotation of the Firecrawl key and both Feishu app secrets at their providers; record confirmation (I-001 is unverifiable from the repo) | Frank |
| 0.4 | After M1 is green: `git tag v0.1.0 <sha>`, push, create the GitHub release from the corrected `docs/release_notes_v0.1.0.md` (M2 fixes it first) | Frank |

Acceptance: both decisions recorded in the tracker; I-001 shows
"rotation confirmed <date>"; `git tag -l` lists `v0.1.0` and `gh release view`
succeeds.

### M1 · Perimeter: floor, CI, packaging (P0)

Issues: I-018, I-021. Register: H-01, H-02, H-03 (+ L-03, L-04, M-05 decision).

| Step | Change |
|---|---|
| 1.1 | Align the floor everywhere per 0.1: pyproject (`requires-python`, classifiers, mypy `python_version`, black targets), README badge + prereq, CONTRIBUTING, Dockerfile base, `docs/installation.md:81`; ci.yml matrix is 3.13-only (a 3.11 job is incoherent with a `requires-python >= 3.13` wheel) |
| 1.2 | Lint scope is config, not churn: add `[tool.ruff.lint] select = ["E4","E7","E9","F"]` (ruff 0.16 widened defaults to 418 findings, mostly pyupgrade — adopting the wider set is deliberate future work), pin `ruff`/`black` versions in CI and `ruff>=0.16` in dev extras so local and CI agree; `black --check` stays green |
| 1.3 | Complete dependency truth: `server`/`gui`/`memory` extras in pyproject (fastapi, uvicorn, requests / streamlit / psycopg2-binary; `cryptography` is imported nowhere — dropped), requirements.txt becomes `-e .[server,gui,memory,dev]` (verified in a fresh venv); the CI wheel job installs `dist/*.whl[server]` and asserts `webhook_server.FASTAPI_AVAILABLE` |
| 1.4 | Add the mypy job (or delete mypy from dev extras — decided in eng-review) |

Acceptance: `gh run list` shows green on `main` for a commit containing these
changes; `pip install .[server,gui,memory]` succeeds in a clean venv at the
decided floor and `python -c "from agents_debate.server import webhook_server"` imports
with FastAPI available; `agents-debate --help` runs.

### M2 · Records and doc truth (P1)

Issues: I-019, I-023. Register: H-13, H-16, M-16, M-36, M-37, M-20, M-29, L-05, L-17, L-18, L-19 (+ README audience pass if 0.2 says private).

| Step | Change |
|---|---|
| 2.1 | CHANGELOG.md: correct line 22 (Docker not shipped) and line 32 (recall not available via API/CLI); same for `docs/release_notes_v0.1.0.md` (recall claim at :13, "or Docker" at :15); add a `### Changed` note that v0.1.0 is tagged after the fact; make the root CHANGELOG and `docs/changelogs/` one story (pointer or merged, M-04) |
| 2.2 | Fold `agents_debate/examples/` into root `examples/` first, so the path fixes below point at files that exist; rename the 15+ live-API `test_*.py` probes to `check_*`/`demo_*` (L-15) |
| 2.3 | LONGPOLL_STATUS.md:17,19,43 point at real files (post-2.2); delete or fix `docs/api.md:60` argv claim; README_zh.md adds the missing `## 🎁 What you get` header; ENVIRONMENT.md drops the personal version note; HOW_TO_DEBATE.md rewritten around provider agents |
| 2.4 | Replace the private gateway hostname with a placeholder in `.env.example:17` and `utils/llm.py:212`; add a hostname/URL allowlist rule to `scripts/scan_secrets.py` with a self-test fixture; add a `pip-audit` step to CI (L-09) |
| 2.5 | README.md:94,174: state the agents_memory prerequisite honestly ("requires the sibling agents_memory package and `AGENTS_MEMORY_DSN`"); warn visibly in `utils/memory.py` when the DSN is set but the package is missing; record the M-05 decision in the README Deployment section: the GUI runs from a source checkout (`gui/` is not in the wheel), the wheel ships engine + server |
| 2.6 | Update I-014 to name all five over-500-line files (records only) |

Acceptance: `python3 scripts/scan_secrets.py` green AND its new fixture
(a hostname-shaped value) is caught in the self-test; doc link check over
`docs/` returns no dead internal links; `git grep` for the old hostname
returns nothing tracked.

### M3 · Trust fixes (P1, TDD)

Issues: I-020, half of I-024. Register: H-04 (honesty half), H-05, M-38, H-06, H-07, H-08, H-09, H-10.

| Step | Failing test first, then the change |
|---|---|
| 3.1 | Test: `extract_resources_from_text` fixtures return `verified=False, format_valid=True` for bare regex matches. Then rename the semantics in `state.py` (:409, :423, :437), update `export.py:35` and the GUI Sources expander; align the prompt contract with the parser (M-07): drop the structured References block the parser ignores (or parse it — decided in review of the diff) and fix the `feishu_provider_agent.py:209` unclosed-bold typo; README:61,218 reworded to "format-checked" (the fetch check is M5) |
| 3.2 | Test: a fake agent in the @mention branch receives the mention text and its reply message carries `resources`. Then add `extra_context` to `generate_response` (provider_agent, feishu_provider_agent), pass `context_prompt` from `agent_node.py:92`, pass `resources=_resources` at `:109` |
| 3.3 | Test: a token-less bot's webhook returns 503 off-loopback; url_verification still passes; a realistic event fixture lands in the gateway (L-14). Then flip the guard at `webhook_server.py:135-137`, change `examples/feishu_debate.py:221` to `os.getenv("WEBHOOK_HOST", "127.0.0.1")`, update the pinned test's intent |
| 3.4 | Test: a fake transport with a hanging socket times out and the poll loop logs a consecutive-failure count — under a watchdog (thread-join timeout or pytest-timeout) so the pre-fix run fails fast instead of hanging, and with an injectable short timeout so the test is quick. Then `timeout=(5, 30)` on `feishu_provider.py:72`, `feishu_longpoll_client.py:72,118`; `timeout=30, max_retries=1` on the flow-LLM clients in `utils/llm.py` |
| 3.5 | Test: `examples/feishu_debate.py` constructs provider agents (no minimax default). Then migrate it to `create_feishu_provider_agent`; gate `FeishuDebateAgent` docstring as legacy |
| 3.6 | Test: a send failure after retries marks the message unsent (or raises). Then fix `feishu_agent.py:261` / `feishu_provider_agent.py:177` and extend `send_message`'s retry to non-RequestException error bodies |

Acceptance: `pytest tests/` green including the six new tests; the review's
reproduction script (fake DOI → `format_valid=True, verified=False`) passes;
`grep '\["context"\]' agents_debate/` now shows a reader.

### M4 · Hardening (P2)

Issues: I-022, rest of I-024. Register: H-14, H-15, M-30, M-32, M-11, M-06, M-08, M-14, M-13, M-E, M-27, M-33, M-34, M-35, M-09, L-02, L-06, L-07, L-08, L-11.

| Step | Change |
|---|---|
| 4.1 | Fake-claude provider test (script on PATH via monkeypatch): stop() killpg kills the tree, timeout fires, stream-json parses. Port the Popen pattern into `call_agent_streaming` (or delete it if eng-review agrees it is dead) |
| 4.2 | Circuit breaker: 3 consecutive failures → `is_active=False` + warning (`agent_node.py`, one state field); the moderator's all-inactive exit ends the debate |
| 4.3 | `DebateOrchestrator.stop_all_providers()` extracted from the GUI loop; SIGTERM/SIGINT + atexit reaper in `gui/app.py` and `cli.py`; best-effort scratch-dir cleanup in the same helper; note in `/api/control/stop` docs that control routes act on a co-hosted gateway (M-31) |
| 4.4 | Abort-path export: `run_debate`'s except branch best-effort `get_state` + export tagged `aborted` (`orchestrator.py:400-406`) |
| 4.5 | Ordered dedup (`feishu_longpoll_client.py:193-194`); sandbox egress deny (`Read`, `WebFetch`, `Skill` added to `DEFAULT_DISALLOWED_TOOLS`) + BEGIN/END EXTERNAL INPUT delimiters around gateway-injected text; `control_resume` body guard |
| 4.6 | GUI: stop-KILL synthesizes finished-on-stop (worker except checks `check_stop()`); owner-session guard on the cache_resource store so a second browser does not silently drive another user's debate (M-15); anchor `outputs/` at a package-rooted or `AGENTS_DEBATE_OUTPUTS_DIR` path in `export.py:109` + `gui/app.py:1206` |
| 4.7 | Mechanical commits: print→logging in `feishu_longpoll_client.py`, `commands.py`, `cli.py` + basicConfig; PII debug prints behind `DEBATE_DEBUG=1`; pydantic `model_config = ConfigDict(...)` in `core/persona.py:51`, `core/config.py:193`; FeishuProviderAgent ghost-mode raise + shared `precheck_speech(agent, roster)` helper replacing both copies; ruff/black extended to `tests/` |
| 4.8 | State and dead-code hygiene (M-01, M-02, M-03, L-01): delete TerminationNode and its export, fix the architecture.md topology section to the Command-routed graph; drop the legacy `ai_provider`/`model`/`api_key` fields from DebateConfig (grep first for readers); add a message reducer or shared append helper and drop the unread `human_interrupt_requested`/`_message` fields; fix `create_initial_state`'s `insert(0)` supporter-order reversal with a test |

Acceptance: `pytest tests/` green with the fake-claude file; a
`kill -TERM` during a fake debate leaves no `claude` process after 5s;
`ls /tmp/agents_debate_*` empty after a debate ends; `mypy` job (if kept)
passes.

### M5 · Key features, v0.2 proper (P1 after M3)

Register: M-C, M-24, H-04 (real fix), M-23, M-B, M-25, M-26, L-16, M-19, M-21, M-22.

| Step | Change | Acceptance test |
|---|---|---|
| 5.1 | Memory recall end-to-end: `memory_context` block in `ProviderAgent._build_instruction`; `get_debate_memory_summary` widened to cross-investigation search; `record_citation` per extracted resource and `close_investigation(conclusion)` after the judge; GUI expander listing recalled findings | Two-debate integration test: debate two's agents quote findings recorded by debate one |
| 5.2 | Code-verified citations: bounded async HEAD/GET over extracted resources after each speech; `verified` from HTTP status; small cache; green/red in the Sources expander and exports | A fixture URL that 404s shows `verified=False`; a 200 URL shows `verified=True`; offline runs fall back to `format_valid` with a marker |
| 5.3 | Conclusion worth reading: data-derived summary (top reasons per stance, speech counts, termination reason) when no flow LLM, labeled "heuristic summary"; consensus relabeled ("round vocabulary overlap") or made stance-aware in the judge | New archives end with a non-template conclusion; GUI shows the honest label |
| 5.4 | Contract validator + polish: round+evidence tag check per speech with non-compliance metadata for a GUI badge; codex fails fast in `setup()`; research-reports print gated to the legacy path; `quick_start` honors `MODERATOR_LLM_*`; UI language from browser locale; README adds a claude-login check and realistic timing text | Validator flags a fixture speech missing tags; `provider_type="codex"` raises in setup; quick_start runs without MINIMAX_API_KEY |

### M6 · Closure (dev worker + Frank)

Triage any register row still without a home into a deferral issue with a
written reason (eng-review flagged M-01..M-04, M-07, M-15, M-17, M-31, L-01,
L-09 as under-covered — all now folded into steps above; re-check the full
Medium/Low list against steps at closure). Update the register with per-row
closure status (fixed commit / deferred issue / refuted-n.a.); close
I-018..I-024 rows with commits; update I-014/I-015/I-016 deferral notes if
scope shifted; HANDOFF State block + slice; learning note for whatever cost
time; `docs/changelogs/` entry; verify both nearest indexes (`docs/README.md`,
`docs/review/README.md`) link the closure; Frank re-runs the release gate
sentence: stranger clones the tagged commit, installs on the documented
floor, CI is green on that exact path.

## Out of scope (unchanged from the review)

- Codex CLI provider — after M5 gives one-stack Feishu, not before (roadmap v0.2+).
- Plugin API (v1.0) — extension points still being corrected.
- Docker debates (I-015) — stays deferred; M1/M4 touch the files only for the healthcheck/base/floor consistency.
- Durable checkpoint store (I-016) — M4.4's abort-path export bounds the loss without the dependency.
- Process-global gateway scoping (M-A) — recorded, not refactored; nothing hosts two debates per process yet.
- Module splits (I-014) — records updated in M2.5; the splits themselves stay deferred until a GUI smoke test exists.

## Verification (every milestone)

- `pytest tests/ -q` green (baseline 62 passed, 1 skipped, growing with M3-M5 tests).
- CI green on `main` at the decided floor matrix.
- `pip install .[...]` + `agents-debate --help` in a clean venv at the documented floor.
- `python3 scripts/scan_secrets.py` green, including the hostname fixture.

Related: [[apps/agents_debate/docs/review/2026-10-04-multi-role-repo-review/01-findings-register|2026-10-04 findings register]], [[apps/agents_debate/docs/learning/2026-10-05-close-review-gaps-lessons|close-review-gaps lessons]], [[apps/agents_debate/docs/changelogs/2026-10-05-m6-closure|M6 closure changelog]], [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|September harden-and-fix plan]]

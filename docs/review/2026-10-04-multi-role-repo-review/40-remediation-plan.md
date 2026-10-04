# 40 · Remediation Plan

Waves ordered by impact over effort. Every row names the file to change, the change, and a diff size; register IDs ([01-findings-register.md](01-findings-register.md)) tie rows to evidence. A reader with no other context can start at row one of Wave 1.

## Wave 1 · Make the perimeter true (half a day + two decisions)

| # | Register | Change | Diff |
|---|---|---|---|
| 1.1 | C-02 | Decide public vs private. Public: `gh repo edit --visibility public` after a privacy re-scan. Private: rewrite README/README_zh audience from "stranger" to internal and drop the ⭐/issues-links framing | decision + docs pass |
| 1.2 | C-01 | After Wave 1 code rows land: `git tag v0.1.0 <sha> && git push origin v0.1.0`, create the GitHub release from docs/release_notes_v0.1.0.md (corrected per 1.6) | 2 commands |
| 1.3 | H-01 | Decide the floor. Either `requires-python = ">=3.11"` in pyproject.toml:10 (requirements.txt already resolves on 3.11) **or** keep 3.13 and fix README.md:8,105 + CONTRIBUTING.md:10 + Dockerfile base to say 3.13. One commit aligns classifiers (:21-22), mypy (:61-62), black (:58-59) to the same answer | ~6 files, ~10 lines |
| 1.4 | H-02 | Repair CI: `ruff check --fix agents_debate/` (301 of 418 auto-fixable) + black; set the matrix to the decided floor **and** add the other candidate (e.g. `['3.11','3.13']`); this alone turns main green once 1.3 lands | 1 workflow + lint fixes |
| 1.5 | H-11, H-12, M-18 | Records truth: move I-017/I-002 to Closed with the 2026-09-26 push evidence (shrink I-002 to "tag + release"); rewrite docs/HANDOFF.md State block as of the current date; collapse docs/plans/README.md next-action to "tag + rotate" | 3 docs files |
| 1.6 | M-16, H-16, M-36 | Correct CHANGELOG.md:22 (Docker not shipped), CHANGELOG.md:32 (recall not available via API/CLI), README.md:94,174 (memory needs the agents_memory package, not one env var) | ~8 lines |
| 1.7 | H-13, M-37, L-17, L-18, L-19 | Doc-path truth: LONGPOLL_STATUS.md:17,19,43 point at real files (or delete); docs/api.md:60 drop the nonexistent argv claim; README_zh.md add the missing section header; ENVIRONMENT.md drop the personal version note; HOW_TO_DEBATE.md rewrite around provider agents | 5 docs files |

## Wave 2 · Make the trust claims honest (1 day)

| # | Register | Change | Diff |
|---|---|---|---|
| 2.1 | H-04 | Citation honesty, immediately: in state.py rename semantics — `verified=False` + `format_valid=True` for regex matches (:409, :423, :437 keep validators where they exist); export.py:35 label accordingly; README.md:61,218 reword to "format-checked" until 4.2 lands | ~10 lines + README |
| 2.2 | H-05, M-38 | Wire the mention: add `extra_context` to `generate_response` (provider_agent.py, feishu_provider_agent.py), pass `context_prompt` from agent_node.py:92; pass `resources=_resources` at :109 | ~30 lines, 3 files |
| 2.3 | H-06, H-07 | Webhook fail-close: reject non-url_verification events with 503 for bots lacking a token when bound off-loopback (webhook_server.py:135-137); examples/feishu_debate.py:221 → `host=os.getenv("WEBHOOK_HOST", "127.0.0.1")`; update the pinned test's intent | ~20 lines |
| 2.4 | H-08 | Timeouts: `timeout=(5, 30)` on feishu_provider.py:72 and feishu_longpoll_client.py:72,118; log consecutive poll failures; `timeout=30, max_retries=1` on the flow-LLM clients in utils/llm.py | ~10 lines |
| 2.5 | H-09 | Migrate examples/feishu_debate.py to `create_feishu_provider_agent` so the documented Feishu path runs Claude Code sessions; gate FeishuDebateAgent as explicitly legacy (docstring + example note) | ~30-60 lines |
| 2.6 | H-10 | Send-failure handling: retry once then raise (or mark the message unsent in state) at feishu_agent.py:261 and feishu_provider_agent.py:177; extend send_message's retry to catch non-RequestException error bodies | ~20 lines |
| 2.7 | M-20, M-29 | Replace the private gateway hostname with a placeholder in .env.example:17 and utils/llm.py:212 (value never committed again); add a hostname/URL allowlist pattern to scripts/scan_secrets.py:35 | ~15 lines |

## Wave 3 · Harden the runtime (1 day)

| # | Register | Change | Diff |
|---|---|---|---|
| 3.1 | H-15, H-14, TST-04 | Fake-claude provider test (script on PATH via monkeypatch: stop() kills the group, timeout fires, stream-json parses); extract_resources tests asserting verified/format_valid fixtures; mention-branch test with an asserting fake agent | 3 test files |
| 3.2 | M-30 | Failure circuit-breaker: track consecutive failures per agent; after 3, emit `is_active=False` + warning — the moderator's existing all-inactive exit ends the debate cleanly (agent_node.py:422-433, state field) | ~20 lines |
| 3.3 | M-G, L-10 | `DebateOrchestrator.stop_all_providers()` extracted from the GUI loop; SIGTERM/SIGINT + atexit reaper in gui/app.py and cli.py; best-effort rmtree of scratch dirs on stop | ~30 lines |
| 3.4 | M-32 | Export in the abort path: in orchestrator.py's run_debate except branch, best-effort `get_state(thread_config)` + export tagged "aborted" | ~10 lines |
| 3.5 | M-11 | Ordered dedup: replace the set-trim with a dict keyed by message id, pop oldest past 1000 (feishu_longpoll_client.py:193-194) | ~4 lines |
| 3.6 | M-06 | Sandbox egress: extend DEFAULT_DISALLOWED_TOOLS with `Read`, `WebFetch`, `Skill` (opt-in stays via parameter); wrap gateway-injected text in BEGIN/END EXTERNAL INPUT delimiters in _build_instruction | ~15 lines |
| 3.7 | M-08 | Port the Popen/start_new_session/killpg pattern into call_agent_streaming — or delete the method (zero callers) | ~15 lines or delete |
| 3.8 | M-14, M-13 | Worker except: synthesize finished-on-stop instead of the error banner (gui/app.py:946-957); anchor outputs/ at a package-rooted or `AGENTS_DEBATE_OUTPUTS_DIR` path in export.py:109 + gui/app.py:1206 | ~20 lines |
| 3.9 | M-E, M-27 | print→logging in feishu_longpoll_client.py, commands.py, cli.py (113 of 258 prints) + basicConfig in cli.py; pydantic `model_config = ConfigDict(...)` in core/persona.py:51 and core/config.py:193; PII debug prints behind a DEBUG gate | 2 mechanical commits |

## Wave 4 · Build the missing key features (v0.2 proper)

| # | Register | Change | Diff |
|---|---|---|---|
| 4.1 | M-C, M-24, M-36 | **Memory recall end to end**: append `memory_context` as a "Prior findings recalled from memory" block in `ProviderAgent._build_instruction`; widen `get_debate_memory_summary` to cross-investigation search (`get_relevant_claims` already wraps search_index, utils/memory.py:344); call `record_citation` per extracted resource and `close_investigation(conclusion)` after the judge; GUI expander on Configure listing what will be injected. Acceptance: a two-debate integration test where debate two's agents quote findings recorded by debate one | ~100-150 lines |
| 4.2 | H-04 (real fix) | **Code-verified citations**: bounded async HEAD/GET over extracted resource urls in agent_node after extraction; `verified` from HTTP status; small cache; green/red in the Sources expander and exports | ~80-150 lines |
| 4.3 | M-23, M-B | **A conclusion worth reading**: when no flow LLM is configured, synthesize a data-derived summary from state (top reasons per stance, speech counts, termination reason) labeled "heuristic summary"; relabel the overlap metric honestly in GUI/archive ("round vocabulary overlap") or implement a stance-aware score in the judge | ~60-120 lines |
| 4.4 | M-25, M-26, L-16 | Argumentation contract validator (regex round+evidence tag check per speech, non-compliance annotated in message metadata for a GUI badge); codex fails fast in setup(); gate the research-reports print on the legacy path | ~60 lines |
| 4.5 | M-19, M-21, M-22 | User path polish: quick_start honors MODERATOR_LLM_* (no silent minimax); UI language from browser locale; `claude` login check + realistic timing text in README | ~30 lines + docs |

## Not in scope yet (leave alone until Waves 1-2 land)

- **Codex CLI provider** (v0.2 roadmap item) — after Wave 2.5 gives one-stack Feishu, not before.
- **Plugin API** (v1.0) — the extension points are still being corrected (TerminationNode M-01, gateway scoping M-A).
- **Docker-based debates** — stays deferred under I-015 with the honest README note; only the healthcheck/name fixes in Wave 2-3 touch the files.
- **Durable checkpoint store** — stays deferred under I-016; Wave 3.4's abort-path export bounds the loss without the dependency.
- **Process-global gateway scoping (M-A)** — becomes real work the day a second concurrent debate per process ships; until then record it in the issue, don't refactor.

## Verification for every wave

- `pytest tests/ -q` stays green (baseline 62 passed, 1 skipped) — and grows by Wave 3.1's files.
- CI green on the decided floor matrix (currently red: run 36234252931 is the reference failure).
- `pip install .` succeeds in a clean venv at the documented interpreter; `python -c "import agents_debate"`; `agents-debate --help`.
- After Wave 2: the two-debate memory test (4.1), a fake-DOI debate showing `format_valid`/`verified=False`, and an @mention integration test where the reply quotes the mention.

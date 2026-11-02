# 40 · Remediation Plan

Ordered by user impact divided by effort. Each row names the file, the change,
and the size of the diff. IDs refer to [01-findings-register.md](01-findings-register.md).
Rows within a wave are independent and can go in parallel.

## Wave 0 · Today, before anything else (≈ 1 hour)

| Step | IDs | File | Change | Diff |
|---|---|---|---|---|
| 0.1 | C-02 | `.mcp.json` | Rotate the Firecrawl key at firecrawl.dev; replace the literal with `${FIRECRAWL_API_KEY}` | 1 line |
| 0.2 | C-03 | `docs/DEPLOYMENT.md:234-239, 297-302` | Rotate both Feishu apps' secrets in the Feishu console; replace with `<app-secret>` | 8 lines |
| 0.3 | C-01 | git | `git push origin final-version:main` (fast-forward), `git tag v0.1.0`, push the tag | 0 lines |
| 0.4 | C-04 | `LICENSE`, `README.md:7,244`, `README_zh.md:7,246`, `pyproject.toml:14,19`, `CONTRIBUTING.md`, `docs/DEPLOYMENT.md:376-378` | Pick one license. The sibling `agents_memory` is MPL-2.0; keeping MPL means changing five badge/metadata lines. Choosing MIT means replacing the LICENSE text | 6 lines or 1 file |
| 0.5 | H-17 | `pyproject.toml:11-12, 48-52` | `authors = [{name = "Yalotein"}]`, URLs to `github.com/yalotein/agents_debate` | 4 lines |

History rewrite for C-02 and C-03 is optional once the credentials are rotated;
the branch is private. If the repo will ever go public, run `git filter-repo`
on `.mcp.json` and `docs/DEPLOYMENT.md` first.

## Wave 1 · One-line correctness (≈ 1 hour, ship as one commit)

| Step | IDs | File | Change |
|---|---|---|---|
| 1.1 | H-01 | `agents_debate/core/message_gateway.py:151-160` | Add `self.pause_event.clear()` inside `request_pause`. Add `def resume(self): self.pause_event.set()`. Delete `pause_requested` and `check_pause`. Point `gui/app.py:930` at `resume()` |
| 1.2 | H-02 | `agents_debate/orchestrator.py:348`, `gui/app.py:504` | Pass `recursion_limit = 2 * len(agents) * max_rounds + 10` in the invoke config at both sites |
| 1.3 | C-08 | `pyproject.toml:54-55` | Replace `packages = ["agents_debate"]` with `[tool.setuptools.packages.find]` / `include = ["agents_debate*"]` |
| 1.4 | H-07 | `requirements.txt` | Add `streamlit>=1.40` (the `st.fragment` and `st.navigation` APIs need ≥ 1.36) |
| 1.5 | H-08 | `agents_debate/__init__.py` | Export `TerminationConfig`, `FlowControlConfig`, `MemoryConfig` |
| 1.6 | H-25 | `agents_debate/core/config.py`, `orchestrator.py:203, 244` | Add `enable_research: bool = True` to `DebateConfig`; read `config.enable_research` |
| 1.7 | L-01 | `agents_debate/orchestrator.py:355-370` | `export_path = None` before the `try`; drop the `locals()` guard |
| 1.8 | H-19 | `agents_debate/prompts/__init__.py:283-288` | Rename prompt keys to `consensus_level` / `convergence_score` to match the schema |
| 1.9 | H-09 | `tests/test_provider_agent.py:20` | Remove the nonexistent `AgentType` import, or move the file to `examples/` (see 4.1) |

Runnable check for 1.1: start a thread on `wait_if_paused()`, call
`request_pause()`, assert the thread is still alive after 0.3 s, call `resume()`,
assert it exits.

## Wave 2 · Round advance and stage ladder (≈ 2 hours)

| Step | IDs | File | Change |
|---|---|---|---|
| 2.1 | H-03, M-01 | `agents_debate/nodes/moderator_node.py:280-296` | Count speakers whose `round_number == current_round` and `agent_name in agent_order`, not "distinct AGENT senders in the last N messages". Human interrupts and system messages must not count |
| 2.2 | H-04 | `moderator_node.py:330-348` | Decouple round from stage. Rounds increment when every active agent has spoken in the current round. Stage is a function of round position: opening on round 1, closing on `max_rounds`, rebuttal/counter/additional cycling in between. Delete the `ADDITIONAL -> CLOSING -> CONCLUDED` ladder that ends a 20-round debate on round 5 |
| 2.3 | H-20 | `moderator_node.py:458-484` | Either read `consensus_threshold` / `idle_rounds` and compute something (e.g. Jaccard overlap of the last two rounds' n-grams), or delete the three unused fields from `TerminationConfig` and stop showing "Consensus 50%" |

Regression test: the fake-agent harness used in this review (three agents, five
rounds, early stop off) must yield 15 agent speeches, five per agent, three per
round. The harness needs no CLI and runs in 0.2 s.

## Wave 3 · Control plane and tool policy (≈ 4 hours)

| Step | IDs | File | Change |
|---|---|---|---|
| 3.1 | C-05, H-13 | `webhook_server.py:87-92`; `feishu_provider.py:334-341, 437-445` | If a verification token is configured for the bot, reject requests that omit or mismatch it. Load `FEISHU_VERIFICATION_TOKEN_{i}` in `from_env`. Implement Lark's AES event decryption with the pinned `cryptography` package or delete `encrypt_key` from `.env.example` |
| 3.2 | C-06 | `webhook_server.py:214-243` | Add a FastAPI dependency that checks `X-Debate-Token` against `DEBATE_CONTROL_TOKEN`; apply to every `/api/*` route |
| 3.3 | C-06 | `webhook_server.py:249, 286` | Historical suggestion from the 2026-09-04 review; superseded by current fail-closed bind/auth behavior. Do not use `0.0.0.0` without authenticated ingress and per-bot verification tokens. |
| 3.4 | H-21 | `feishu_longpoll_client.py:369-372` | Skip messages whose `sender.sender_type == "app"`; optionally allowlist `sender_id` |
| 3.5 | H-05 | `claude_code_provider.py:29`; `gui/app.py:837-841`; `orchestrator.py:226-233` | Default `disallowed_tools=["Bash", "Write", "Edit", "Task"]` unless `provider_config` overrides. Run each speech in `tempfile.mkdtemp()` as `work_dir`. Move this policy into `DebateOrchestrator.setup` so the GUI is not the security boundary |
| 3.6 | H-14 | `docker-compose.yml:9-10` | Publish as `127.0.0.1:8501:8501`; document a reverse proxy with auth for anything else |
| 3.7 | H-11 | `agent_node.py:268-270` | Catch `RuntimeError` whose message starts with `speech aborted by interrupt` and `goto="moderator"` silently, or make `ProviderAgent` raise `InterruptException` |

Tests: FastAPI `TestClient` cases for token-less webhook (401), wrong token (401),
control route without secret (401), with secret (200).

## Wave 4 · Tests and CI (≈ 4 hours)

| Step | IDs | File | Change |
|---|---|---|---|
| 4.1 | H-10, H-24 | `tests/test_orchestrator_provider.py`, `tests/test_provider_agent.py`, `tests/test_human.py` | Move the two live scripts to `examples/run_provider_debate.py` and `examples/run_provider_agents.py`. Rewrite `test_human.py` as two assert-based tests on `HumanAgent.to_dict()` and `create_initial_state` |
| 4.2 | M-19 | new `tests/test_message_gateway.py` | Pause blocks, resume releases, stop-while-paused returns True, interrupt round-trip |
| 4.3 | M-19 | new `tests/test_graph.py` | Build with `use_provider_agent=True` and `prebuilt_agents` fakes; assert node names; assert speech count for 3×5 and no `GraphRecursionError` for 6×20 |
| 4.4 | M-19 | new `tests/test_webhook_auth.py` | The four `TestClient` cases from Wave 3 |
| 4.5 | H-17, H-23 | new `.github/workflows/ci.yml` | `pip wheel . && pip install dist/*.whl` in a clean venv, `python -c "import agents_debate"`, `pytest tests/` with `claude` absent, `ruff check agents_debate/`, `black --check agents_debate/ gui/` |
| 4.6 | H-23 | `agents_debate/cli.py:11-20`, `orchestrator.py:303`, `debate_agent.py:282` | Fix the 8 ruff findings (move `load_dotenv()` into `main()`, replace bare excepts) and run black |

## Wave 5 · Docker (≈ 2 hours, or 10 minutes to remove)

| Step | IDs | File | Change |
|---|---|---|---|
| 5.1 | C-07 | `.dockerignore:44` | Stop ignoring `README.md` (or drop the `COPY README.md` line) |
| 5.2 | C-07 | `Dockerfile` | `apt-get install nodejs npm curl`, `npm install -g @anthropic-ai/claude-code`; document mounting `~/.claude` for auth |
| 5.3 | C-07 | `Dockerfile:48` | Healthcheck via `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"` |
| 5.4 | C-07 | `docker-compose.yml:15, 31-32` | Delete the `./config` mount; export `FEISHU_APP_ID_1..4` / `FEISHU_APP_SECRET_1..4` |
| 5.5 | H-22 | `orchestrator.py:73` | `SqliteSaver` under `outputs/checkpoints.sqlite`; per-debate `thread_id = uuid4()`; expose a `resume(thread_id)` |

Alternative: delete the Docker section from README.md:98, 179-185 and
README_zh.md, keep the Dockerfile with a "GUI only, bring your own CLI" note.

## Wave 6 · Docs truth (≈ 2 hours)

| Step | IDs | File | Change |
|---|---|---|---|
| 6.1 | H-06, H-26 | `orchestrator.py:49`, `cli.py:45-70, 153`, `CLAUDE.md:58-66`, `docs/architecture/overview.md` | Default `use_provider_agent=True`; `check_environment` probes `shutil.which("claude")`; delete `overview.md` and the OpenRouter recommendation from CLAUDE.md |
| 6.2 | H-16 | `orchestrator.py:226-233`, `provider_agent.py:26-63` | Pass `stance` through `create_provider_agent` into the system prompt, or remove the stance selector from the GUI and the README example |
| 6.3 | H-15 | `examples/feishu_debate.py` | Rebuild on `FeishuProviderAgent` (the class already exists); abort when fewer than two bots; read bot display names from env instead of the hardcoded Chinese trio |
| 6.4 | H-12, M-14, M-15, L-05 | `README.md:61-64, 99, 217` | Say "citations are format-checked and the agent is instructed to verify"; drop "enforced"; say where data goes |
| 6.5 | M-20, M-21, M-22, L-07, L-08 | `CLAUDE.md`, `AGENTS.md`, `docs/installation.md`, `docs/DEPLOYMENT.md`, `docs/api.md`, `examples/HOW_TO_DEBATE.md`, `gui/app.py:128, 246`, `ENVIRONMENT.md` | One Python floor (3.11), real paths, no `config/`, no conda env, links that resolve, roadmap without the Docker double entry, drop the stale LangGraph 0.3 pin note |
| 6.6 | H-18, M-02, M-03, M-04 | `nodes/`, `agents/`, `providers/__init__.py`, `state.py` | Wire `TerminationNode` with typed edges or delete it and the diagram; delete `PersonaAgentV2`, `AgentStateV2`, `create_initial_state_v2`; unregister `codex` until implemented |
| 6.7 | M-05 | `gui/app.py` | Split into `gui/i18n.py`, `gui/runtime.py`, `gui/pages/*.py`; move citation helpers from `state.py:349-580` to `utils/resources.py` |

## Not in scope for v0.1

Codex provider, GUI memory recall, plugin API, structured-output agent on the
product path. Each is listed in the README roadmap already; leave them there.

# 01 · Finding Register

Every finding from the ten reviewers and the completeness critic, deduplicated by
root cause and ranked by adjusted severity. "Verified" means an independent
skeptic re-read the cited lines and confirmed; "Reproduced" means the reviewer of
record ran the code. Raw per-reviewer findings are in the role files.

**Totals after dedup: 8 Critical · 26 High · 24 Medium · 8 Low = 66.**

## Critical

| ID | Finding | Evidence | Status |
|---|---|---|---|
| C-01 | GitHub default branch `main` contains only `.gitignore` and `LICENSE`; the README clone URL yields no product | `git ls-tree -r origin/main`; `README.md:112`; `origin/HEAD -> origin/main` | Reproduced |
| C-02 | Firecrawl API key committed and pushed | `.mcp.json:7` `"FIRECRAWL_API_KEY": "fc-…"` (added in `ebc893e`) | Reproduced |
| C-03 | Two live Feishu App Secrets pasted into a deployment guide, twice | `docs/DEPLOYMENT.md:234-239`, `:297-302` | Reproduced |
| C-04 | License is MPL-2.0 in `LICENSE`, MIT in README/README_zh/pyproject/CONTRIBUTING, Apache 2.0 in DEPLOYMENT | `LICENSE:1`; `README.md:7,244`; `pyproject.toml:14,19`; `docs/DEPLOYMENT.md:376-378` | Reproduced |
| C-05 | Feishu webhook token verified only `if event.token:`; omitting the field bypasses auth and reaches `handle_command` / `request_interrupt` | `webhook_server.py:26, 53, 87-92, 121, 202` | Verified |
| C-06 | `/api/control/pause`, `/resume`, `/stop`, `/api/status` have no auth; `/resume` injects text into debate state; server binds `0.0.0.0` | `webhook_server.py:214-243, 249, 286` | Verified (downgraded to High by one skeptic as "optional component"; kept Critical because README documents it and it chains into H-05) |
| C-07 | Docker path cannot build (`README.md` in `.dockerignore` yet `COPY`'d), cannot become healthy (`curl` absent), cannot run debates (no Claude CLI), mounts a missing `config/`, exports wrong Feishu env names | `Dockerfile:1, 11-15, 30, 48`; `.dockerignore:44`; `docker-compose.yml:15, 31`; `feishu_provider.py:438` | Verified |
| C-08 | Non-editable install is unimportable: `packages = ["agents_debate"]` ships five files, no `core/`, `nodes/`, `agents/`, `providers/` | `pyproject.toml:55`; `pip wheel . --no-deps` → 5 files; `agents_debate/__init__.py:9` | Reproduced |

## High

| ID | Finding | Evidence | Status |
|---|---|---|---|
| H-01 | Pause is a no-op: `request_pause` never calls `pause_event.clear()`; no file does; `wait_if_paused` returns immediately; `check_pause` has no callers | `message_gateway.py:32-33, 151-160, 222, 247`; `gui/app.py:923-930` | Reproduced (grep) |
| H-02 | `GraphRecursionError` for 3 agents × ≥ 9 rounds, 2 × 12, 6 × 20: no `recursion_limit` passed; LangGraph default 25; GUI slider allows 20 | `orchestrator.py:348`; `gui/app.py:504, 757-761` | Reproduced (fake agents) |
| H-03 | Round advance fires on every speech after opening: `_select_next_speaker` counts distinct speakers in the last `len(agent_order)` messages, which includes the previous round's tail; 3 agents × 5 rounds produces 8 speeches, rounds 2, 3, 5 have one speaker each | `moderator_node.py:281-296, 330-348` | Reproduced (fake agents, early stop off) |
| H-04 | Stage ladder has five stages but `max_rounds` is user-set 1–20; after CLOSING the ladder returns CONCLUDED regardless of rounds left, and `_advance_stage` increments the round on stage change rather than on full rotation | `moderator_node.py:334-343` | Reproduced |
| H-05 | Untrusted text (Feishu members, GUI interrupt, `/api/control/resume`) enters `claude -p --permission-mode auto` with Bash/Write/Edit available and `cwd` = server checkout; GUI only strips WebSearch/WebFetch | `claude_code_provider.py:29, 103, 138, 232-241`; `gui/app.py:840`; `agent_node.py:210-214`; `provider_agent.py:88` | Verified |
| H-06 | Library default, `quick_debate()`, and the console script take the DebateAgent + API-key path that CLAUDE.md forbids; CLI exits without `OPENROUTER_API_KEY` | `orchestrator.py:49, 234-245, 446`; `cli.py:50-53, 153, 191-193`; `pyproject.toml:47`; `CLAUDE.md:30-33` | Verified |
| H-07 | README Quick Start: `streamlit` not in `requirements.txt`; `examples/quick_start.py` imports the package with no `pip install -e .` step and no sys.path shim | `requirements.txt`; `Dockerfile:23-24`; `README.md:114, 120, 129`; `quick_start.py:19` | Verified |
| H-08 | README and `docs/api.md` import `TerminationConfig` from `agents_debate`; it is not exported | `README.md:133`; `README_zh.md:130`; `docs/api.md:10`; `agents_debate/__init__.py:13-20` | Reproduced |
| H-09 | `pytest tests/` is red on a clean checkout: `test_provider_agent.py` imports `AgentType`, which does not exist | `tests/test_provider_agent.py:20`; `core/persona.py` (no `AgentType`); run: `1 failed, 21 passed, 1 skipped` | Reproduced |
| H-10 | `test_orchestrator_provider.py` returns silently without the CLI (green, zero asserts) and runs a real two-round Claude debate with it | `tests/test_orchestrator_provider.py:33-36, 95-96` | Verified |
| H-11 | Interrupted speech is not ghost-discarded: `ProviderAgent` raises `RuntimeError`, `agent_node` catches only `InterruptException`, catch-all appends `(Speech failed: …)` to the transcript | `provider_agent.py:104-113`; `agent_node.py:268-270, 400-411` | Verified |
| H-12 | Citation "verification" is regex format checks; arXiv/PMID/NCT hardcode `verified=True`; no DOI/URL resolution exists; README claims verification | `state.py:349-363, 407, 421, 435`; `README.md:61, 217` | Verified |
| H-13 | `verify_event` returns `True` in both branches and is never called; `.env.example` still advertises `FEISHU_ENCRYPT_KEY_1` | `feishu_provider.py:334-341`; `.env.example:50` | Verified |
| H-14 | Streamlit GUI is unauthenticated and published on all interfaces by compose; anyone on the network can start debates that run host tools | `docker-compose.yml:9-10`; `gui/app.py:470-476` | Verified |
| H-15 | Documented Feishu entry point needs a MiniMax key and builds LLM-API agents, contradicting the no-key promise; bot names hardcoded to 支持者/反对者/中立者; fewer than two bots only warns | `examples/feishu_debate.py:42-43, 49-63, 88-96`; `README.md:106, 159` | Verified |
| H-16 | GUI collects a stance per agent; `create_provider_agent` never receives it; `ProviderAgent` hardcodes `"neutral"`, which leaks into @mention prompts and memory writes | `gui/app.py:713-735`; `orchestrator.py:226-232`; `provider_agent.py:59`; `agent_node.py:85, 381` | Verified |
| H-17 | Package metadata names `xiaozhou` and `github.com/xiaozhou`; origin is `yalotein`; no `.github/`, no tags, no CI | `pyproject.toml:12, 48-52`; `git tag`; `ls .github` | Reproduced |
| H-18 | `TerminationNode` is exported and drawn in both architecture docs but never `add_node`'d; termination lives inside the moderator | `nodes/__init__.py:6, 11`; `orchestrator.py:270-284`; `docs/architecture.md:51, 71` | Verified |
| H-19 | `TERMINATION_CHECK_PROMPT` asks for `agreement_level` / `exploration_score`; moderator schema and regex fallback require `consensus_level` / `convergence_score`; LLM path yields 0.0 | `prompts/__init__.py:283-288`; `moderator_node.py:409-422, 445-451` | Verified |
| H-20 | `consensus_threshold`, `convergence_threshold`, `idle_rounds` are never read; heuristic returns constant 0.3 / 0.5; GUI shows "Consensus 50%" as a metric | `config.py:38-55`; `moderator_node.py:458-484`; `gui/app.py:1298` | Verified |
| H-21 | Long-poll path treats every non-mention group message as an interrupt with no `sender_type` filter (webhook path has one) | `feishu_longpoll_client.py:369-372`; contrast `webhook_server.py:113-115` | Verified |
| H-22 | No durable checkpoint: in-process `MemorySaver`, constant `thread_id`, export only after invoke returns; compose `restart: unless-stopped` restarts into nothing | `orchestrator.py:73, 349, 357-360`; `gui/app.py:504`; `docker-compose.yml:33` | Verified |
| H-23 | Advertised lint gate fails: `ruff check agents_debate/` → 8 errors; `black --check` → 2 files would reformat | `README.md:222-224`; run output | Reproduced |
| H-24 | `test_human.py` is a print-only script with no `def test_`, executed at collection | `tests/test_human.py:1-48` | Reproduced |
| H-25 | `enable_research` is read via `model_dump().get(…, True)` but is not a `DebateConfig` field; Pydantic drops it; always True | `orchestrator.py:203, 244`; `config.py:130-189` | Verified |
| H-26 | Two architecture docs disagree: `architecture.md` says ProviderAgent is default; `architecture/overview.md` recommends PersonaAgent; CLAUDE.md recommends OpenRouter under its own no-key rule | `docs/architecture.md:50, 59`; `docs/architecture/overview.md:15`; `CLAUDE.md:30-33, 58-63` | Verified |

## Medium

| ID | Finding | Evidence |
|---|---|---|
| M-01 | Round advance also counts Human interrupt messages (default role AGENT) toward "everyone has spoken" | `moderator_node.py:281-286`; `state.py:284`; `agent_node.py:210-214` |
| M-02 | LangGraph used as a `Command(goto=)` router with zero declared edges; `__call__` typed `-> Command` without `Literal` destinations | `orchestrator.py:260-292`; `moderator_node.py:131` |
| M-03 | Two state systems and three agent stacks are all exported: `AgentStateV2`, `create_initial_state_v2`, `PersonaAgentV2` have no importer; `PersonaAgent`, `StructuredDebateAgent` used only from `examples/` | `state.py:5-8, 108-116`; `agents/__init__.py:9-13` |
| M-04 | `CodexProvider` stub is registered and reachable via `provider_type="codex"`; always returns `success=False` | `providers/__init__.py:31-34`; `codex_provider.py:33-39` |
| M-05 | Four files over the 500-line rule: `gui/app.py` 1524, `core/state.py` 580, `feishu_longpoll_client.py` 572, `utils/memory.py` 510 | `wc -l` |
| M-06 | `_send_to_feishu` copy-pasted verbatim between ModeratorNode and JudgeNode; Feishu env loader duplicated between provider and long-poll client | `moderator_node.py:43-68`; `judge_node.py:27-52`; `feishu_provider.py:438-448`; `feishu_longpoll_client.py:523-535` |
| M-07 | Feishu HTTP calls have no `timeout=`; a stalled connection hangs the long-poll thread; `stop_all` gives up after 2 s | `feishu_longpoll_client.py:72, 118, 496-502`; `feishu_provider.py:72` |
| M-08 | Starting a debate swaps the global gateway singleton while a running orchestrator keeps the old one; reattach guard races on `runner is None` | `gui/app.py:459-461, 481-483, 506-508`; `message_gateway.py:326-331` |
| M-09 | Orphaned `claude -p` processes on Streamlit shutdown: daemon thread, new session group, no atexit/SIGTERM handler; timeout path calls `stop()` without `wait()` | `gui/app.py:537`; `claude_code_provider.py:139, 144-146` |
| M-10 | CLI exit code, stderr, and `is_error` are ignored; failures surface as `failed to speak: None` posted as an argument | `claude_code_provider.py:143, 159, 200-216` |
| M-11 | MiniMax key and traffic default to an undocumented third-party proxy domain | `utils/llm.py:212, 362`; `.env.example:17` |
| M-12 | `MemoryClient` `Scope` import tries only the first of two supported paths; failure is swallowed into `enabled=False`; stance passed as constant `neutral` | `utils/memory.py:114-118, 153-156, 231, 336, 450, 461` |
| M-13 | Headless `quick_start.py` never checks `is_available()`; a missing `claude` binary yields a full debate of failure strings and "Debate completed!" | `examples/quick_start.py:71-74, 92`; `claude_code_provider.py:172-175`; `provider_agent.py:113` |
| M-14 | README feature matrix marks the structured argumentation contract "enforced"; it is prompt text with no parser or validator | `README.md:62`; `provider_agent.py:146-154` |
| M-15 | On the advertised no-key path, the "judged conclusion" is a fixed template and consensus is hardcoded 0.5 | `judge_node.py:75-76, 104-113`; `moderator_node.py:470` |
| M-16 | Feishu setup requires 2–4 apps, four scopes, a released version, and admin approval; README says "grant the im:message scopes" | `docs/feishu_setup_guide.md:7, 42, 60-65, 97-105`; `README.md:156` |
| M-17 | HITL, ghost mode, mention parsing, and long-poll are "tested" only by `examples/test_*.py` scripts that print and `return False` | `examples/test_hitl_integration.py:19`; eight `examples/test_*.py` |
| M-18 | Memory factory tests patch `MemoryClient.__init__` away; conflicts with the operator's no-mock rule | `tests/test_memory_integration.py:43, 50, 63` |
| M-19 | Zero pytest coverage of graph shape, pause, interrupt, webhook auth, GUI, or Feishu | `tests/` |
| M-20 | Install docs disagree: Python 3.9 / 3.10 / 3.11; `langgraph==0.3.21` pinned while ENVIRONMENT.md says the code runs on 1.2.9 and "needs adapting" | `docs/DEPLOYMENT.md:13`; `pyproject.toml:10`; `README.md:8`; `requirements.txt:5`; `ENVIRONMENT.md:14, 28-30` |
| M-21 | CLAUDE.md links a root `HOW_TO_DEBATE.md` (real path `examples/`); CLAUDE.md, AGENTS.md, installation.md describe a `config/` dir that does not exist; HOW_TO_DEBATE says `conda activate agents_debate`, an env the plan says no longer exists | `CLAUDE.md:12, 26`; `AGENTS.md:27`; `docs/installation.md:56`; `examples/HOW_TO_DEBATE.md:29` |
| M-22 | GUI links into `blob/main/docs/...`, which 404s while `main` is empty | `gui/app.py:128, 246` |
| M-23 | `DebateConfig.timeout` has no reader outside providers; no wall-clock deadline on a debate | `config.py:185` |
| M-24 | Archive re-export on the Results page calls `export_to_json(result.get("state", {}))` on archived JSON that has no `state` key | `gui/app.py:1317` |

## Low

| ID | Finding | Evidence |
|---|---|---|
| L-01 | 256 `print(` calls, zero `logging.getLogger`; bare `except:` at two sites; `export_path if "export_path" in locals() else None` | `orchestrator.py:303, 369`; `debate_agent.py:282` |
| L-02 | Deprecated Pydantic `class Config` emits warnings on every import | `config.py:188`; `persona.py:42` |
| L-03 | Persona system prompt on argv is visible to every local user via `ps` | `claude_code_provider.py:119-120` |
| L-04 | Raw Feishu message content and interrupt text printed to stdout | `feishu_longpoll_client.py:214, 224, 299-300`; `webhook_server.py:109-112`; `message_gateway.py:55-57` |
| L-05 | README "data never leaves your server" is false: debaters are Anthropic cloud sessions and the flow-control default is a third-party proxy | `README.md:99`; `utils/llm.py:212` |
| L-06 | A few GUI strings bypass the language table; README tells English readers to click a Chinese button label | `gui/app.py:632, 1298-1300`; `README.md:123` vs `gui/app.py:260` |
| L-07 | `docs/api.md` repeats the broken root import and advertises consensus thresholds that are never read | `docs/api.md:10, 27, 39` |
| L-08 | Roadmap checks Docker as done under v0.1 and lists "one-command Docker deploy" again under v1.0 | `README.md:229-231` |

## Rejected during verification

| Claim | Why rejected |
|---|---|
| `@pytest.mark.skipif("not os.getenv('OPENROUTER_API_KEY')")` is a truthy string, so the test never runs | pytest evaluates string conditions as Python with `os` in scope; the skip reason in the run output shows the expression was evaluated. Filed by three reviewers, downgraded by the skeptic, dropped here. |
| Feishu App ID visible in a documentation screenshot is a leaked secret | App IDs are public identifiers; the secret in that screenshot is masked. The App Secrets in `DEPLOYMENT.md` (C-03) are the real leak. |

# 12 · Full-Stack Developer

**Lens:** GUI, CLI, Feishu, Docker, APIs, UI-thread vs worker concurrency
**Score:** **4.5 / 10**
**Bottom line:** The Streamlit GUI on the local Claude CLI path is genuinely usable and the threading design is sound, but the product surface around it is broken in several documented paths: Pause is a UI-only no-op, the Feishu webhook and control API accept unauthenticated commands on 0.0.0.0 while debater agents run with Bash/Write/Edit in the repo directory, the Docker image can never start a debate, the packaged CLI entrypoint uses the legacy API-key path the project forbids, and a non-editable install ships a wheel with no subpackages.

Findings below were written by the full-stack developer reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

Scope: GUI (`gui/app.py`), CLI, Feishu webhook and long-poll, Docker, control API, and the concurrency contract between the Streamlit UI thread and the debate worker. Every finding below was verified by reading the file or running a command; one supplied lead (the `skipif` string) was tested at runtime and refuted, so it is not filed.

### Score table

| Dimension | Score /10 | Notes |
|---|---|---|
| GUI (Streamlit) | 6 | Store/fragment design is right; Pause is a no-op; 1524-line file |
| Concurrency (UI vs worker) | 7 | Worker never touches session_state; interrupt kills subprocess group |
| CLI | 3 | Entrypoint is on the forbidden API-key path |
| Feishu / control API | 2 | No effective auth, signature check is a stub, binds 0.0.0.0 |
| Docker | 2 | Cannot start a debate; healthcheck cannot pass |
| Packaging | 3 | Wheel omits every subpackage |
| Tests / CI | 4 | Green on vacuous returns; no CI |
| Docs / licensing | 4 | MPL vs MIT; default branch empty; two docs disagree on the recommended agent |
| **Overall** | **4.5** | |

### What works

The core loop on a developer laptop with the `claude` CLI logged in is real. `gui/app.py:389-422` keeps the orchestrator, runner and thread config in a `@st.cache_resource` dict so a browser refresh reattaches instead of orphaning a running debate. The worker in `run_debate_thread` (`gui/app.py:492-539`) never writes `st.session_state`; it reports through `DebateRunner`, and the UI polls the LangGraph checkpoint from `sync_debate_messages`. Live updates use `st.fragment(run_every=2.0)` (`gui/app.py:968`, `:1002`), which is the correct primitive. `ClaudeCodeProvider` launches the CLI with `start_new_session=True` and kills the process group on stop (`claude_code_provider.py:126-156`, `:51-67`), so Stop and @interrupt take effect immediately. `MessageGateway` is lock-protected and `request_stop()` releases a paused debate (`message_gateway.py:162-173`). The flow-control LLM degrades to heuristics instead of failing (`orchestrator.py:179-188`). Feishu sends retry with backoff (`feishu_provider.py:100-136`). The Dockerfile runs as a non-root user (`Dockerfile:35-41`).

### Findings, worst first

**FS-01 High. Pause is a UI label, not a pause.** `gui/app.py:923` calls `request_pause()`, which only sets `pause_requested = True` (`message_gateway.py:157-160`). The worker blocks on `pause_event.wait()` (`message_gateway.py:247`), but that Event is set at construction (`:33`) and `pause_event.clear()` appears nowhere in the codebase. `check_pause()` (`:222`) has zero callers. So `wait_if_paused()` at `agent_node.py:146` returns immediately, and the next `claude -p` speech starts while the screen shows "Paused" and the hint at `gui/app.py:152/270` promises otherwise. Two-line fix: clear the event in `request_pause()`, add a `resume()`.

**FS-02 High. Feishu webhook and control API have no effective authentication.** `webhook_server.py:87` gates the token check on `if event.token:`, so omitting the field skips auth; `:89` looks up `FEISHU_VERIFICATION_TOKEN_{bot_id}` with `bot_id` like `bot_0`, a variable `.env.example` never defines. `/api/control/pause|resume|stop` (`:214-237`) and `/api/status` have no auth. `run_server` defaults to `host="0.0.0.0"` (`:249`). `FeishuBotProvider.verify_event` ends with `# For now, return True (trust all events)` (`feishu_provider.py:339-341`). Any host that can reach port 8080 can inject an interrupt (`:202 gateway.request_interrupt(content)`) or stop the debate.

**FS-03 High. Debater agents run with Bash/Write/Edit in the repo directory.** `permission_mode` defaults to `"auto"` (`claude_code_provider.py:29`, passed at `:102-103`; `claude --help` confirms it is a real mode), `cwd=work_dir or os.getcwd()` (`:138`), and `get_available_tools()` advertises Bash, Write, Edit (`:234-237`). The GUI only ever sets `disallowed_tools` to WebSearch/WebFetch when research is off (`gui/app.py:840`) and never sets `allowed_tools`. Combined with FS-02, a Feishu group member's text becomes part of a `claude -p` session with shell and file-write access in the server checkout.

**FS-04 High. The Docker image cannot run a debate.** `Dockerfile:11-15` installs only gcc and g++; no Node or Claude CLI. The GUI disables Start when the CLI is missing (`gui/app.py:749-752`, `:852`). `HEALTHCHECK` uses `curl` (`Dockerfile:47-48`), which `python:3.11-slim` does not ship. `docker-compose.yml:15` mounts `./config`, which does not exist. Compose exports `FEISHU_APP_ID` (`:31-32`) while `MultiFeishuBotManager.from_env` reads `FEISHU_APP_ID_{i}` (`feishu_provider.py:438`). `docs/installation.md:49-56` documents `docker compose up -d` as a working path.

**FS-05 High. The CLI entrypoint is on the path CLAUDE.md forbids.** `pyproject.toml:47` and `run.sh:21` route to `agents_debate.cli:main`. `check_environment` requires `OPENROUTER_API_KEY` by default (`cli.py:50-53`) and `quick_mode` exits 1 without it (`:191-193`). Both modes build `DebateOrchestrator()` with the default `use_provider_agent=False` (`orchestrator.py:49`), which creates `DebateAgent` (`:236`). CLAUDE.md:30-31 says no such keys exist on this deployment and that this is intentional.

**FS-06 High. A built wheel has no subpackages.** `pyproject.toml:55` is `packages = ["agents_debate"]`. `pip wheel . --no-deps` produced a wheel with 11 files: `__init__`, `__main__`, `cli`, `commands`, `orchestrator` only, no `core/`, `agents/`, `nodes/`, `providers/`. `agents_debate/__init__.py:9` imports `agents_debate.core.config`, so `pip install .` yields a package that cannot be imported. The documented `pip install -e .` (`docs/DEPLOYMENT.md:26`) masks this.

**FS-07 Medium. Default branch is empty and the app links into it.** `git show origin/main --stat` lists only `.gitignore` and `LICENSE`; `origin/HEAD -> origin/main`. The GUI links to `github.com/yalotein/agents_debate/blob/main/docs/feishu_setup_guide.md` (`gui/app.py:128`, `:246`), which 404s.

**FS-08 Medium. License mismatch.** `LICENSE:1` is "Mozilla Public License Version 2.0"; `README.md:7,244` and `pyproject.toml:14,19` say MIT.

**FS-09 Medium. TerminationNode is documented but never wired.** `_build_workflow` adds `moderator`, `judge_node`, and `agent_*` only (`orchestrator.py:270-284`). `nodes/__init__.py:6,11` exports `TerminationNode`; `docs/architecture.md:51,71` and `docs/architecture/overview.md:22,41` describe it as part of the graph.

**FS-10 Medium. Tests that pass by returning early.** `tests/test_orchestrator_provider.py:33-35` and `tests/test_provider_agent.py:33-35` `return` when the CLI is absent, which pytest counts as a pass. `tests/test_human.py` contains only module-level prints and no `test_` function. There is no `.github/` directory. The `@pytest.mark.skipif("not os.getenv('OPENROUTER_API_KEY')")` at `tests/test_basic.py:104` was run both ways: it skips without the key and passes with it, so that lead is dropped.

**FS-11 Medium. File size and parallel stacks.** `gui/app.py` is 1524 lines against the 500-line rule. `agents/` carries `debate_agent`, `persona_agent`, `persona_agent_v2`, `provider_agent`, `structured_agent`, `feishu_agent`, `feishu_provider_agent`; `docs/architecture/overview.md:15` recommends PersonaAgent while `docs/architecture.md:59` names ProviderAgent as default.

**FS-12 Low. Dependency and metadata drift.** `requirements.txt:5` pins `langgraph==0.3.21`; `ENVIRONMENT.md:28-30` states the code was run on 1.2.9 and needs the 1.x API. `streamlit` is not in `requirements.txt` (`Dockerfile:23-24` acknowledges this). Python floor is 3.9 (`docs/DEPLOYMENT.md:13,41`), 3.10 (`pyproject.toml:10`) and 3.11 (`README.md:8,105`). `pyproject.toml:11-12,50-52` still name `xiaozhou` and `github.com/xiaozhou`.

Also noted but not filed separately: `enable_research` is read through `model_dump().get(...)` at `orchestrator.py:203/244` but is not a `DebateConfig` field (always True); `thread_id` is the literal `"debate_session_1"` at `orchestrator.py:349` and `gui/app.py:504` on an in-process `MemorySaver` (`:73`); `CLAUDE.md:12` links `HOW_TO_DEBATE.md` at root but the file is `examples/HOW_TO_DEBATE.md`; `CLAUDE.md:26` and `docs/installation.md:56` reference a `config/` directory that does not exist; a few GUI strings bypass the language table (`gui/app.py:632` "你", `:1298-1300` "Consensus"/"Stage").

### Recommendations

1. Clear `pause_event` in `request_pause()` and add `resume()`; this is the cheapest high-value fix in the repo.
2. Require the verification token when one is configured, implement Lark signature verification, add a shared secret to `/api/control/*`, and default the bind address to 127.0.0.1.
3. Default `allowed_tools` to a read-only set, run each debate in a scratch `work_dir`, and make permission mode an explicit config value.
4. Either ship the Claude CLI in the image or remove Docker from the docs; replace the curl healthcheck with a Python urllib probe; drop the `config/` mount; use `FEISHU_APP_ID_1..` in compose.
5. Make `use_provider_agent=True` the orchestrator default and have the CLI check `claude --version` instead of API keys.
6. Use `[tool.setuptools.packages.find] include=["agents_debate*"]` and add a CI job that runs a non-editable install plus `pytest`.
7. Align the license, push `final-version` to `main`, wire or delete `TerminationNode`, convert early-return tests to `pytest.skip`, and split `gui/app.py` into i18n, runtime, and page modules.

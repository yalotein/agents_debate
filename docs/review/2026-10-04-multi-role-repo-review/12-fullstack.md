# 12 · Full-stack Developer

**Score: 6.0** (September: 4.5) · Findings FS-01…FS-08 · Skeptic verdicts: FS-01 DOWNGRADED to Medium (the compose defect is already tracked in open issue I-015 on a README-disclaimed Docker path); FS-02 merged into the confirmed python-floor finding.

## The GUI/worker contract is now fundamentally sound

The debate runs in a daemon thread that never touches `st.session_state`, reports through a plain `DebateRunner` object, and the UI polls the LangGraph checkpoint from a `st.fragment(run_every=2.0)` timer (gui/app.py:492-609, 1012-1052). Pause is genuinely fixed — `MessageGateway.request_pause()` clears `pause_event` (agents_debate/core/message_gateway.py:160) and agent_node blocks between speeches via `wait_if_paused` (agents_debate/nodes/agent_node.py:146), so the documented "current speaker finishes, then nobody starts" semantics hold, and `request_stop()` releases the event so a paused debate can still be stopped (message_gateway.py:184). Docs and code now agree that Docker is a GUI shell, not a runnable debate. What remains is packaging drift that refuses installs for documented Python versions, a docker-compose.yml whose variable names do not match what the code reads, an always-failing healthcheck, and two smaller GUI/webhook robustness gaps.

### 1. Streamlit rerun vs. the worker thread

The contract is the strongest part of this codebase. The worker never writes `st.session_state` (background threads lack a `ScriptRunContext`); it flips `runner.status`/`runner.result`, and the UI thread polls the checkpoint in `sync_debate_messages()` (gui/app.py:543-609) from a fragment whose timer survives the script finishing. **Refresh mid-debate** works because `get_runtime_store()` (`@st.cache_resource`, gui/app.py:415-422) keeps the orchestrator, runner, and thread_cfg server-side; `initialize_session_state()` reattaches on the next run. **Stop during a speech** is two-pronged: the flag is checked between speeches by `agent_node` and `ClaudeCodeProvider.stop()` SIGKILLs the in-flight process group so the current speech aborts in milliseconds. The residual risk (FS-05) is that the kill can make `graph.invoke` raise in the worker, which records `status = "error"` and shows the failure banner — contradicting the `stopping_hint` copy at gui/app.py:271. The fix is one branch in the worker's `except`: if `check_stop()` is true, synthesize a finished result. **Two tabs** both poll the same checkpoint consistently; the real two-tab concern is cross-session control (FS-06), since `cache_resource` is process-wide — on a shared host a second user is silently attached to the first user's debate, sees its stream, and their Pause/Stop act on it.

### 2. Do the buttons do what their labels say?

- **Start** — gated on `cli_provider.is_available()` (gui/app.py:752-753, 863), which shells `claude --version` with a 5s timeout. Honest (though see the user file: `--version` proves nothing about login).
- **Pause/Resume/Stop** — all three call real gateway methods before rerunning (gui/app.py:929-957); none is cosmetic after the `pause_event.clear()` fix.
- **Send (intervention)** — queues for the target agent *and* requests the interrupt *and* kills in-flight providers *and* appends a visible `human_interrupt` bubble with the target tag (gui/app.py:1155-1187).
- **Sources expander** — rendered from `msg["resources"]` (gui/app.py:655-659); honest in shape, but see the feature file: it has never rendered content in a real run because the extraction layer captured zero resources across all 56 archives.
- **Export JSON / Load archive** — both call the real exporter/loader (gui/app.py:600-604, 1271-1277); the archive list itself has the CWD bug (FS-04, shared with the exporter at export.py:109): `Path("outputs")` resolves against the launch directory, so launching Streamlit from elsewhere silently splits history.

### 3. Environment variable audit

Code reads: `FEISHU_APP_ID_1..4`, `FEISHU_APP_SECRET_1..4`, `FEISHU_GROUP_CHAT_ID`, `AGENTS_MEMORY_DSN`, `AGENTS_MEMORY_API_KEY`, `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `MINIMAX_API_KEY/BASE_URL/MODEL`, `MODERATOR_LLM_PROVIDER/MODEL/API_KEY`, `WEBHOOK_HOST/PORT`, `DEBATE_CONTROL_TOKEN`, `AI_MODEL`.

`.env.example` matches the code on every one of those names. `docker-compose.yml` does not: it forwards singular `FEISHU_APP_ID`/`FEISHU_APP_SECRET` plus the three big-provider keys and the two `AGENTS_MEMORY_*` vars, and omits `FEISHU_GROUP_CHAT_ID`, `MINIMAX_*`, `MODERATOR_LLM_*`, `WEBHOOK_*`, and `DEBATE_CONTROL_TOKEN` (FS-01). Worse, the compose GUI can never see the mounted `.env` anyway: `gui/app.py` never calls `load_dotenv` (only `cli.py:27` does), so the Feishu page finds zero bots in-container regardless. `docs/installation.md` names match the code. `AI_MODEL` appears in code but not `.env.example` — minor gap.

### 4. Docker reality check

The image *will* build and serve the GUI: it installs requirements.txt (streamlit included, making the separate install at Dockerfile:33 redundant, FS-08), copies the package and `gui/`, runs as non-root, and the compose port maps to loopback only. But `HEALTHCHECK` invokes `curl`, which the slim base does not contain, so the container reports unhealthy forever (FS-03); the base tag (`python:3.10-slim` per the image header lineage; the current file pins a 3.11-slim line) disagrees with both candidate floors (FS-08); and with no `claude` binary Start is disabled inside the container exactly as the docs say. An honest shell, not a working deployment — acceptable only because it is documented as such and tracked in docs/issues (which is why the skeptic took FS-01 down to Medium).

### 5. CLI and run.sh

`cli.py` handles `--demo`/`--quick` via `parse_known_args` and falls back to interactive mode; `check_environment()` (lines 47-70) fails hard without `claude` on PATH and only warns when the optional flow-control LLM is missing — correct priority. `run.sh` correctly `cd`s to the script dir, installs deps only if `langgraph` import fails, and forwards `"$@"` to `python -m agents_debate.cli`; it checks `langgraph` only, so a half-installed env still crashes on the actual run — benign, the message is clear enough.

## What this role would do first

Change `requires-python` in pyproject.toml to the decided floor (one line) so the documented install path works again — then verify on a clean venv with `pip install -e .`, `python -m agents_debate.cli --help`, and the pytest suite (baseline 62 passed). Single-line metadata change, no code paths touched, immediately unblocks the install flow the README advertises — and un-blocks the red wheel CI job with it.

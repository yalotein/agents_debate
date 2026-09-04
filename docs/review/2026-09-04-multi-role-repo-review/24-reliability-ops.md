# 24 · Reliability and Operations

**Lens:** process kill, timeouts, checkpointer, singleton gateway, restart behaviour, logs
**Score:** **4.5 / 10**
**Bottom line:** The local Streamlit + Claude Code CLI path works and has real, thoughtful kill/stop plumbing, but the documented Docker path cannot build or run a debate, half of the GUI's max_rounds slider range dies with GraphRecursionError after burning all CLI cost, Pause is a no-op because nothing ever clears pause_event, and the Feishu control API is an unauthenticated prompt-injection channel into tool-enabled agents bound on 0.0.0.0.

Findings below were written by the reliability and operations reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

Scope: `agents_debate/orchestrator.py`, `gui/app.py` (DebateRunner, start/stop/pause), `agents_debate/providers/claude_code_provider.py`, `agents_debate/core/message_gateway.py`, `agents_debate/server/webhook_server.py`, `agents_debate/providers/feishu_longpoll_client.py`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, tests, and release metadata. Every claim below cites file:line. Two claims were verified empirically by driving the real LangGraph graph with fake agents in the `aiart` environment.

### Score

| Dimension | Score (0-10) | Note |
|---|---|---|
| Process kill / stop | 7 | killpg on a fresh session group, stop checked around generation |
| Timeouts | 4 | Per-speech CLI timeout only; Feishu HTTP calls have none; DebateConfig.timeout unused |
| Pause / control correctness | 2 | Pause never blocks |
| Checkpointer / restart | 3 | In-process MemorySaver, constant thread_id, no resume |
| Docker / deploy | 1 | Build fails, no CLI, no curl for healthcheck |
| Security of control plane | 1 | Unauthenticated control API on 0.0.0.0 feeding tool-enabled agents |
| One-debate-at-a-time / singleton | 5 | Works in the common case, racy window and gateway swap |
| Logs / PII | 5 | Content echoed to stdout |
| Tests | 4 | Script tests, silent passes, real CLI calls |
| Docs / metadata | 3 | License, branch, links, Python floor all inconsistent |
| **Overall** | **4.5** | |

### What is genuinely good

The stop path is the strongest part of the codebase. `ClaudeCodeProvider.call_agent` uses `Popen(..., start_new_session=True)` and `stop()` does `os.killpg(os.getpgid(proc.pid), signal.SIGKILL)` (`claude_code_provider.py:132-140`, `59-67`), which is the right way to make an interrupt cut a running `claude -p` immediately instead of waiting on orphaned children. The GUI wires this into both Stop and @mention interrupt (`gui/app.py:939-943`, `1157-1161`). `agent_node` checks stop before, while waiting, and after generation (`agent_node.py:145-175`, `289-304`). The Streamlit worker never writes `st.session_state` and the runtime store in `st.cache_resource` survives a tab refresh (`gui/app.py:389-421`, `492-537`). The long-poll client dedupes by message id and survives per-iteration errors (`feishu_longpoll_client.py:185-194`, `425-430`).

### Findings (worst first)

**F1 Critical. Unauthenticated control plane feeds tool-enabled agents.** `webhook_server.py:214-237` exposes `/api/control/pause|resume|stop` with no auth; `/resume` takes `data.get("message")` and calls `gateway.request_interrupt(message)` (`:224-228`). That text becomes a `[Interrupt] ...` message in debate state (`agent_node.py:210-213`) that every agent reads. Agents run `claude -p --permission-mode auto` (`claude_code_provider.py:29`) and the GUI only ever denies WebSearch/WebFetch (`gui/app.py:840`), so Bash/Write/Edit remain available. The server binds `0.0.0.0` (`:249`, `:286`). Webhook token verification is wrapped in `if event.token:` (`:87`), so omitting the field skips it entirely.

**F2 High. Docker path cannot build or run.** `.dockerignore:44` excludes `README.md`, but `Dockerfile:30` does `COPY README.md .`; the build fails there. The image installs only `gcc g++` (`Dockerfile:11-15`) and never installs Node or the Claude CLI, while the GUI disables Start unless `claude --version` succeeds (`gui/app.py:852`, `claude_code_provider.py:75`). `HEALTHCHECK` shells out to `curl` (`Dockerfile:47-48`) that is not installed. `docker-compose.yml:15` mounts `./config`, which does not exist.

**F3 High. GraphRecursionError for half the slider range.** Neither invoke site passes `recursion_limit` (`orchestrator.py:348-349`, `gui/app.py:504`), so LangGraph's default of 25 applies. The GUI allows `max_rounds` 1-20 (`gui/app.py:757-761`). Running the real compiled graph with fake agents: 3 agents/8 rounds completes; 3 agents/10, 2 agents/12, and 6 agents/20 all raise `GraphRecursionError`. The failure happens after every speech has already been paid for; the GUI records `runner.status = "error"` (`gui/app.py:534-536`) and no export or judge conclusion is produced.

**F4 High. Pause is a no-op.** `request_pause` only sets `pause_requested` (`message_gateway.py:151-159`); `pause_event` is created set (`:32-33`) and `wait_if_paused` returns immediately while it is set (`:247`). A grep for `pause_event` outside the gateway finds only `.set()` calls (`gui/app.py:930`, `945`); `.clear()` is never called anywhere. `check_pause` is defined but no node calls it. The GUI shows the paused hint (`gui/app.py:923-925`, `955-956`) while agents keep calling the CLI. `/api/control/pause` and `commands.py:19` hit the same dead path.

**F5 Medium. No durable checkpoint, no resume, no wall-clock deadline.** `MemorySaver()` (`orchestrator.py:73`) plus the literal `thread_id "debate_session_1"` (`:349`, `gui/app.py:504`) means a restart (compose `restart: unless-stopped`, `docker-compose.yml:33`) comes back empty. Export only runs after invoke returns (`orchestrator.py:357-360`). `DebateConfig.timeout` (`config.py:185`) has no reader outside providers.

**F6 Medium. Feishu HTTP calls without timeouts.** `requests.post(url, json=payload)` (`feishu_longpoll_client.py:72`, `feishu_provider.py:72`) and `requests.get(url, headers=headers, params=params)` (`:118`) can block forever; `stop_all` joins for 2s and gives up (`:496-502`).

**F7 Medium. Gateway singleton swap and racy start guard.** `reset_debate_state` calls `reset_message_gateway()` and grabs a fresh instance (`gui/app.py:459-461`, `message_gateway.py:326-331`), but a running orchestrator keeps the old one (`orchestrator.py:77`, `:282`). The reattach guard requires `runner.status == "running"` (`gui/app.py:398-402`), yet `start_debate` stores `"runner": None` (`:481-483`) before the thread sets it (`:506-508`).

**F8 Medium. Orphaned CLI processes on shutdown.** Daemon worker (`gui/app.py:537`) plus `start_new_session=True` (`claude_code_provider.py:139`) and no `atexit`/signal handlers means Streamlit exit leaves `claude -p` running. The timeout path calls `stop()` without `proc.wait()` (`:144-146`).

**F9 Medium. Tests that do not test.** `tests/test_human.py` is a module-level script with no `test_` functions; `pytest --collect-only -s` executes it. `test_orchestrator_provider.py:34-37` and `test_provider_agent.py:18` `return` when the CLI is absent (green pass) and otherwise run a real debate. The lead that `skipif("not os.getenv(...)")` is always skipped was checked and rejected: pytest evaluates string conditions with `os` in scope.

**F10 Low. PII in logs.** Message content and names are printed (`feishu_longpoll_client.py:214`, `224`, `299-300`; `webhook_server.py:109-112`; `message_gateway.py:55-57`).

**F11 Low. Dead config and dead node.** `enable_research` is read from `model_dump()` (`orchestrator.py:203`, `244`) but is not a `DebateConfig` field (`config.py:130-189`), so it is always True. `TerminationNode` is exported (`nodes/__init__.py:6,11`) but never added to the graph (`orchestrator.py:270-284`).

**F12 Low. Metadata drift.** `LICENSE:1` is MPL-2.0; `pyproject.toml:14,19` and `README.md:7,244` say MIT. `origin/main` contains only `.gitignore` and `LICENSE`. `CLAUDE.md:12` links a root `HOW_TO_DEBATE.md` that lives at `examples/HOW_TO_DEBATE.md`; `CLAUDE.md:26` lists a missing `config/`. Python floor is 3.9 (`docs/DEPLOYMENT.md:13`), 3.10 (`pyproject.toml:10`), 3.11 (`README.md:8`). Compose passes `FEISHU_APP_ID` (`docker-compose.yml:31`) while the code reads `FEISHU_APP_ID_{i}` (`feishu_provider.py:438`). No `.github` directory.

### Recommendations

1. Pass a computed `recursion_limit` (2 x agents x max_rounds + 10) at both invoke sites and add the fake-agent regression test at max_rounds=20.
2. Make `request_pause` clear `pause_event`, add `resume()`, and test that `wait_if_paused` blocks.
3. Put a shared-secret check on `/api/control/*` and `/api/status`, reject token-less webhook events when a token is configured, bind to `127.0.0.1` by default, and deny Bash/Write/Edit for debate agents unless explicitly enabled.
4. Fix the container: stop ignoring README/LICENSE, install curl and the Claude CLI, drop the `./config` mount, document credential mounting.
5. Swap `MemorySaver` for `SqliteSaver` under `/app/outputs`, use a per-debate thread id, and add a resume path.
6. Add `timeout=` to every `requests` call and register atexit/SIGTERM handlers that call `provider.stop()` for all agents.
7. Guard start with a process-level lock and stop replacing the global gateway on start.
8. Convert script tests to real pytest with skips and a `live` marker; align license, default branch, doc links and Python floor.

---

## Round advance

**Added by the reviewer of record after reproduction; not in the original fleet report.**

Driving the compiled graph with three fake agents, `max_rounds=5`, and
`enable_early_termination=False` (no CLI, no API key) produced this transcript:

```
round=0 stage=init       Moderator
round=1 stage=opening    A1
round=1 stage=opening    A2
round=1 stage=opening    A0
round=2 stage=rebuttal   A1
round=3 stage=counter    A2
round=4 stage=additional A0
round=4 stage=closing    A1
round=5 stage=concluded  A2
round=5 stage=concluded  Judge
speeches per round: {1: 3, 4: 2, 2: 1, 3: 1, 5: 1}
speeches per agent: {'A1': 3, 'A2': 3, 'A0': 2}
```

Fifteen speeches were configured; eight were delivered. Cause: `_select_next_speaker`
(`moderator_node.py:281-286`) decides "everyone has spoken" by counting distinct
AGENT-role senders in the last `len(agent_order)` messages. After the opening
round that window always straddles the previous round's tail, so the count hits
`len(agent_order)` after every single speech and `_advance_stage` fires each time.
`_advance_stage` (`:330-348`) then walks a fixed five-stage ladder and increments
the round on each stage change, so the debate concludes when the ladder runs out,
not when `max_rounds` is reached.

Combined with the missing `recursion_limit` (F3), a user who sets 3 agents and 10
rounds gets either a `GraphRecursionError` after paying for every speech or a
debate that ends on round 5. Fix in
[40-remediation-plan.md](40-remediation-plan.md#wave-2--round-advance-and-stage-ladder--2-hours).

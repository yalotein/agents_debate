# 10 · Architect

**Lens:** framework design, graph topology, state model, layering, packaging, extension points
**Score:** **5.0 / 10**
**Bottom line:** The runtime core (moderator-as-router, ProviderAgent over Claude Code CLI, MessageGateway HITL) is coherent and works when driven from the GUI or quick_start.py, but the framework around it lies about itself: the wheel ships without subpackages, the Docker image cannot run debates, the library and CLI defaults still take the forbidden API-key path, GUI pause is a no-op, the control API is unauthenticated, and LangGraph is a thin Command-goto router with a dead TerminationNode. Fix packaging, defaults, and pause before calling this a platform.

Findings below were written by the architect reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

### Scope

Read in full: `CLAUDE.md`, `docs/architecture.md`, `docs/architecture/overview.md`, `agents_debate/orchestrator.py`, `agents_debate/core/state.py`, `agents_debate/core/config.py`, `agents_debate/core/message_gateway.py`, all of `agents_debate/nodes/`, the `agents/`, `providers/`, and package `__init__.py` files, `pyproject.toml`, `Dockerfile`, `docker-compose.yml`, `requirements.txt`, the relevant parts of `gui/app.py`, `cli.py`, and `server/webhook_server.py`. Every claim below is anchored to a file and line.

### Score

| Dimension | Score (0-10) | One-line reason |
|---|---|---|
| Framework design | 6 | Orchestrator, gateway, and flow-control separation are sound; defaults contradict the stated architecture |
| Graph topology | 4 | LangGraph with zero edges; all routing is `Command(goto=)`; TerminationNode is dead code |
| State model | 5 | One TypedDict, no reducers, hand-rebuilt message lists, phantom `enable_research`, decorative checkpointer |
| Layering | 5 | GUI is the only place tool policy and ProviderAgent are enforced; CLI and library defaults take the forbidden path |
| Dual-stack hygiene | 3 | Two state systems, three agent stacks, a stub provider, and legacy API-key config all exported |
| Packaging | 2 | Wheel omits subpackages; Docker image cannot run a debate; license metadata wrong; default branch empty |
| Extension points | 5 | Provider ABC is clean, but defaults advertise Bash/Write/Edit with an undocumented permission mode |
| **Overall** | **5** | Works from the GUI and quick_start; fails as a distributed package and lies in several places |

### What is actually there

`DebateOrchestrator._build_workflow` (orchestrator.py:260-292) adds a `moderator` node, a `judge_node`, and one `agent_<name>` node per participant, sets the entry point, and compiles with an in-process `MemorySaver` (orchestrator.py:73). There is no `add_edge` or `add_conditional_edges` call. Every transition is a `Command(goto=...)` returned from a node (moderator_node.py:149, 166, 224, 244, 278; agent_node.py:133, 158; judge_node.py:98). The moderator's `__call__` is annotated `-> Command:` with no `Literal` destinations (moderator_node.py:131). So LangGraph is used as a state container plus a goto dispatcher, not as a declared graph. That is a legitimate design, but the docs draw a different picture: `docs/architecture.md` and `overview.md:22,41` show a Termination node between Moderator and Judge. `TerminationNode` exists and is exported (`nodes/__init__.py:6`) but a grep across `agents_debate`, `gui`, `tests`, and `examples` finds no other reference. Termination actually lives inside the moderator (`_check_termination`, moderator_node.py:350-386, with LLM and heuristic paths).

The state model is a single `DebateState` TypedDict with no `Annotated` reducers (grep of state.py), so each node rebuilds `state["messages"] + [...]` by hand (agent_node.py:132). `state.py:5-8` advertises two state systems; `AgentStateV2` and `create_initial_state_v2` are referenced nowhere outside the file.

### Findings (worst first)

1. **[High] Wheel ships only the top-level module.** `pyproject.toml:50-51` `packages = ["agents_debate"]`. The checked-in `build/lib/agents_debate` contains only `__init__.py __main__.py cli.py commands.py orchestrator.py`, and `agents_debate.egg-info/SOURCES.txt` lists exactly those five modules. `agents_debate/__init__.py:9` imports `agents_debate.core.config`. A non-editable install cannot import the package; only `pip install -e .` (CONTRIBUTING.md:11) hides it.

2. **[High] Docker path cannot run a debate.** `Dockerfile:1` is `python:3.11-slim`; lines 11-15 install only `gcc g++`; no Node or `claude` CLI is installed, yet `gui/app.py:476` hard-codes `use_provider_agent=True, provider_type="claude_code"`. `Dockerfile:48` health-checks with `curl`, which is not installed. `docker-compose.yml:15` mounts `./config`, which does not exist. `docker-compose.yml:31` exports `FEISHU_APP_ID` while `feishu_provider.py:438` reads `FEISHU_APP_ID_{i}` and `.env.example:48` defines `FEISHU_APP_ID_1`. `requirements.txt` has no streamlit (Dockerfile:23-24 patches it in).

3. **[High] Defaults contradict the golden rule.** `orchestrator.py:49` `use_provider_agent: bool = False`, falling to `DebateAgent(...)` at 234-245. `quick_debate()` (orchestrator.py:446) and the console script (`cli.py:153`) call `DebateOrchestrator()` with no arguments, and `cli.py:50-53` refuses to run without `OPENROUTER_API_KEY`. `CLAUDE.md:35` says agents MUST use ProviderAgent and no API keys exist; `docs/architecture.md:50,59` say ProviderAgent is the default; `overview.md:15` recommends PersonaAgent. Three documents, three answers, and the code picks a fourth.

4. **[High] Pause is a no-op.** `message_gateway.py:151-160` `request_pause` sets `pause_requested` and fires callbacks but never calls `pause_event.clear()`; the event is created set (`:32-33`). `wait_if_paused` (`:247`) loops on `pause_event.wait`, which returns immediately while set. The GUI pause button (`gui/app.py:923`) calls only `request_pause()`. No file calls `pause_event.clear()`, and `check_pause()` (`:222`) has no callers.

5. **[High] Control plane is unauthenticated.** `webhook_server.py:87-92` verifies the Feishu token only `if event.token:`; omit the field and verification is skipped. `/api/control/pause|resume|stop` (`:214-238`) call the global gateway with no auth; `resume` injects arbitrary text via `request_interrupt`. The server binds `0.0.0.0` (`:249`, `:286`).

6. **[Medium] Graph is a goto router with a dead TerminationNode.** See "What is actually there". Either wire the node with conditional edges and Literal-typed Commands, or delete it and the diagrams.

7. **[Medium] Dual stacks are all live.** `agents/__init__.py:3-7` exports DebateAgent, PersonaAgent, ProviderAgent; PersonaAgent is used only by `examples/demo_persona.py`. `providers/__init__.py:31-34` registers `"codex": CodexProvider`, and `orchestrator.py:50,62` accepts `provider_type="codex"`, but `codex_provider.py:33-39` always returns `success=False, error="Codex Provider not yet implemented"`. `DebateConfig` still carries `ai_provider=OPENROUTER`, `model="anthropic/claude-3-5-sonnet:beta"`, `api_key` (`config.py:148-152`) next to `provider_config` and `flow_control`.

8. **[Medium] Phantom `enable_research` field.** `orchestrator.py:203,244` read `config.model_dump().get("enable_research", True)`; `DebateConfig` (`config.py:130-189`) has no such field, so it is always True. The GUI compensates by stripping `WebSearch`/`WebFetch` (`gui/app.py:840`).

9. **[Medium] License and branch hygiene.** `LICENSE:1` is MPL-2.0; `pyproject.toml:14,19` and `README.md:7,244` say MIT. `git ls-tree origin/main` returns only `.gitignore` and `LICENSE`; `origin/HEAD` points at main. Author and URLs are placeholders (`pyproject.toml:12,48-50`).

10. **[Low] Decorative checkpointer.** `thread_id` is the constant `"debate_session_1"` in `orchestrator.py:349` and `gui/app.py:504`; `MemorySaver` is per-orchestrator and in-process. Nothing can be resumed or addressed by id.

11. **[Low] Provider defaults are permissive.** `claude_code_provider.py:29` `permission_mode: str = "auto"` is passed straight to the CLI (`:103`); `:234-237` advertise `Bash`, `Write`, `Edit`. The only restriction surface is the GUI web-tool toggle.

12. **[Low] Docs drift.** `CLAUDE.md:11` links a root `HOW_TO_DEBATE.md` that lives at `examples/HOW_TO_DEBATE.md`; `CLAUDE.md:26`, `AGENTS.md:27`, and `docs/installation.md:56` reference a `config/` directory that does not exist; `CLAUDE.md:58-63` recommends OpenRouter under the same file's no-API-key rule; Python floor is 3.9 (`docs/DEPLOYMENT.md:13`), 3.10 (`CONTRIBUTING.md:10`, `pyproject.toml:9`), or 3.11 (`README.md:8`). `gui/app.py` is 1524 lines.

One lead did not survive verification: `@pytest.mark.skipif("not os.getenv('OPENROUTER_API_KEY')")` (`tests/test_basic.py:104`) is a pytest string condition, which pytest evaluates with `os` in scope, so the test is not unconditionally skipped. Not filed.

### Strengths worth keeping

- Flow-control LLM is isolated in `FlowControlConfig` (`config.py:101-116`) and degrades to heuristics without a key (`orchestrator.py:179-188`, `moderator_node.py:375-386`).
- `MessageGateway` is a real thread-safe HITL channel; stop releases a paused debate (`message_gateway.py:161-173`) and `agent_node.py:146-159` turns a stop-while-paused into a clean judge transition.
- The GUI worker never touches `st.session_state` and explains why (`gui/app.py:490-498`); stop kills the live `claude` subprocess (`gui/app.py:933-943`).
- The entry points users copy (`README.md:145`, `examples/quick_start.py:71-74`, `gui/app.py:476`) all follow the golden rule.

### Recommendations

1. Fix distribution first: `packages.find`, a clean-venv wheel smoke test, one license, main as the real branch.
2. Flip `use_provider_agent` to True everywhere, replace the API-key environment check with a `claude` CLI check, and delete `overview.md`.
3. Add `self.pause_event.clear()` to `request_pause` and a threaded test; delete `pause_requested`/`check_pause`.
4. Require the Feishu token when configured, put a shared secret on `/api/control/*`, bind 127.0.0.1 by default.
5. Decide on LangGraph: wire TerminationNode with typed edges or delete it and the diagrams.
6. Prune V2 state, PersonaAgentV2, the codex registration, and legacy provider fields; add `enable_research` as a real field.
7. Make the Docker image real (Node + Claude Code, auth volume, urllib healthcheck, correct env names) or remove it from the README.
8. Split `gui/app.py` and move tool policy into the orchestrator so the GUI is not the security boundary.

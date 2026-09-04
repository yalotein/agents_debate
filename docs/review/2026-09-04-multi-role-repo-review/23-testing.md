# 23 · Testing and QA

**Lens:** hermetic vs live, collection hygiene, mocks, coverage of HITL, graph, GUI, Feishu
**Score:** **3.0 / 10**
**Bottom line:** The documented test command (`pytest tests/`) fails out of the box on a fresh checkout (ImportError in tests/test_provider_agent.py), two of the five "test" files are live scripts that either spawn real `claude -p` debates or silently pass, one is a print-only script with zero tests, and the only hermetic suite (memory + basic state) covers none of the product's core surfaces: LangGraph graph construction, HITL pause/interrupt, the GUI, or the Feishu webhook/control API. Real defects that a single unit test would have caught (Pause is a no-op, wheel omits every subpackage) are shipping.

Findings below were written by the testing and qa reviewer from the real tree at `995ce76` and re-checked by an independent skeptic (see [README.md](README.md#methodology)). Corrections applied after verification are marked **[Correction]**.

---

Reviewed every file under `tests/`, ran `pytest --collect-only` and a full `pytest tests/` in a Python 3.11 / pytest 8.3.4 environment with `claude` removed from PATH and `OPENROUTER_API_KEY` unset, inspected the build artifact under `build/lib`, and traced the pause, webhook, and graph code paths the tests are supposed to cover.

### Score

| Dimension | Score (0-10) | Note |
|---|---|---|
| Suite passes as documented | 1 | `pytest tests/` fails on a clean checkout (ImportError) |
| Hermetic vs live | 2 | One collected test spawns real `claude -p` debates when the CLI exists |
| Pytest collection hygiene | 3 | Two scripts and one print-only module under `tests/`; 8 `def test_` scripts under `examples/` |
| Mocks vs no-mock rule | 5 | Mocks confined to memory factory tests; still patch `__init__` away |
| HITL / graph / GUI / Feishu coverage | 1 | Zero pytest coverage of any of the four |
| Packaging as tested | 2 | Wheel omits every subpackage; only editable installs work |
| CI | 0 | No `.github/` |
| **Overall** | **3** | |

### What actually happens when you run the suite

```
23 tests collected
1 failed, 21 passed, 1 skipped in 0.22s
FAILED tests/test_provider_agent.py::test_provider_agents
  ImportError: cannot import name 'AgentType' from 'agents_debate.core.persona'
SKIPPED tests/test_basic.py:104: condition: not os.getenv('OPENROUTER_API_KEY')
```

Two clarifications against the leads I was asked to verify. First, `@pytest.mark.skipif("not os.getenv('OPENROUTER_API_KEY')")` at `tests/test_basic.py:104` is not an always-skip bug: pytest evaluates string conditions, and the skip reason above shows the expression was evaluated. Second, `testpaths = ["tests"]` in `pyproject.toml:66` means a bare `pytest` does not sweep `examples/`. Both are genuine positives.

### Findings (worst first)

1. **High, `tests/test_provider_agent.py:20`.** `from agents_debate.core.persona import PersonaConfig, DebateConfigV2, AgentType` imports a symbol that does not exist anywhere in the package (`persona.py` defines only `PersonaConfig` at line 12 and `DebateConfigV2` at line 61). The documented command in `CONTRIBUTING.md:33` and `CLAUDE.md` is red on every machine.

2. **High, `tests/test_orchestrator_provider.py:33`.** `if not provider.is_available(): ... return` followed at lines 95-96 by `orchestrator.setup(config)` / `result = orchestrator.run_debate()`, with no assert in the function. With `claude` on PATH this "unit test" runs a real three-agent, two-round debate through the CLI; without it, the test passes having done nothing. It is collected as `test_orchestrator_with_provider`.

3. **High, `pyproject.toml:60`.** `packages = ["agents_debate"]` lists only the top-level package. The built artifact confirms it: `build/lib/agents_debate` holds exactly `__init__.py, cli.py, orchestrator.py, commands.py, __main__.py`, and `SOURCES.txt` has five `agents_debate/` entries. `tests/test_basic.py:9` (`from agents_debate.core import ...`) only passes because everyone uses `pip install -e .`.

4. **High, `agents_debate/core/message_gateway.py:158`.** `request_pause` sets `self.pause_requested = True` and fires callbacks; it never calls `pause_event.clear()`. The event is `.set()` in the constructor (line 33), and `wait_if_paused` (line 247) is `while not self.pause_event.wait(timeout=poll_seconds)`, which returns immediately while set. `check_pause` (line 222) has no callers. So the Streamlit Pause button (`gui/app.py:923`) and `POST /api/control/pause` (`webhook_server.py:217`) do not pause anything. No test touches pause.

5. **High, `agents_debate/server/webhook_server.py:87`.** `if event.token:` guards the token comparison, so a request without a `token` key skips verification entirely (`token: Optional[str] = None` at line 26). `/api/control/pause|resume|stop` (lines 214-236) have no auth; `control_resume` injects arbitrary text via `gateway.request_interrupt(message)`. Default bind is `host="0.0.0.0"` (lines 249, 286). No FastAPI TestClient tests exist.

6. **Medium, `agents_debate/orchestrator.py:270`.** The only `add_node` calls are `moderator` (270), `judge_node` (278), and per-agent nodes (284). `TerminationNode` is imported and exported in `nodes/__init__.py:6,11` but never wired. The only graph assertion in the suite is `assert orchestrator.graph is not None` at `test_basic.py:124`, gated on an OpenRouter key.

7. **Medium, `tests/test_human.py:44`.** No `def test_`, no `assert`; module-level code runs at collection and prints `Test passed! Human participation functionality correctly implemented` unconditionally. Collection lists zero items from it.

8. **Medium, `examples/test_hitl_integration.py:19`.** HITL, mention parsing, ghost mode, long-poll, and Feishu behaviour are all "tested" by scripts that `print` and `return False`. Eight `examples/test_*.py` files define `def test_*`, three lack a `__main__` guard, and `agents_debate/examples/test_feishu_api.py:12` reads `FEISHU_APP_ID_1` at import. `pytest examples/` would report the `return False` cases as PASSED.

9. **Medium, `agents_debate/providers/claude_code_provider.py:29`.** `permission_mode: str = "auto"` is passed as `--permission-mode` (line 103); `get_available_tools` advertises `Bash`, `Write`, `Edit` (lines 234-237). The GUI only removes `WebSearch`/`WebFetch` (`gui/app.py:840`). Finding 2 therefore runs debate agents with shell and file-write access from inside `pytest`. Nothing pins the argv.

10. **Medium, `agents_debate/orchestrator.py:203`.** `config.model_dump().get("enable_research", True)` (also line 244) reads a key that `DebateConfig` does not declare; pydantic drops it, so research is always on. Untested.

11. **Medium, `tests/test_memory_integration.py:43`.** `mock.patch.object(MemoryClient, "__init__", return_value=None)` (also lines 50, 63) means the factory tests only check kwargs plumbing. This is the only mock use in the repo, but it conflicts with the operator's global "no mocks, use real APIs" rule, and with no `.github/` directory there is no CI to notice that finding 1 was pushed red.

12. **Low, `agents_debate/orchestrator.py:349`.** `thread_id: "debate_session_1"` is hardcoded (also `gui/app.py:504`) against an in-process `MemorySaver` (line 73), so consecutive debates in one process share a checkpoint thread. Also unguarded by any check: `LICENSE:1` is MPL-2.0 while `pyproject.toml:14` and `README.md:244` say MIT; Python floor is 3.9 (`docs/DEPLOYMENT.md:13`), 3.10 (`pyproject.toml:10`), and 3.11 (`README.md:105`) depending on the file; `CLAUDE.md` links a root `HOW_TO_DEBATE.md` that lives at `examples/HOW_TO_DEBATE.md`; `config/` does not exist; `git ls-tree origin/main` contains only `.gitignore` and `LICENSE`.

Docker notes verified while tracing: `Dockerfile` installs only `gcc g++` via apt yet the `HEALTHCHECK` shells out to `curl`; it installs `streamlit` with a separate `pip install` because `requirements.txt` lacks it; there is no Claude Code CLI in the image although `CLAUDE.md` mandates the ProviderAgent path; `docker-compose.yml` mounts `./config` (missing) and exports `FEISHU_APP_ID` while the code reads `FEISHU_APP_ID_1` (`feishu_provider.py:438`). None of this is exercised by a test.

### Recommendations

1. Get to green and hermetic first: rename `tests/test_provider_agent.py` and `tests/test_orchestrator_provider.py` to `examples/run_*.py`; rewrite `tests/test_human.py` as two assert-based tests.
2. Add three small unit tests that would have caught real bugs: `MessageGateway` pause/resume/stop-while-paused (needs the one-line `pause_event.clear()` fix), FastAPI `TestClient` auth tests for the webhook and `/api/control/*`, and a graph-shape test built with `use_provider_agent=True` (no API key required) asserting node names and edges.
3. Switch to `[tool.setuptools.packages.find] include = ["agents_debate*"]` and add a CI job that builds the wheel, installs it into a clean venv, and runs `pytest tests/` from outside the repo root with `claude` absent from PATH.
4. Default debate agents to `disallowed_tools=["Bash","Write","Edit"]`, extract argv construction into a pure method, and unit-test it.
5. Add `enable_research` to `DebateConfig`, generate a per-run `thread_id`, reconcile license and Python-version metadata, fix the `HOW_TO_DEBATE.md` link, and push `final-version` to `main`.

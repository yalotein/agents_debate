# 10 · Architect

**Score: 6.0** (September: 5.0) · Findings ARCH-01…ARCH-11 · Skeptic verdicts: ARCH-01 CONFIRMED (High); ARCH-03 DOWNGRADED to Medium (latent — no shipped path hosts two debates per process).

## Where the tree stands now

The September review scored this 4.4/10 on the back of a runtime that worked and a frame that lied: wheel without subpackages, Docker that could not debate, defaults on the forbidden API-key path, a pause button that did nothing, and an unauthenticated control plane. The harden plan (docs/plans/2026-09-04-harden-and-fix-from-review) closed those, and the closure is verifiable in-tree, not just claimed:

- `agents_debate/orchestrator.py:41-47` now derives the recursion limit from agent count and max rounds — `2 * max(1, agent_count) * max(1, max_rounds) + 10` — with the hop arithmetic explained in the docstring. The "~8 rounds then abort" failure is gone by construction, and `tests/test_graph.py` asserts the node set.
- `agents_debate/core/message_gateway.py:150-184` implements pause as a real `threading.Event`: `request_pause` clears it, `wait_if_paused` blocks on it, and `request_stop` sets it so a paused debate wakes and terminates. HITL is now a protocol, not a flag.
- `agents_debate/providers/__init__.py` refuses `provider_type="codex"` with an explicit `ValueError` naming the stub, instead of building a silent corpse of a debate. `agents_debate/server/webhook_server.py:135-137` verifies the Feishu token whenever one is configured (the omit-the-field bypass is closed), and `:85-99` gates every `/api/*` route behind `DEBATE_CONTROL_TOKEN`, disabling the control API outright when unset.
- `pyproject.toml:54-55` now uses `packages.find` with `include = ["agents_debate*"]`, so the wheel carries `core/`, `nodes/`, `agents/`, `providers/`, `prompts/`, `server/`, `utils/` — the prior ship-five-modules failure is fixed.
- `agents_debate/cli.py:54` checks for the `claude` binary instead of demanding an OpenRouter key, and `gui/app.py:476` plus `examples/quick_start.py` both pass `use_provider_agent=True`.

With 62 tests green, the engine is now the honest center of the repo. What remains is everything *around* the engine, and that is where the score stalls at 6.0 rather than climbing.

## The one decision that gates a stranger's install

`pyproject.toml:10` reads `requires-python = ">=3.13"`. `README.md:105` reads `- Python 3.11+`. `pyproject.toml:61-62` tells mypy `python_version = "3.11"`; `:58-59` tells black to target `py311`/`py312`; the checked-out `.venv` runs 3.11.14. These cannot all be true, and pip wins the argument: on any interpreter the README blesses, `pip install .` refuses with "requires a different Python" (reproduced by the lead), so the console script `agents-debate` defined at `pyproject.toml:47` is uninstallable on the documented floor, and the Deployment section's "pip install, one command" (README.md:98) is a promise the metadata rejects. The classifier list even advertises both 3.11 and 3.13 (`pyproject.toml:21-22`), which pip ignores but humans read as "both fine". The skeptic pass found the mismatch is five-way: `environment.yml` and `docs/installation.md:7` say 3.13 while `docs/installation.md:81`, `Dockerfile` (`python:3.11-slim` base per the fullstack file), CI, mypy, and black side with 3.11. Fixing this is one line plus one smoke test; not fixing it means every downstream user hits the same wall in the first minute — and main's CI is red over it right now.

The dependency story has the same shape plus a sharper edge: `requirements.txt:8` pins `langgraph==0.3.21` while `pyproject.toml:30` floors `langgraph>=0.3.21`, and the same ==/>= split repeats for pydantic, httpx, dotenv, and the langchain family. Worse, the two files declare different *sets*: pyproject's dependency list omits fastapi, uvicorn, streamlit, requests, psycopg2-binary, and cryptography, so a `pip install agents-debate` produces a wheel whose webhook server silently disables itself (`webhook_server.py:13-18` sets `FASTAPI_AVAILABLE=False` on ImportError). Two install paths already ship functionally different software today.

## The concurrency ceiling nobody has hit yet

`get_message_gateway()` is a process-global singleton, and every layer pulls it: the orchestrator (`orchestrator.py:89`), the moderator node itself (`moderator_node.py:42`), the Feishu provider agents (`agents/feishu_provider_agent.py:140`), and the webhook server (`server/webhook_server.py:262,272,279`). The parameter exists — `DebateOrchestrator.__init__` accepts a `message_gateway` — but the nodes re-bind the module global instead of honoring the injection, so pause/stop/interrupt are process-scoped. The GUI dodges this by calling `reset_message_gateway()` between debates and enforcing one debate at a time; a Feishu server hosting two group debates cannot dodge it. The skeptic downgraded this to Medium because no shipped entry point hosts two concurrent debates today — real defect, no current victim — but it caps the flagship Feishu story at one live debate per process the day someone tries.

## The doc that still draws a different system

My brief asked whether docs/architecture.md survived the hardening. Mostly yes — the component table and lifecycle match the code — but the topology sections did not:

- Line 51: "construct the LangGraph graph (one node per agent + moderator + termination + judge)". The orchestrator never adds a termination node; termination lives inside `ModeratorNode._check_termination` (moderator_node.py:380-416).
- Lines 23-27: the big-picture diagram chains `agent_A ──▶ agent_B ──▶ agent_C`. In reality no agent node ever goes to another agent; every one returns `Command(goto="moderator")` (agent_node.py:417-420), and the moderator fans out again.

`TerminationNode` is still defined, still exported (`nodes/__init__.py:6`), and still referenced by nothing — dead code plus a misleading diagram in the same stroke. Either wire it with typed `Literal` edges (which would also make the graph self-documenting) or delete both the class and the diagram boxes. Until then, the doc is the place contributors go to be wrong.

## The stacks that never got pruned

The dual-stack finding from September is half-fixed: the *default* is now the provider path, and codex fails loudly. But the legacy anatomy is all still exported and reachable — `orchestrator.py:11` imports `DebateAgent` for the `use_provider_agent=False` branch; `agents/__init__.py` exports `PersonaAgent`; `DebateConfig` still carries `ai_provider`, `model`, `api_key` (config.py:148-152) including the stale `"anthropic/claude-3-5-sonnet:beta"` default; and a dozen root examples still construct `FeishuDebateAgent`/`StructuredDebateAgent` directly (e.g. `examples/feishu_debate.py:88`). Only the provider path is CI-covered, so the rest is untested surface that must be carried through every refactor. The roadmap defers the plugin API to v1.0, which is fine — but "deferred" should mean removed-from-defaults, not present-and-rotting. Related: `agents_debate/examples/check_feishu_setup.py` sits *inside* the package (no `__init__.py`, so it will not even ship), while `LONGPOLL_STATUS.md` points users at a root-level `examples/check_feishu_setup.py` that does not exist — two trees, one broken pointer.

## State model nits that will matter later

`DebateState` has no annotated reducers, so every append site rebuilds `state["messages"] + [...]` by hand — six in `agent_node.py` alone (lines 132, 221, 243, 366, 418, 431). Today that is merely verbose. The moment anyone adds a parallel branch (two agents rebutting simultaneously is an obvious v0.2 feature), lost-update appends become a real corruption mode. Meanwhile `human_interrupt_requested`/`human_interrupt_message` (state.py:160-161) have zero readers outside the file — dead contract fields that mislead anyone reasoning about HITL through the type. And `create_initial_state`'s supporter ordering (`insert(0, name)` per supporter, state.py:191) reverses configured order when there is more than one — the lead reproduced it: configured `X, Y, Z, W` produced `['Y_support', 'W_neu', 'X_support', 'Z_opp']`.

## Release hygiene

There is a root `CHANGELOG.md` *and* `docs/changelogs/`, a `docs/release_notes_v0.1.0.md`, and no tag anywhere. Three artifacts, zero immutable references. Pick `docs/changelogs/` as canonical (the workspace convention already says so), make the root file a pointer, and tag `v0.1.0` at the current SHA so "the version I ran" is a sentence people can finish.

## Score rationale

Six means: the engine works from a clone, the tests are real, the HITL path is genuinely implemented, and the previous Highs are verifiably closed — but the product cannot be installed on its documented interpreter, ships no release reference, would corrupt state under concurrent debates, and its own architecture document draws a graph that does not exist. Every remaining item is a decision plus a small diff; none is a rewrite.

## What this role would do first

Open one PR titled "make the install true": set `requires-python = ">=3.11"` (or commit to 3.13 everywhere), collapse requirements.txt to a derived lock, and tag v0.1.0 after CI proves `pip install . && agents-debate --help` on a clean venv at the chosen floor. Twenty lines, and the repo's first promise to a stranger finally holds — everything else (gateway scoping, TerminationNode, doc topology) builds on that floor being solid.

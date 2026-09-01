# Code Quality Report — 2026-09-01

Scope: `agents_debate/` (core package) + `gui/`, checked with `ruff` + `black`, tests via `pytest`.

## Summary

| Item | Result |
|---|---|
| Real bugs fixed (F821 undefined name) | 6 |
| Redefined/dead code fixed (F811/F841) | 9 |
| Unused imports removed (F401) | 60 |
| Import sorting (I001) | 47 blocks fixed |
| black formatting | 44 files reformatted |
| Dead branches deleted | `feat/feishu-integration-completed`, `initial-upload` (both fully contained in feature branch; remote copies left for the user to decide) |
| Tests after cleanup | 20 passed, 1 skipped (`tests/test_basic.py`, `tests/test_memory_integration.py`) |

## Real bugs found & fixed

1. **`nodes/termination_node.py`** — `DebateStage.CONCLUDED` used without import → would `NameError` when a debate terminates via that path.
2. **`prompts/structured.py`** — `json.dumps` in JSON formatting path without `import json` → JSON structured output was broken.
3. **`providers/feishu_longpoll_client.py`** — `__main__` block used `os`/`sys` without import.
4. **`utils/llm.py`** — `print_info` used without import (interrupt-detection logging).
5. **`agents/debate_agent.py`** — two `__init__` definitions; the second silently disabled the deprecation warning. Merged into one `__init__` that warns.
6. **`nodes/moderator_node.py`** — three references to a nonexistent local `messages` (leftover from a refactor) in round-boundary and termination checks → would `NameError` when `shuffle_speakers` enabled or in the convergence check.

## Remaining lint findings (intentionally left)

- `UP006/UP045/UP035` (~330): `typing.Dict`/`Optional` style, pre-3.9 idioms. Cosmetic; a full modernization would churn every file.
- `BLE001` (41): broad `except Exception` — deliberate in debate-critical paths where any failure must degrade, not crash, the debate.
- `DTZ003/DTZ005` (18): naive datetimes — internal timestamps only.
- `E722/S110` (6): bare excepts in best-effort cleanup paths.

These are style/robustness suggestions, not defects; changing them now would add release risk without functional benefit. Revisit post-v0.1.

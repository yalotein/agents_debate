# 2026-10-05 · M1 perimeter: floor, lint scope, dependency truth

## What was done (close-review-gaps M1; register H-01, H-02, H-03, L-03, L-04, M-12)

- **Floor decided: Python 3.13** (per the plan recommendation; the 2026-09-26
  wave's direction). Aligned in: pyproject classifiers/mypy/black, README and
  README_zh badges + prerequisites, CONTRIBUTING, Dockerfile base
  (`python:3.13-slim`), `docs/installation.md`, and both CI jobs. CI matrix is
  3.13-only — a 3.11 job is incoherent with a `requires-python >= 3.13` wheel.
- **Lint truth:** the 418-error CI failure was ruff 0.16's expanded defaults,
  not repo rot — with the original rule set the tree is clean. Added
  `[tool.ruff.lint] select = ["E4","E7","E9","F"]` to pin the enforced scope,
  pinned `ruff==0.16.10`/`black==25.1.0` in CI, `ruff>=0.16` in dev extras.
  Adopting the wider rule set (418 findings, mostly pyupgrade) is deliberate
  future work, not a regression.
- **Dependency truth:** pyproject now carries `server` (fastapi, uvicorn,
  requests), `gui` (streamlit), `memory` (psycopg2-binary>=2.9.11) extras;
  `cryptography` dropped (imported nowhere). requirements.txt is now
  `-e .[server,gui,memory,dev]` — one dependency source. `langgraph` capped
  `<1.0` (1.x changes graph APIs the code has not been adapted to). The CI
  wheel job installs `dist/*.whl[server]` and asserts
  `webhook_server.FASTAPI_AVAILABLE`.
- **Bug fixed by the new wheel assertion:** `webhook_server.py` imported
  `BaseModel` inside the fastapi try-block while defining
  `FeishuWebhookEvent(BaseModel)` unconditionally — without fastapi the module
  crashed with NameError instead of degrading. `pydantic` is a core dep;
  its import moved out of the try. Verified: import with fastapi/uvicorn
  blocked degrades cleanly with `FASTAPI_AVAILABLE=False`.
- **Dockerfile:** base bumped to 3.13-slim, installs `.[gui]` from
  pyproject (the redundant separate streamlit layer and its stale comment
  removed), healthcheck switched from the absent `curl` to a python urllib
  one-liner (register M-12), and `.dockerignore` no longer excludes the
  README.md the build COPYs (the old excluded-yet-copied break).

## Verification

- `pytest tests/ -q` on Python 3.13.15: **62 passed, 1 skipped**.
- `ruff check agents_debate/` and `black --check agents_debate/ gui/`: clean.
- Fresh venv `pip install -r requirements.txt` → package + extras import,
  `FASTAPI_AVAILABLE: True`.
- Fresh venv `pip install dist/*.whl[server]` → all CI imports pass incl.
  the FASTAPI assertion; `agents-debate --help` runs.
- `scripts/scan_secrets.py`: green.

## What was not done

- **mypy stays out of CI** (new issue I-025): 120 errors in 24 files at the
  3.13 target; adding the job now would keep main red. The config stays as
  documented intent.
- The 418 wider-ruff findings deferred (style modernization, separate commit).
- CI green on GitHub itself lands with the push (local equivalents above).

Related: [[apps/agents_debate/docs/plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps|close-review-gaps plan]], [[apps/agents_debate/docs/changelogs/2026-10-05-close-review-gaps-plan|plan changelog]], [[apps/agents_debate/docs/changelogs/2026-09-26-python-3.13|Python 3.13 changelog]], [[apps/agents_debate/docs/changelogs/2026-10-05-m2-records-truth|M2 changelog]]

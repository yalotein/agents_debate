# 2026-10-05 · M2 records and doc truth

## What was done (close-review-gaps M2; register H-13, H-16, M-04, M-16, M-20, M-29, M-36, M-37, L-03 comment, L-05, L-09, L-15, L-17, L-18, L-19)

- **CHANGELOG and release notes made truthful** with dated corrections:
  Docker struck from 0.1.0 "Added" (GUI shell only, I-015), the "cross-debate
  recall available via API/CLI" limitation struck (write-only in v0.1), the
  agents_memory prerequisite and the regex-only nature of citation checking
  stated, and the after-the-fact `v0.1.0` tagging noted. Root CHANGELOG now
  cross-references `docs/changelogs/` (release history vs dated entries).
  `docs/release_notes_v0.1.0.md` corrected to match.
- **One example tree:** `agents_debate/examples/` folded into root
  `examples/`; the 18 live-API probes renamed `test_*.py` → `demo_*.py`
  (plus `check_feishu_api.py`); `examples/README.md` regenerated and now
  states these are live probes, not pytest tests.
- **Doc paths fixed:** LONGPOLL_STATUS.md and FEISHU_PERMISSIONS.md now point
  at files that exist (including the doubled path at old line 43);
  `docs/api.md` dropped the nonexistent `quick_start.py "Topic"` argv claim;
  README_zh gained the missing `## 🎁 你将获得` section header (dead anchor);
  ENVIRONMENT.md's stale personal version note replaced with the
  pyproject-extras story; HOW_TO_DEBATE.md runs without the dead conda env
  and no longer says personas ignore stances.
- **Deployment identifier purged:** the private gateway hostname removed from
  `.env.example`, both `utils/llm.py` defaults (MiniMax now requires an
  explicit `MINIMAX_BASE_URL` and raises a clear error without one), and the
  2026-09-04 review record (redacted to `<private-gateway-host>`). The tree
  carries no trace; git history retains it as recorded in I-001.
- **Scanner grew the rule that would have caught it:** URL/endpoint-valued
  settings are checked against a host allowlist (vendor endpoints, localhost,
  `.example`/`.local`/`.test` placeholders pass); self-test fixtures cover a
  caught gateway host and three legitimate endpoints; the scanner's own
  fixture file joins the skip list.
- **CI gains a dependency audit:** a non-blocking `pip-audit` job
  (`continue-on-error` — visible first control, not yet a gate).
- **Memory enablement made honest:** README and README_zh state the sibling
  package prerequisite; `MemoryClient` now prints a loud warning and disables
  itself when `AGENTS_MEMORY_DSN` is set but agents_memory is not importable
  (verified live); the README Deployment section records the M-05 decision —
  the wheel ships engine + server, the GUI runs from a checkout.
- **I-014 updated** to name all five over-500-line files with a split-first
  recommendation (longpoll client).

## Verification

- `pytest tests/ -q`: 62 passed, 1 skipped; ruff + black clean;
  `scripts/scan_secrets.py --self-test` and scan green (hostname rule live).
- Every example path referenced by LONGPOLL_STATUS.md / FEISHU_PERMISSIONS.md
  / docs/api.md exists.
- `git grep` for the gateway hostname: zero tracked hits.

## What was not done

- The 418 wider-ruff findings and the mypy cleanup remain deferred (style
  pass / I-025). The tag itself remains M0.4 (Frank), now unblocked by these
  release-note corrections.

Related: [[apps/agents_debate/docs/plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps|close-review-gaps plan]], [[apps/agents_debate/docs/changelogs/2026-10-05-m1-perimeter|M1 changelog]], [[apps/agents_debate/docs/changelogs/2026-10-05-m3-trust-fixes|M3 changelog]]

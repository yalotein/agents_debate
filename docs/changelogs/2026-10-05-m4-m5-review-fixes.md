# 2026-10-05 · M4/M5 review fixes

## What was done (independent review of the M4/M5 milestone commits; all 9 findings)

One commit addressing every gap the independent review confirmed after
`a034234`. Suite 197 → 212 passed (1 skipped unchanged).

- **Speech tag contract (plan M5.4, the missing half)** — new
  `agents_debate/utils/speech_compliance.py`: `speech_tag_compliance`
  checks each delivered speech for the prompt contract's
  `(R{round} | evidence: ...)` / `(R{round} | general observation)` tags.
  Both agent speech paths (normal + @mention reply) attach
  non-compliance metadata to the message; the GUI shows a
  ⚠️ missing-tags badge on the live bubble and the archived transcript;
  exports now carry message `metadata`
  (`tests/test_contract_validator.py`, red first).
- **Abort-path export tagged `aborted` (M4.4)** — `export_to_json` gained
  `aborted=`: the crash-path export writes `metadata.status="aborted"`
  and a `_aborted` filename suffix, so a partial transcript cannot be
  mistaken for a completed debate's archive; normal exports say
  `completed` (`tests/test_stop_and_abort.py`, red first).
- **Research-reports print gated to the legacy path (M5.4, L-16)** —
  `orchestrator.setup()` announces "agents will research before speaking"
  only where `enable_research` changes behavior (legacy LLM agents); the
  provider path stays silent (`tests/test_user_path_polish.py`, red
  first).
- **Citation probes made concurrently bounded (M5.2)** — the checker's
  uncached URLs probe through a small thread pool (≤ 4) instead of one by
  one, so a multi-citation speech pays one probe latency, not the sum;
  budget, cache and result order unchanged. The M5 changelog's "async"
  wording is corrected with it (`tests/test_citation_check.py`, red
  first).
- **Control-route scope note (M4.3, M-31)** — `/api/control/stop` (and
  pointers on pause/resume) now document that control routes act only on
  the gateway co-hosted in the same process; `docs/api.md` gained a
  Control webhook section saying the same plus the token guard.
- **README timing text (M5.4)** — the quick start states the realistic
  expectation the GUI already shows: 1–5 min per speech, 15–60 min per
  debate, and where the archive lands.
- **Changelog truthfulness (M4)** — the reaper bullet no longer claims
  `webhook_server` installs reapers (only `cli.py` and the GUI do); the
  `control_resume` bullet no longer claims rejection (an empty POST
  resumes by design; the guard prevents a 500 and caps the message).
- **Legacy `DebateConfig` provider fields (M4.8 deferral restated)** —
  retirement moved from the closed M5.4 milestone to a written deferral:
  [issue I-026](../issues/2026-10-05-legacy-debateconfig-provider-fields.md)
  (fields have live readers: flow-control LLM fallback + examples).

## Verification

`pytest tests/ -q` → 212 passed, 1 skipped; `ruff check agents_debate/`
clean; `black --check agents_debate/ gui/ tests/` clean;
`python3 scripts/scan_secrets.py --self-test` and the scan itself green.

Related: [[apps/agents_debate/docs/changelogs/2026-10-05-m4-hardening|M4 changelog]], [[apps/agents_debate/docs/changelogs/2026-10-05-m5-features|M5 changelog]], [[apps/agents_debate/docs/plans/2026-10-05-close-review-gaps/2026-10-05-close-review-gaps|close-review-gaps plan]], [[apps/agents_debate/docs/issues/2026-10-05-legacy-debateconfig-provider-fields|legacy DebateConfig fields issue]]

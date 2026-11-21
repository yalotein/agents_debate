# tests

Run everything with `pytest -q -p no:cacheprovider tests` (also the first step of
`scripts/gate_local.sh`). The suite is hermetic: fake `claude`/`codex` scripts and
local HTTP servers stand in for the real CLIs and the web, and no test needs a
model key. This is an index by folder and purpose; read a file's docstring for
what it pins.

| Where | What it covers |
| --- | --- |
| `tests/test_*.py` (top level) | One file per area. Names say the area: engine and graph (`test_graph`, `test_termination_*`, `test_supporter_order`), CLI agents and child processes (`test_claude_*`, `test_codex_*`, `test_cli_process`, `test_provider_*`, `test_seat_provider`), the command line (`test_cli_*`, `test_h*`), Feishu (`test_feishu_*`, `test_longpoll_*`), the webhook server (`test_webhook_*`), the GUI (`test_gui_*`, `test_streamlit_entrypoint`), memory (`test_memory_*`), languages (`test_i18n`, `test_locale_catalog`, `test_text_tokens`), secrets and privacy (`test_secret_*`, `test_secrets_pattern`, `test_log_privacy`, `test_public_docs_privacy`, `test_no_model_api_surface`), packaging and deployment contracts (`test_artifact_boundary`, `test_container_*`, `test_deployment_*`, `test_s1*`), examples and docs (`test_*example*`, `test_api_docs`, `test_readme_*`) |
| [`citations/`](citations/) | Citation checks: URL building and the link guard, the bounded existence fetch, and where checked citations land (agent node, debate, archive, GUI badge) |
| [`store/`](store/) | The tenant store: the context cannot be forged (`test_context_forgery.py`), the catalogue proves RLS binds the runtime roles (`test_rls_catalog.py`), the run tables' once-keys and the `tenant.denied` definer (`test_run_tables.py`), provision and migrate re-run cleanly (tier 2); the migration files and one-shot settings (tier 1) |
| [`service/`](service/) | Identity: credential and cookie rules, the pass-through allow list (tier 1); bearer to principal and its cache, AM errors kept, pinned keys, and a removed member refused on the next request with no restart (`test_membership_live.py`, tier 2). The `CAPS` registry refuses a missing face without a reason (`test_registry.py`); the debate capabilities on real services, members and non-members, host rules, idempotent create, and the same rows from CLI, HTTP and MCP (`test_debates_live.py`, tier 2) |
| [`protocol/`](protocol/) | The debate protocol seats; today the judge: its sandbox, its fixed `synthesis` shape and each outcome |
| `test_http_rules.py`, `test_error_envelope.py`, `test_cli_tree.py`, `test_cli_golden.py` | The three generated faces: every `/ad/v1` route is a capability or transport, the 1 MiB cap, the error envelope in both languages (also over MCP), the CLI tree's exits and `legacy`; the CLI's words against [`golden/`](golden/) in English and Chinese (tier 2; rewrite only with `AD_WRITE_GOLDEN=1`) |
| `test_face_parity.py`, `test_face_behaviour.py` | Face parity: the real OpenAPI document, MCP tool list and CLI parser against `CAPS`, and the whole table against [`golden/faces.json`](golden/faces.json) (prints `face parity: <n> capabilities, 0 missing`; rewrite only with `AD_WRITE_GOLDEN=1` and say why); the shared error codes against agents_memory's own catalogue (tier 2); one scenario through HTTP, the CLI and MCP on real services: share, refuse a non-member, host rules, the same rows, a removed member refused (tier 2) |
| [`test_file_sizes.py`](test_file_sizes.py) | House rule: no own source file over 500 lines; the shrinking exemption list |
| [`test_gate_local.py`](test_gate_local.py) | The local gate keeps every step CI ran and the pre-push hook runs it |
| [`tier2.py`](tier2.py), [`test_tier2_stack.py`](test_tier2_stack.py) | Gate tier 2 (`scripts/gate_local.sh --tier 2`): tests marked `tier2` need a real Postgres and agents_memory platform and print `SKIPPED: AGENTS_MEMORY_TEST_QA_DSN` elsewhere; a test DSN must be loopback with `qa` or `test` in the database name |
| [`conftest.py`](conftest.py) | Autouse fixtures that keep tests apart: archive dir, Feishu group, message gateway, readiness cache |
| [`i18n_allow.txt`](i18n_allow.txt) | Source lines allowed to hold Han characters outside the locale files |
| [`acceptance/`](acceptance/README.md) | Not run by pytest. `fixtures/` (fake CLIs, sample archives) used by tests and probes; `scripts/` opt-in live, browser and lifecycle probes, such as `claude_debater_read_canary.py --confirm-live` (must print REFUSED); `specs/` the acceptance requirements |

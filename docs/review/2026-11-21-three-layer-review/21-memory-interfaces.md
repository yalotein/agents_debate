# 21 · Memory interfaces

**Lens:** CLI, HTTP, MCP and Workbench parity in agents_memory
**Score:** **6.3 / 10**
**Bottom line:** The 26 data tools are truly the same on MCP, the am CLI, HTTP RPC and the Skill, because one registry generates all four. Parity stops there. The Workbench, the control plane and A2A are wired by hand and no test pins them. Errors come in four shapes through two channels, lists page in three different ways, the parity test cannot fail when a tool's arguments change, and the agent-to-agent calls exist only as three HTTP routes that no agent surface can reach.

Trees: `AD/` = agents_debate @ `f6d2a8d` (PR #2 head). `AM/` = agents_memory @ `5677bdf` (v0.3.1). A separate skeptic re-checked every High and Critical finding below; its verdicts are in the table at the end and marked **[Correction]** where the severity changed.

---

## Memory interfaces: MCP, CLI, HTTP, Workbench, Skill

Role `memory-interfaces`. Repo agents_memory at `5677bdf` (`git describe` says 30 commits after tag v0.3.1). **Score 6.3 / 10.**

### Scope read
`extensions/memory/{server,server_auth,server_tools_*,verbs,envelope,errors,error_catalog,idempotency,web_api}.py`, `cli/*.py`, `web/api.js`, `web/screens/*.js`, `extensions/platform/{app,app_routes_*,mcp_http,a2a_web}.py`, the Skill folder, both parity docs, the interface contract and three test files. I ran `am --help` for every group, four in-process probes and the parity tests (15 passed, 15 skipped without a database). The repo stayed clean.

### What is good
- One verb registry (`verbs.py:47`) builds the CLI tree, the Skill verbs and the RPC route. The 26 data tools cannot drift between them.
- One error catalog (`error_catalog.py:14`) holds the code, HTTP status, exit code and EN/ZH text. I saw exit codes 2, 3, 4 and Chinese output.
- One guard (`server_auth.py:236`) resolves identity and workspace for every tool. Keys never travel as arguments.
- The control-plane HTTP API is clean REST with a declared credential type per route (`app_routes_teams.py:143`).

### Parity matrix (built from code)
| Capability | MCP | CLI | HTTP | Workbench | Skill |
|---|---|---|---|---|---|
| Start investigation; record finding, ruled-out, source | Y | Y | RPC | - | Y |
| List and recall investigations; list ruled-out | Y | Y | RPC | Y (first 20, read only) | Y |
| Get provenance; redact quote | Y | Y | RPC | - | Y |
| Remember, recall, forget notes | Y | Y | RPC | Y | Y |
| List memory threads; search memory by meaning | Y | Y | RPC | - | Y |
| Upload, parse, search documents | Y | Y | RPC | - (RAGFlow UI) | Y |
| List documents; annotations add, list, delete | Y | Y | RPC | Y | Y |
| List workspaces | Y | Y | RPC and `GET /workspaces` | Y | Y |
| Prompt templates | Y | Y | RPC | - | Y |
| Datasets | - | Y | REST | Y | - |
| Sign in, keys | - | Y | REST | Y | - |
| Teams, members, retention | - | Y (api profile) | REST | Y | - |
| Invites | - | Y | REST | - | - |
| Agent message | - | - | REST | - | - |
| A2A peers, skills, calls | - | - | REST | - | - |
| Operator: users, links, index stats | - | local only | - | - | - |

### Where the docs and the code disagree
1. `tool-surface-parity.md:68` says index stats are 'HTTP and CLI only'. There is no HTTP route.
2. `tool-surface-parity.md:99-113` says one dataset per workspace. The code has dataset create, rename and delete, up to 20.
3. `tool-surface-parity.md:78` asks for 'A representation on Workbench, MCP, and Skill'. The table has no Workbench column; the Workbench calls 10 of 26 tools.
4. The control-plane table omits datasets, `GET /tools`, `GET /workspaces`, `am workspaces use`, `am mcp serve`, `am accounts link`.
5. `a2a_web.py:1` says A2A is 'exposed to the Workbench UI'. No Workbench file calls it.
6. Contract section 5: `investigations.list` has 'limit 20, offset' (code: none); `prompts update` is partial (code: both required); `prompts create` has `--prompt-file` (code: no); the UI has 'Search memory' (code: substring only).
7. Contract section 6: '`Idempotency-Key` is honoured on POST creates'. Only two routes read it.
8. `mcp_http.py:7` says a credential argument is 'stripped ... with a warning'. The server rejects it.

### Findings (worst first)
- **MIFC-01 High.** A2A lives on one surface. `a2a_web.py:1` 'A2A calls exposed to the Workbench UI', yet zero `a2a` hits in the web JS, `verbs.py` or `cli/`. An agent on MCP cannot find or call a peer.
- **MIFC-02 High.** Four validation shapes, two channels. `web_api.py:111` `details={"tool": name}`; the hint says 'See details.fields'. Executed: `limit=999` returns `isError: false` with an envelope; `limit='abc'` returns `isError: true` with raw pydantic text.
- **MIFC-03 High.** The parity test compares a thing with itself. `test_surface_parity.py:64`. Executed: I changed `remember` to `(text, surprise)` in memory and all five tests passed, while `memory.js:23` would break.
- **MIFC-04 Medium.** `am mcp serve` ignores the saved login key (`cli/__init__.py:56`), but `SKILL.md:16` and the 401 hint say 'or run am auth login'. Executed.
- **MIFC-05 Medium.** Three paging styles; four list tools have none. `memory.js:87` '// list_investigations takes no limit; the newest 20 are shown.'
- **MIFC-06 Medium.** `remember` has no `idempotency_key` (`server_tools_memory.py:47`), though `repo_memories.py:61` accepts one. A retry stores the note twice.
- **MIFC-07 Medium.** `search_memory` hits carry `event_id`; `forget` needs `memory_id`. `memory.js:47` '...carry no memory_id to delete by'.
- **MIFC-08 Medium.** The local profile differs: 15 control commands missing, and `teams list` returns every team with other fields (`cli/local.py:173`).
- **MIFC-09 Medium.** 0 of 110 arguments have a description; CLI help is the agent prompt (`cli/tree.py:86`). `am memory forget --help` says only 'Soft: content redacted, audit row kept.'
- **MIFC-10 Medium.** Two env names for the workspace: `AM_WORKSPACE` (`cli/auth.py:186`) and `AGENTS_MEMORY_WORKSPACE_ID` (`memory_client.py:42`). A note can land in the wrong workspace.
- **MIFC-11 Low.** Human output drops `next_cursor` and the chosen thread (`cli/printers.py:73`). Executed.
- **MIFC-12 Low.** `prompts update` needs both fields (`server_tools_workspaces.py:121`); the contract says partial.

Smaller notes, not filed: OpenAPI `info.version` is `0.1.0` while the package is 0.3.1 (`app.py:229`); `Location` headers point at paths with no GET (`GET /am/v1/keys/x` gives 405); an unreachable platform is reported as 'The memory store is unavailable' (`cli/remote.py:50`).

### Lead verification
| Lead | Result |
|---|---|
| M4 | Confirmed: 26 tools, 110 arguments. Refined: the parity test is self-referential (MIFC-03). |
| M6 | Refined: A2A is HTTP only; the Workbench never calls it. |
| M3 | Partly: the `server_tools_*` files follow tool families, but prompt templates sit in the workspaces file. |
| D2, M5 | Confirmed from this side: the debate layer uses none of the five surfaces. |
| D8 | Refined: the list is sorted, `ORDER BY i.last_activity DESC` (`repo_reads.py:168`), so 'first 20' means the 20 most recent. There is still no limit argument. |
| D10 | INTE-01 and INTE-03 are closed. INTE-08 is still partly true (MIFC-02). INTE-02 is partly true (MIFC-03). |
| M2 | Not checked (outside this role). |
| `/_internal/*` routes | Open without auth (executed, 200), but documented as intended in `orchestrator.md:130`. Not refiled. |

### Recommendations
1. Return one validation shape, `details.fields[]`, everywhere.
2. Make `am mcp serve` use the saved login key.
3. Add real parity checks for the Workbench and the control plane.
4. Add `limit` and `offset` to `list_investigations`.
5. Add `idempotency_key` to `remember` and the other creates.
6. Describe every argument once, in the tool signature.
7. Decide on A2A; if it stays, add peer verbs to the registry.
8. Rewrite the hand-written parts of `tool-surface-parity.md` from code.

### What this role would do first
Catch schema errors inside `AmFastMCP.call_tool` and return the catalog envelope with `details.fields[]`. It is about 20 lines, breaks nothing, and gives every surface one error shape.

**The one contract change worth a breaking release:** every failed tool call sets `isError: true` on MCP and carries the same catalog envelope, with `details.fields[]` for every validation error. Today a failure can look like a success to an MCP host, and the Skill client has to guess. One failure channel is the change that every agent client would feel.

## Target design proposed by this role

| Proposal | Today | Target | Smallest path |
| --- | --- | --- | --- |
| One failure contract on every surface | Domain errors come back as a normal MCP result with an error key and isError false. Schema errors come back as isError true with raw pydantic text. HTTP turns schema errors into details {tool}. Three other detail shapes exist: {field}, {field, reason} and {fields: [...]}. | Every failed call returns the catalog envelope {error: {code, message, message_zh, request_id, details}}. Every VALIDATION_ERROR has details.fields = [{field, reason}]. On MCP a failed call also sets isError true and carries the envelope as structured content. request_id is filled on every surface, not only HTTP. | Step 1, not breaking: catch ToolError in AmFastMCP.call_tool and build details.fields from the pydantic error list; switch the three {field} raise sites to invalid_field(); delete the ToolError branch in web_api.py. Step 2, breaking, one release later: return a CallToolResult with isError true from the guard, after checking that the pinned mcp package lets a tool return isError together with structuredContent. Update memory_client._check_result to read isError. |
| One list contract: limit and cursor in, next_cursor out | list_documents uses offset and limit. recall_memory and list_annotations use limit only. list_investigations, list_ruled_out, list_memory_threads and list_prompt_templates return everything. HTTP control lists use limit, cursor and next_cursor, but the invites lists have no paging. The Workbench asks for limit=200 or cuts at 20 and never follows a cursor. | Every list tool and list route takes limit (data plane default 20, control plane default 50, maximum 200) and an opaque cursor, and returns next_cursor. The CLI prints next_cursor in human mode. The Workbench shows a 'more' button when next_cursor is set. | Reuse the Page helper in extensions/platform/app.py:119-143 by moving it to extensions/memory so tools can import it. Add limit and cursor to list_investigations first (the Workbench and agents_debate both need it), then list_ruled_out, list_memory_threads, list_prompt_templates and the two invites routes. Keep offset on list_documents as an alias for one release. |
| Exchange verbs on the agent surfaces | A2A is three HTTP routes in extensions/platform/a2a_web.py (GET /a2a/peers, GET /a2a/peers/{peer_id}/skills, POST /a2a/peers/{peer_id}/calls). No MCP tool, CLI command, Skill verb or Workbench screen reaches them. | Three registry rows: peers.list as MCP list_peers and am peers list; peers.skills as list_peer_skills and am peers skills <peer-id>; peers.call as call_peer and am peers call <peer-id> <action> --params JSON. The same allowlist, the same PEER_* error codes, and the tool text says that peer replies are untrusted data. | Add one tool family module that wraps the existing _load_peers, _peer_for_principal and peer_call functions, register it only in the HTTP server factories (mcp_http._default_server and the web_api factory) where peers are configured, and add the three VERBS rows. The CLI tree, RPC routes, Skill verbs and parity table are then generated. |
| The debate layer uses the front door, not the database | agents_debate/utils/memory.py imports MemoryRepo in process and connects with AGENTS_MEMORY_DSN. It skips key auth, workspace checks, the error envelope and every surface reviewed here. AGENTS_MEMORY_API_KEY is read there and not used. | agents_debate calls five tools through POST /am/v1/tools/{mcp} (or remote MCP at /am/v1/mcp/) with a pinned team key: start_investigation, record_finding, record_claim_provenance, recall_investigation and list_investigations with a limit. A debate then lands in a team workspace that the Workbench and other agents can read. | First ship MIFC-05 (limit on list_investigations) and confirm idempotency_key on the three write tools, which exist today. Then replace the five repo calls in agents_debate/utils/memory.py with a small httpx client that sends the same arguments and reads the same envelope. Keep the DSN path behind a flag for one release. |
| Arguments and help written once, at the source | Tool descriptions are good agent prompts under 80 words, but 0 of 110 arguments carry a description. The CLI uses the first sentence of the agent prompt as human help. | Each tool parameter is Annotated with a Field description (format, allowed values, default meaning). Each Verb row has a short human summary. MCP tools/list, GET /am/v1/tools, am --help and the Skill client all show the same text. | Add a summary field to the Verb dataclass and use it in tree._add_leaf instead of _tool_help(). Add Field descriptions to the 20 non-obvious arguments first: since, until, tags, locator, detail, source_metadata, budget_chars, top_k, min_score, document_ids, dataset_id, visibility, content_base64. ArgSpec.description already flows to argparse. |
| A parity gate that reads the real artefacts | tests/test_surface_parity.py compares the generated CLI and RPC catalog with the schema they were generated from. The Workbench column is one test that checks two strings are absent. Control-plane parity between cli/remote.py ROUTES, cli/local.py CONTROL and the HTTP routes is untested. | One test file with four checks: every Workbench callTool name and argument key exists in the live schema; every CLI control route exists in the OpenAPI document with the same method; every control verb has both an api and a local handler or is on a short explicit local-only or api-only list; the 26 input schemas match a golden JSON file. | Write the regex check over web/screens/*.js first (it guards the only hand-written data-plane client). Add the OpenAPI check next using remote.ROUTES with dummy arguments. Add the golden file last and regenerate it with an env flag, the same way AM_WRITE_PARITY_DOC works today. |

## Keys this role needs (names only)

- `AGENTS_MEMORY_TEST_QA_DSN`: The database-backed tests, including the 15 skipped here in tests/test_api_v1.py and the store-level checks for pagination and idempotency.
- `AGENTS_MEMORY_DSN`: The local CLI profile, am mcp serve over stdio, and the platform's /am/v1 routes.
- `AGENTS_MEMORY_MIGRATE_DSN`: Local operator commands: am --profile local teams list, am admin users and am accounts link.
- `AGENTS_MEMORY_API_KEY`: The api CLI profile, remote MCP at /am/v1/mcp/, the HTTP RPC routes and the Skill client.
- `AGENTS_MEMORY_ORCHESTRATOR_URL`: Points the CLI at a running platform (not a secret; default is the local port).
- `RAGFLOW_API_KEY`: Document, annotation and search tools without the degraded RAGFLOW_UNCONFIGURED warning.
- `A2A_WEB_PEERS_JSON`: The peer allowlist needed to test the three A2A routes and any new peer tools.

## Skeptic verdicts

| ID | Verdict | Reason |
| --- | --- | --- |
| MIFC-01 | **[Correction]** High → Medium | The facts hold. a2a_web.py:292, :302 and :330 are the only entry points, and a grep for a2a/peers across extensions/memory/web, verbs.py and cli/ returns nothing. The docstring at line 1 still says 'exposed to the Workbench UI', which is stale. But this is a recorded owner decision, not wrong behaviour on a documented path. tool-surface-parity.md:55 heads the table with 'INTENTIONAL ... served only over the /am/v1 HTTP API and the am CLI, never as MCP tools or Skill verbs'. The rescue contract (docs/plans/2026-11-19-release-rescue/interface-contract.md:196) lists a2a.peers as HTTP-only 'orchestrator-to-orchestrator', and :226 and :247 deliberately delete the A2A screens. The README states the purpose as 'a shared, self-hosted knowledge base and memory for teams and their AI agents', so A2A is not a core promise of this repo. The relay is also off unless the operator sets A2A_WEB_PEERS_JSON (a2a_web.py:79). The failure scenario overstates: the relay is built for a signed-in person, and multi-agent-a2a.md says agents call each other directly over POST /a2a/call, although that client only exists in the test demo agent. What remains is a scope question for the owner plus one stale docstring, which is design debt. |
| MIFC-02 | CONFIRMED | Reproduced in process on the real server and router (no database, no network). Over HTTP, POST /am/v1/tools/recall_memory returned 400 VALIDATION_ERROR with details {"tool": "recall_memory"} for limit='abc', {"field": "limit"} for limit=999, and {"field": "api_key", "reason": "unknown_argument"} for an unknown argument. search_documents top_k=99 returned {"fields": [{"field": "top_k", "reason": "out_of_range"}]}. Through the low-level MCP CallToolRequest handler, limit=999 came back isError=False with an error envelope, while limit='abc' and record_finding {} came back isError=True with raw pydantic text and no envelope. That raw text contains input_value='abc', so the rejected value is echoed. This breaks the repo's own contract: interface-contract.md:355 says HTTP, MCP, CLI and Skill all use the same envelope, and :366 says 'VALIDATION_ERROR details carry fields: [{field, reason, allowed?}] and never echo values'. The Skill client claim also holds: memory_client.py:76 wraps unparseable text as {"_raw_text": text}, _check_result (:80-87) only raises when an 'error' key is present, and nothing in the Skill reads isError, so that failure prints as a success. The singular details.field shape is used at 56 non-test sites against 25 uses of invalid_field(), so the catalog hint (error_catalog.py:17, printed by cli/printers.py:99) is wrong for most validation errors. No guard elsewhere fixes this; tests/test_memory_web_api.py:101 pins the singular shape. One small correction: the HTTP body carries no hint field; the hint is shown by the CLI only. High stands as wrong behaviour on the documented path. |
| MIFC-03 | **[Correction]** High → Medium | The narrow claim reproduced: with remember swapped in memory for a tool taking only (text, surprise), tests/test_surface_parity.py still passed (6 passed; the file has six tests, not five). Line 64 is self-comparing, because the catalog (web_api.py list_tools) and arg_specs (verbs.py:130) both read the live schema, and the CLI flags in tree.py:148 are generated from arg_specs too. But the failure scenario's 'nothing catches it' is false. Running the whole no-database fast suite with the same swap gave 4 failed, 1027 passed: test_memory_skill.py::test_skill_md_budget_and_generated_table (a committed golden table of every tool's argument names, required marks and enums in SKILL.md), test_server_schema.py::test_enums (KeyError: 'kind'), test_cli.py::test_kind_choices_and_version and test_server_membership_gate.py::test_workspace_aware_set_is_tool_order_minus_discovery. So a rename of remember.kind turns the gate red; the golden the fix asks for mostly exists already. Two real gaps remain. First, a second run that changed the recall_memory limit default from 20 to 50 passed everything (1031 passed), so schema defaults are not pinned. Second, nothing in scripts/gate_local.sh ties the Workbench's callTool keys (web/screens/memory.js:23) to the schemas: js_check at gate_local.sh:127-136 is a syntax check, and the Playwright suite in tests/ui only runs with AM_UI_E2E=1 against a live stack. The doc sentence 'pinned by tests/test_surface_parity.py' overclaims for defaults and error semantics. Note that tool-surface-parity.md names MCP, Skill, CLI and HTTP as the parity surfaces, not the Workbench. This is a weak test and a doc overclaim inside a gate that does catch argument drift, so it is design debt and not a test that lies about a broken product. |

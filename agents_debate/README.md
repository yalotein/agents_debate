# agents_debate

Python package for the debate engine, the capability layer and its three faces (HTTP, CLI, MCP).

| Path | What it is |
| --- | --- |
| [agents/](agents/) | Folder |
| [citations/](citations/) | Folder |
| [core/](core/) | Folder |
| [engine/](engine/) | Folder |
| [migrations/](migrations/) | SQL migrations of schema `agents_debate` (the tenant store) and their rollback twins |
| [net/](net/) | `egress.py`: the one egress guard for addresses nobody vetted (A2A agents, cited links): one lookup, the socket pinned to that address, non-public ranges refused, no redirects |
| [prompts/](prompts/) | Folder |
| [protocol/](protocol/) | The discussion protocol v2 read by code: the speech footer (`footer.py`) and the claim ledger with its answer obligations and blind spots (`ledger.py`) |
| [providers/](providers/) | Folder |
| [utils/](utils/) | Folder |
| [__init__.py](__init__.py) | File |
| [__main__.py](__main__.py) | File |
| [provision.py](provision.py) | `agents-debate provision`: debate roles, limits, schema, the grants on the membership lookup |
| [migrate.py](migrate.py) | `agents-debate migrate`: applies `migrations/*.sql` as `ad_migrate` |
| [import_archive.py](import_archive.py) | `agents-debate import-archive PATH`: old `outputs/debate_*.json` archives become ended debates in a workspace, once per archive |
| [identity.py](identity.py) | Who is calling: an agents_memory bearer to a principal through `GET /am/v1/me` (cached 30 s, refusals 5 s); the pinned-key workspace rule |
| [web_session.py](web_session.py) | The browser cookie `ad_session` and the allow-listed pass-through of the 20 identity capabilities to agents_memory |
| [memory.py](memory.py) | The memory front door: the seven agents_memory tools of `MEMORY_CONTRACT` over `POST /am/v1/tools/{name}` with the caller's own bearer, after a version handshake (cached 10 minutes); no DSN, no agents_memory import |
| [errors.py](errors.py) | The one error catalogue: code, HTTP status and exit code; both texts live in `locales/`; errors from agents_memory pass through unchanged |
| [service/](service/) | One function per capability and the `CAPS` registry (`registry.py`, with capability types and the 20 identity pass-throughs in `registry_identity.py`); `context.py` resolves the caller and opens the gated transaction; `events.py` reads a debate's events; `control.py` is start, pause, resume and stop as compare-and-set; `recall.py` is recall at start (related earlier debates through the memory front door, with the host's bearer, labelled for the opening instruction); `interventions.py` queues what people in the room say; `agents.py` registers connected agents and issues their seat tokens; `turns.py` is the pull-seat side of a turn (`turns.next`, `turns.submit`, `turns.decline`) and `seats.assign`; `bridges.py` holds the owner's bindings of chat senders to accounts and lets a bridge speak for a bound sender (`X-AD-Sender`); `results.py` computes the result document from the stored ledger, seats and speeches when a debate ends, and reads it back (`result.get`); `live.py` is what one API process shares between live readers (the `LISTEN ad_events` wake-ups, presence, reader counts, per-credential rates) |
| [faces/](faces/) | The HTTP routes (`http.py`, `agents-debate serve`), the CLI tree (`cli.py`, with client/credentials in `cli_client.py` and output formatting in `cli_format.py`, the `agents-debate` command) and the MCP tools (`mcp.py`), all generated from `CAPS`; `stream.py` serves `events.list` as server-sent events; `compose.py` and `export.py` are the compositions `run`, `seat`, `debates watch` and `debates export`; `term.py` makes other people's text safe for a terminal |
| [bridges/](bridges/) | `agents-debate bridge feishu` (decision D2): an ordinary client of the debate API with its own member key; `feishu.py` is the one inbound gate (signature, token, 300 s freshness, replay, chat, human sender, text, 2,000 characters) and posts of plain text in pieces with stable ids; `relay.py` follows the event stream with `Last-Event-ID`, posts speeches and the result, and passes messages and `/pause`, `/resume`, `/stop` on for their bound sender |
| [runner/](runner/) | `agents-debate runner`: the read canary, the claim loop (`__init__.py`), the store as `ad_runner` with the lease and the fenced `seq` (`store.py`), and one held debate from claim to end, pause, stop or time limit, handing waiting interventions to each speaker at its turn boundary (`drive.py`); what it builds from the stored seats and how a connected or human seat's turn is offered and waited on (`seats.py`); the claim ledger's rows and events, written in the speech's accept transaction (`ledger.py`) |
| [db.py](db.py) | The API's `ad_app` connection (`AD_DSN`) and the transaction that starts with the workspace gate |

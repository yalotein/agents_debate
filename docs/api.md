# API Reference

Programmatic interfaces to agents_debate. For architecture background see [architecture.md](architecture.md).

## Python API

### DebateOrchestrator

```python
from agents_debate import AgentConfig, DebateConfig, DebateOrchestrator, TerminationConfig

config = DebateConfig(
    topic="Should remote work become the default?",
    agents=[
        AgentConfig(name="Pro", stance="support", role="Productivity researcher"),
        AgentConfig(name="Con", stance="oppose", role="Culture strategist"),
    ],
    termination=TerminationConfig(max_rounds=3),
    provider_config={"model": "sonnet", "timeout": 300, "web_search": True},
)

orchestrator = DebateOrchestrator(provider_type="claude_code")
orchestrator.setup(config)
result = orchestrator.run_debate()

if result["success"]:
    print(result["conclusion"])          # judge's final conclusion
    print(result["state"]["termination_status"])  # termination reason and round overlap
    # result["state"]["messages"] is the transcript; nothing is written to disk
```

#### Return and error contracts

`run_debate()` and `quick_debate()` return a dictionary with `success` and
`status`. `status` is one of `completed`, `aborted` (a speech failed), `stopped`
(a human stop), `failed` (the run crashed) or `refused`; `success` is `True` only
for `completed`. A run that reached the end of the graph (`completed`, `aborted`,
or `stopped` mid-run) also contains `state`, `conclusion`, `synthesis`, `summary`,
and `memory` (`ok`, `partial` or `off`). `synthesis` is the judge's
verdict in a fixed shape: `method` (`judge_seat` or `none`), `text`,
`recommendation`, `confidence`, `decisive_claims`, `decided` and `reason`.
`decided` is `True` only when the judge seat (the debate's own CLI, web search
off) wrote a verdict whose JSON footer parsed. Otherwise `reason` says why:
`JUDGE_FOOTER` (text kept, footer unreadable), `JUDGE_FAILED` (two failed
calls), `JUDGE_ABSENT`, `NO_SPEECHES` or `STOPPED`; `conclusion` then starts
with the fixed "no synthesis" line, never a template. Every other status carries a
sanitized `error`. `orchestrator.stop` is a `threading.Event`: set before the run,
it returns `"Stop requested"`; set during the run, it kills the CLI child of the
speech in flight (discarded), the rounds end and the judge writes no synthesis. A process-wide
concurrency refusal returns `"At most 2 debates may run concurrently in this
process"`. A `failed` run, and a stop that kills an in-flight speech and unwinds
the graph with an exception, carry the partial `state` read from the run's
checkpoint (`{}` when there is none). `run_debate()` writes no file: keep what
you need from the result. Debates that must outlive the process run on the
debate API and its runner (`agents-debate serve --with-runner`), which store them.
Raw provider exceptions are not returned; their
type and stack frames go to the `agents_debate` logger (the message text only
with `DEBATE_DEBUG=1`). Calling `run_debate()` before `setup()` raises
`RuntimeError`.

`provider_type` on `DebateOrchestrator` selects `claude_code` or `codex` (Codex is refused unless `AD_ENABLE_CODEX=1` is set) for the judge and for every seat whose `AgentConfig.provider` is unset; a seat's own `provider` and `model` override it. `setup()` probes readiness once per distinct CLI kind and raises before anything starts when one is not ready. `prebuilt_agents` count by the CLI their `provider` runs, so they get the judge and the probe too; scripted seats with no CLI provider get neither (`JUDGE_ABSENT`). `provider_config` belongs to `DebateConfig`; it forwards settings such as model, timeout, and web-search availability to each seat's CLI provider. A key only the other CLI takes is dropped for that seat, and the shared `model` reaches only seats on the debate's own `provider_type` (a seat of the other kind uses its own `model` or its CLI's default); any key other than `model`, `web_search` and `timeout` raises `ValueError` naming it, so a debate config can never choose a binary path, tools or permissions (those come only from the operator's process). Codex runs in a read-only sandbox and exposes web search when enabled. Search queries are sent to the selected provider's search service. `DebateOrchestrator` itself accepts runtime integrations and execution options.

Current public call signatures (arguments and defaults; annotations omitted):

```text
DebateOrchestrator(config=None, provider_type='claude_code')
DebateOrchestrator.setup(config, prebuilt_agents=None)
DebateOrchestrator.run_debate(config=None)
quick_debate(topic, agents=None, max_rounds=5, description=None, provider_type='claude_code', provider_config=None, language=None)
```

### Configuration models (`agents_debate.core.config`)

Every configuration model rejects unknown fields with a validation error.

| Model | Key fields |
|---|---|
| `DebateConfig` | `topic` (required; ≤2,000 chars), `description=None` (≤10,000 chars; shared human decision brief), `language=None` (`en`/`zh`; left out, it is settled when the config is built: `zh` if the topic holds a Chinese character, else `en`), `agents=[]`, `termination=TerminationConfig()`, `provider_config=None` (only `model`, `web_search`, `timeout`), `workspace=None`, `timeout=300` (30–600 seconds), `verbose=True` |
| `AgentConfig` | `name=''` (≤80 chars), `stance='neutral'` (`support`/`oppose`/`neutral`), `role=''` (≤3,000 chars; empty becomes the debate language's generic participant role), `system_prompt=None` (≤12,000 chars), `system_rules=None` (≤12,000 chars; per-agent fixed CLI rules), `provider=None` (`claude_code`/`codex`; None uses the debate's), `model=None` (≤200 chars; this seat's model) |
| `TerminationConfig` | `max_rounds=5` (1–20), `early_stop=True` (skip to the closing round once the claim ledger settles) |
| `WorkspaceConfig` | `background_docs=[]` (≤20 items; ≤40,000 chars each), `reference_links=[]` (≤50; ≤2,048 chars each), `initial_facts=[]` (≤50; ≤4,000 chars each) |

A debate runs `max_rounds` rounds unless a person stops it or every seat is muted, except that the debate skips to its closing round only when the claim ledger has settled: from round 3 on, every active debater's footers parsed in the last two rounds, each owns a claim, nothing was added in those rounds and no claim, attack or question is open (`early_stop`, default on; never on an empty ledger). Closing and the judge still run (decision B16; `status_reason` `early_stop`). Stages follow from the round count: round 1 is a blind opening (no seat sees another seat's speech or claims), round 2 is cross-examination when there are 4 rounds or more, the middle rounds are rebuttals and the last is the closing; the first speaker moves one seat each round. A footer that lacks what its stage asks for (a claim, a cross-question, an answer to each listed duty, `would_change_my_mind`; no new claim in closing) is a miss stored in `speech.accepted.ledger.misses`, never a failed speech. The word-overlap stop is gone. The adjacent-round vocabulary overlap is measured and reported, never acted on; it is a repetition/topic-overlap signal, not a measure of agreement. Chinese text counts as overlapping two-character pairs (`agents_debate.utils.text_tokens`).

The debate language drives every system line stored in the transcript (opening notice, failure and circuit notices, the judge's "no synthesis" facts and verdict labels), the stage name and one language rule line in each debater and judge prompt. The rest of the prompt frame stays English and speeches are never translated. The texts live in `agents_debate/locales/en.json` and `zh.json`, read through `agents_debate.i18n.tr`.

Archives written by earlier versions (`outputs/debate_*.json`, `schema_version: 1`, or none for legacy version 0) are read only by `agents-debate import-archive`, which turns each into an ended debate of a workspace; see [secrets](usage/secrets.md#import-old-archives).

### Resource limits

`DebateConfig` accepts at most 6 agents, 20 rounds, and a 2,000-character topic. The optional shared human decision brief is capped at 10,000 characters; role descriptions at 3,000 and agent system prompts at 12,000. Workspace inputs have per-list and per-item bounds enforced by Pydantic. Each process runs at most 2 debate graphs concurrently; further starts return a capacity error. Citation existence checks allow at most 4 probes per speech, at most 4 concurrently, with each connect/read timeout no greater than 30 seconds. A message to the room is capped at 2,000 characters.

### Memory front door (`agents_debate.memory`)

The Python API runs a debate with no memory. The debate API reaches agents_memory only through
`MemoryFrontDoor`, which calls the seven tools of `MEMORY_CONTRACT` at
`POST {AD_PLATFORM_URL}/am/v1/tools/{name}` with the caller's own bearer, after a version
handshake against `GET /am/v1/tools` (cached 10 minutes). See
[agents_memory_integration.md](agents_memory_integration.md).

### CLI

`agents-debate` is one command tree built from the capability registry (`agents_debate/service/registry.py`). Each capability command is a client of the debate API below: it sends one request to `--url` (default `AGENTS_DEBATE_URL`, then `http://127.0.0.1:8010`) and prints the answer (`--json`: the response body only). The credential is, in order: the access key from `--api-key-stdin`, `AGENTS_MEMORY_API_KEY`, then the 8-hour session that `agents-debate auth login` saved in `~/.config/agents_debate/credentials.json` (mode 0600, used only with the API address it signed in at; `auth logout` deletes it). A password is never a flag: `auth login` and `keys create` read it from the terminal, or from the first line of stdin when there is no terminal, and `keys create` asks on every call; `--api-key-stdin` with either of them exits 2, because both would read stdin. Human output replaces control and format characters in text from the API (titles, topics, names, speeches) with U+FFFD, except newline and tab, so a speech keeps its paragraphs; `--json` prints the body as it came. `--language auto` sends `null`, so the topic settles the language again. Unknown words exit 2; errors exit with the codes of design 20 section 5.3 (3 validation, 4 unavailable, 5 not allowed, 6 not found, 7 conflict).

```bash
agents-debate auth login --email ana@example.test   # asks for the password; prints "Signed in as ..."
agents-debate auth whoami | auth logout
agents-debate workspaces list | workspaces create "Team T"
agents-debate --workspace TEAM members list | members add USER [--role owner|member] | members remove USER --yes   # your own id: leave
agents-debate --workspace TEAM invites create USER | invites list | invites revoke INVITE --yes
agents-debate invites mine | invites accept INVITE
agents-debate keys list | keys create --label laptop [--pin TEAM] [--expires-days N] | keys revoke KEY --yes
agents-debate debates create "Should we adopt a four-day work week?" \
    --seat Ana:support:claude_code --seat Ben:oppose:claude_code --judge claude_code
agents-debate --json debates list --limit 20 [--status S] [--mine] [--q TEXT]
agents-debate debates show ID | debates update ID --title T | debates delete ID --yes
agents-debate debates export ID [--format md|json] [-o PATH]   # topic, seats, transcript and result
agents-debate debates events ID [--after-seq N] [--limit N] [--wait-s S]
agents-debate debates watch ID [--from SEQ]          # follow live; JSON lines with --json; exit 0 when it ends
agents-debate debates start ID | debates pause ID [--note N] | debates resume ID | debates stop ID --yes
agents-debate debates say ID "Who pays for this?" [--kind comment|question|flag] [--target-seat SEAT_ID]
agents-debate result show ID [--format json|md]      # debate-result/1 as markdown (default) or JSON
agents-debate ledger show ID
agents-debate memory publish ID [--include agreed --include evidence ...]  # hosts; your own credential, once
agents-debate agents register ben-laptop --kind connected | agents list | agents show NAME | agents remove NAME --yes  # a name may not look like an id, start with - or hold a control character
agents-debate agents register remote --kind a2a --card-url https://agent.example [--credential-stdin]  # workspace owners
agents-debate agents check remote [--accept-card]   # one probe turn; --accept-card trusts a changed card (owners)
agents-debate agents token create ben-laptop        # prints sk_ad_seat_... once
agents-debate agents token list NAME | agents token revoke NAME TOKEN --yes
agents-debate seats assign DEBATE SEAT [--user-id USER | --release]
agents-debate turns next [--agent-id NAME | --debate-id ID --seat-id SEAT] [--wait-s S]
agents-debate turns submit TURN "my speech" --turn-token T    # or @FILE, or - for stdin
agents-debate turns decline TURN --turn-token T [--reason R]
agents-debate seat --agent ben-laptop --provider claude_code [--once] [--seat-token-stdin | --seat-token-file PATH]
agents-debate run "Should we adopt X?" --seat Ana:support:claude_code --seat Ben:oppose:connected:ben-laptop \
    --seat Me:neutral:human [--no-publish] [--timeout S]  # create, start, follow, publish; exit 0, 10 stopped, 11 failed, 12 timeout
agents-debate doctor
agents-debate serve --host 127.0.0.1 --port 8010    # the API and the MCP endpoint; never starts a debater
agents-debate runner --kinds claude_code,a2a        # runs queued debates; opens no port (AD_RUNNER_DSN; a2a: AD_SECRET_KEY)
agents-debate serve --with-runner                   # development only: both, on loopback only
agents-debate mcp serve                             # the MCP tools over stdio
```

The runner claims a queued debate with a lease, runs its debater CLIs, and stores each accepted speech together with a snapshot of the engine in one transaction, so another runner finishes a debate whose runner died. It offers a kind only after a read canary proves the debater cannot read outside its folder; Codex is not offered yet. `debates start` (or `debates create --start`) queues a debate. A seat is `claude_code` (run by the runner), `connected` (`--seat NAME:STANCE:connected:AGENT`: an agent CLI on its holder's own machine, seated by `agents-debate seat`) `a2a` (`--seat NAME:STANCE:a2a:AGENT`: a remote A2A 1.0 server, shown as `external` with its host; see below) or `human` (held by the debate's creator until `seats assign` gives it to another member; the holder answers with `turns next` and `turns submit` from any face, and `run` asks the creator for the speech in the terminal). `agents-debate seat` holds a seat token only, read from `--seat-token-stdin`, a `--seat-token-file` that only its owner may read (mode 600) or `AGENTS_DEBATE_SEAT_TOKEN`, and never a member's key; it runs the read canary, then loops: next turn (a 25 s long poll), the local CLI with the product's sandbox flags, submit (retried until the turn's deadline) or decline. The `turns` commands also use `AGENTS_DEBATE_SEAT_TOKEN` when it is set. A connected turn nobody takes within 60 s fails `AGENT_OFFLINE`; a turn past its deadline (connected 300 s, human 900 s) fails `AGENT_TIMEOUT`. With no `claude_code` debater and no judge seat a debate ends with no synthesis (`JUDGE_ABSENT`).

CLI provider-backed turns require a logged-in Claude Code or Codex CLI; Codex is refused unless `AD_ENABLE_CODEX=1` is set. The old wizard, quick and demo modes (`agents-debate legacy`) are gone; `agents-debate run` replaces them, and `python examples/quick_start.py --confirm-live` runs one debate in-process through the Python API.

### Web app

`agents-debate serve` also serves the Vue app built into `web/dist` (`pnpm -C web build`) on the same origin as `/ad/v1`, with a Content-Security-Policy that loads only from that origin. Any path outside `/ad` and `/am` that is not a built file gets the app, whose router answers it; this includes the mailed-link landings `/workbench#/auth/invite`, `#/auth/reset` and `#/auth/magic`, which agents_memory points at this origin when its `AM_AUTH_LINK_BASE` is set. The app signs in with the `ad_session` cookie and calls only the routes below; its types are generated from `/openapi.json` (`pnpm -C web check:api`). This build has sign-in, the three mailed-link pages, the workspace switcher, members and invites, access keys, the debate list and archive, the guided create flow with its seat builder, the live room of a debate that has not ended (the stream below with `Last-Event-ID` resume, presence, the current speaker and the next two, messages, the host's pause, resume and stop, and a human seat played from the browser through `turns.next`, `turns.submit` and `turns.decline`), the agents page with seat tokens, settings, and the report of an ended debate (its verdict as `result.get` returns it, and the transcript); see [`web/README.md`](../web/README.md). It replaces the Streamlit GUI, which was removed in plan row 6.5.

## Debate API (`/ad/v1`)

`agents-debate serve` runs it; the routes are generated from the capability registry, and `GET /openapi.json` is the reference for every request and response field. Every request names its caller with `Authorization: Bearer <ams_ session or sk_am_ access key>` from agents_memory, checked with `GET /am/v1/me`. The workspace is in the path (`me` = your own); row-level security in the database checks membership on every request.

| Method and path | Capability | Success |
| --- | --- | --- |
| `POST /ad/v1/w/{ws}/debates` | `debates.create` (header `Idempotency-Key`: the same key returns the same debate; `from_debate_id` makes it a follow-up of an ended debate of the workspace, `DEBATE_STATE_CONFLICT` for one not ended: the debate shows it as `from_debate_id`, and its start recalls the parent's published result first, whatever the topic) | 201 + `Location` |
| `GET /ad/v1/w/{ws}/debates?status=&mine=&q=&limit=&cursor=` | `debates.list` (newest first; `q`: the topic contains it, any case; `limit` 1 to 200, `next_cursor`; each item carries `round` (rounds done), `rounds` (planned) and `seats_by_kind` (`{"claude_code": 2, "human": 1}`, the judge included); `imported` marks a debate made by `import-archive`, and in `debates.get` an imported seat's `imported_provider` names the provider its archive gave) | 200 |
| `GET /ad/v1/w/{ws}/debates/{debate_id}` | `debates.get` | 200 |
| `PATCH /ad/v1/w/{ws}/debates/{debate_id}` | `debates.update` (a draft, the host only; human seats keep their holder while their name stays) | 200 |
| `DELETE /ad/v1/w/{ws}/debates/{debate_id}` | `debates.delete` (the host only, never while it runs) | 204 |
| `GET /ad/v1/w/{ws}/debates/{debate_id}/events?after_seq=&limit=&wait_s=` | `events.list` (the stored events after `after_seq` in `seq` order, `limit` 1 to 200, and `last_seq`; `wait_s` up to 25 waits for the next one) | 200 |
| `GET /ad/v1/w/{ws}/debates/{debate_id}/events/stream` | `events.list` as server-sent events (below) | 200 `text/event-stream` |
| `POST /ad/v1/w/{ws}/debates/{debate_id}/start` | `debates.start` (a draft joins the queue; the host only). It first recalls related earlier debates from memory with the host's credential (at most 5 s; a failure starts the debate without recall) and writes the `memory.recalled` event | 200 |
| `POST /ad/v1/w/{ws}/debates/{debate_id}/pause`, `/resume`, `/stop` | `debates.pause`, `debates.resume`, `debates.stop` (`note`; the host only; header `Idempotency-Key`: the same account's same key again answers with the debate as it is and does nothing, after a restart too). Each is a compare-and-set: the loser of a race, or a debate in another state, gets 409 `DEBATE_STATE_CONFLICT` with `details.status`. A pause lands at the next turn boundary; a resume hands the debate back to the queue. A stop is destructive (the CLI needs `--yes`, the OpenAPI operation carries `x-destructive: true` so the web app asks first): a running debate ends `stopped` within seconds and its speech in progress is discarded; a paused or queued one ends at once, with its open turn canceled and its result written (no synthesis, reason `STOPPED`) after its claim ledger is closed the way the judge node closes it (an attack its owner was told to answer and ignored ends `unanswered`, an open question `unanswered`, a claim no other seat replied to `unexamined`, one blind spot each) | 200 |
| `POST /ad/v1/w/{ws}/debates/{debate_id}/interventions` | `interventions.post` (`text` up to 2,000 characters, `kind`, `target_seat`; header `Idempotency-Key`). Queued in one order for everyone and handed to the next speaker at a turn boundary with the sender's name; a question to a seat waits for that seat. 50 waiting and 200 in all per debate (`INTERVENTION_QUEUE_FULL`), 10 a minute per credential. Any member may post unless the debate's `config.interventions` is `"hosts"` (default `"all"`): then a participant only reads and gets 403 `HOST_REQUIRED` | 202 |
| `PUT /ad/v1/w/{ws}/debates/{debate_id}/seats/{seat_id}/assignee` | `seats.assign` (`user_id`, or `release`): a member takes a free human seat for herself; the host gives one to anyone or frees it (`SEAT_TAKEN` otherwise) | 200 |
| `GET /ad/v1/w/{ws}/debates/{debate_id}/result` | `result.get` (`RESULT_NOT_READY` until the debate ends): the result document `debate-result/1` (design 11 section 8), written once when the debate ends, plus `markdown` (the same document in the debate's language) and `created_at`. `synthesis` is the judge's verdict (`method` `judge_seat` with `recommendation`, `confidence` and `decisive_claims`, or `none` with a `reason`); every other section is computed from the claim ledger and is present when no judge ran: `seats` (with their ledger `letter`), `positions` (each seat's last parsed footer), the claim map as five lists by final state (`agreed`, `contested`, `unanswered_attacks`, `unexamined`, `conceded`, which also lists each concession's round and `cause`), `open_questions` (not answered; `from` a seat letter or `room`), `blind_spots`, `dissent` (a seat still holding a contested claim or still rebutting one that was not conceded), `evidence` (one row per URL: `cited_by`, `supports`, `against`, `reachable`, `grounded`, `contradicted`), `method` (stages, early stop (the ledger settled and the debate skipped to its closing round, whatever ended it then), footer counts by `ledger_parse`, misses, web search, judge seat), `memory` (`recalled`, `shared_with_remote`, and `published`: null until a host publishes, then the `Publication`), the `events` range, and `carried` (a follow-up's items from its parent: each open claim and question the parent's published record holds, with `from_debate_id`, `label`, its final `state` there and `text`; empty otherwise). A result stored before `debate-result/1` is computed again from the stored rows when it is read. Its JSON schema is `tests/golden/debate-result-1.schema.json`; it only gains keys, a breaking change is `debate-result/2` | 200 |
| `POST /ad/v1/w/{ws}/debates/{debate_id}/memory-publication` | `memory.publish` (`include`; a host only; MCP `debate_publish_memory`, CLI `memory publish`): writes the ended debate's result to agents_memory with the caller's own credential as Debate Record v1, one investigation per debate, and returns the `Publication` (`investigation_id`, `by`, `at`, `include`, `counts`). Idempotent: a repeat returns the stored publication and writes nothing; another host gets 409 `CONFLICT` (`details.publisher`) while the first one's publish is unfinished, and a retry with other groups than the first attempt's gets 409 `CONFLICT` (`details.include`); `include` of `human_text` alone is `VALIDATION_ERROR`; AM's rate limit is 429 `RATE_LIMITED` (`retry_after`, `done`, `calls`) and the next attempt resumes after the `done` calls; `RESULT_NOT_READY` until the debate ends. Writes the `memory.published` event and audit row. See [agents_memory_integration.md](agents_memory_integration.md) | 200 |
| `GET /ad/v1/w/{ws}/debates/{debate_id}/ledger` | `ledger.get`: the claim ledger as it stands, also while the debate runs: `claims` (label, seat, round, text, evidence, status and their `replies`), `questions` (`seat_id` null: asked by the room) and `blind_spots` | 200 |
| `POST /ad/v1/w/{ws}/turns/next` | `turns.next` (`agent_id`, or `debate_id` and `seat_id`; `wait_s` up to 25): the holder's next offered turn with its `instruction`, `system_prompt`, `policy`, `obligations`, `deadline_at` and a one-turn `turn_token`. A second call returns the same turn with a new token; the old one answers `SEAT_NOT_YOURS`. 30 a minute per credential | 200, or 204 when no turn came |
| `POST /ad/v1/w/{ws}/turns/{turn_id}/speech`, `/decline` | `turns.submit` (`turn_token`, `text` up to 64 KiB in UTF-8; for a person, 8,000 characters of prose when a valid `speech-footer/2` footer is attached, or 8,000 characters total otherwise, `sources`), `turns.decline` (`turn_token`, `reason`). Answered once: the next answer gets 409 `TURN_ALREADY_CLOSED`. The runner accepts the text in the transaction that stores the speech. 20 a minute per credential | 200 |
| `POST /ad/v1/w/{ws}/agents`, `GET /ad/v1/w/{ws}/agents`, `GET`, `DELETE /ad/v1/w/{ws}/agents/{agent_id}` | `agents.register` (`name`, `kind` `connected` or `a2a`; for `a2a` a workspace owner only, with `card_url` and an optional `credential`, which the MCP tool does not take), `agents.list`, `agents.get`, `agents.remove` (its owner or a workspace owner; not an MCP tool; while the agent holds a seat in a debate that has not ended, 409 `AGENT_IN_USE` with `details.debates`, each `{id, title, status}`, up to 20). `agent_id` is the id or the name | 201, 200, 200, 204 |
| `POST /ad/v1/w/{ws}/agents/{agent_id}/check` | `agents.check` (`accept_card`, a workspace owner only and not on MCP): an `a2a` agent's card is fetched again and one probe turn is sent; a text reply within 60 s makes it `healthy`, else `AGENT_UNREACHABLE` with the outcome code in `details.reason`. A card that changed since it was pinned answers 409 `AGENT_NOT_VERIFIED` (`details.reason` `card_changed`) and makes the agent `unverified` until it is accepted. When the agent has a stored credential, only its registrant or a workspace owner may probe it: anyone else has the card compared (a changed card still makes it `unverified`) and then gets 403 `OWNER_REQUIRED`, no probe sent | 200 |
| `POST`, `GET /ad/v1/w/{ws}/agents/{agent_id}/tokens`, `DELETE /ad/v1/w/{ws}/agents/{agent_id}/tokens/{token_id}` | `seat_tokens.create`, `seat_tokens.list`, `seat_tokens.revoke` (the agent's owner or a workspace owner; not MCP tools). A seat token starts with `sk_ad_seat_`, is shown once and stored as its SHA-256 | 201 (the token is shown once), 200, 204 |
| `PUT /ad/v1/w/{ws}/bridges/feishu/bindings/{external_id}`, `GET /ad/v1/w/{ws}/bridges/feishu/bindings`, `DELETE /ad/v1/w/{ws}/bridges/feishu/bindings/{external_id}` | `bridges.bind` (`user_id`, `bridge_user_id`, `name`), `bridges.list`, `bridges.unbind`: which Feishu sender (`external_id`, an `open_id`) a bridge account may speak for, as which account of the workspace, and the name shown on that person's interventions (default the account id). A workspace owner only (`OWNER_REQUIRED`), each change written to the audit log (`bridge.bound`, `bridge.unbound`); not MCP tools | 200, 200, 204 |
| `GET /ad/v1/doctor` | `system.doctor` (`checks` for identity, database, schema, RLS and memory; structured `runners` online counts/kinds/last seen via `ad_runners`, `memory` handshake/contract/public URL, `remote_protocol` `a2a/1.0 HTTP+JSON` with egress guard and sealing status, and `bridges`) | 200 |

An `a2a` agent is a remote server that speaks A2A 1.0 over HTTP and JSON; agents_debate is only its client. Registration fetches its Agent Card (HTTPS on port 443, at most 5 s and 256 KiB, no redirect; a bare origin means `/.well-known/agent-card.json`), pins the card's SHA-256 and its first `HTTP+JSON` 1.x interface on the card's host (else 422 `AGENT_PROTOCOL_UNSUPPORTED` or `AGENT_CARD_INVALID`), and stores the credential sealed with `AD_SECRET_KEY`; it is never returned. The API's database role cannot select the column: it writes it through one definer and reads one agent's sealed value through another, only for the probe turn of `agents check` by the agent's registrant or a workspace owner (the definer refuses anyone else), which the API opens with the same key; the runner opens it only while it holds the debate. The card's scheme decides how it is sent: HTTP bearer, or an API key in a header. Every call resolves the host once, connects to that address, and refuses loopback, private, link-local, CGNAT, NAT64, multicast and reserved addresses (502 `AGENT_UNREACHABLE`, `details.reason` `address_not_allowed`), through the same egress guard as the citation link checker; `AD_A2A_ALLOW_LOOPBACK=1` in the operator's environment (off by default) admits a loopback agent only (any port, plain HTTP too), for tests; private ranges stay refused and no debate setting reaches it. `debates start` refuses an `a2a` seat whose agent has not passed `agents check`, and fetches each card again: a changed one is 409 `AGENT_NOT_VERIFIED`. A turn is `POST {interface}/message:send` (`A2A-Version: 1.0`, the rules and persona first in one text part, the turn id as `messageId`, `{debate id}:{seat id}` as `contextId`, so two seats of one agent never share a context), sent again once with the same `messageId` after a connection error or a 5xx (a remote that dedupes by `messageId` runs it once; the official A2A SDK runs it twice), then `GET {interface}/tasks/{id}` every 3 s, slowing to 10 s, polled again after a network error or a 5xx; at the turn's 300 s deadline, on a stop, or when the task waits for input or auth, the task is cancelled (`AGENT_TIMEOUT`, `STOPPED`, `AGENT_NEEDS_INPUT`, `AGENT_AUTH`). Every call ends at its wall-clock limit (lookup, connect, TLS and a slowly fed answer included): 5 s for a card, 30 s for a send or poll, never past the turn's deadline. A runner keeps one turn in flight per `a2a` agent and at most 4 outbound A2A calls at once per workspace and 16 in all; a turn that gets no slot within its deadline fails `AGENT_TIMEOUT`. A credential is visible ASCII only (`VALIDATION_ERROR` otherwise); a card of the wrong shape, or with a number longer than 64 digits once written out (such as `1e300`), is 422 `AGENT_CARD_INVALID`. The speech is the reply's text parts, fenced like any speech; a failed turn's outcome is one of `AGENT_FAILED`, `AGENT_REJECTED`, `AGENT_CANCELED`, `AGENT_NEEDS_INPUT`, `AGENT_AUTH`, `AGENT_UNREACHABLE`, `AGENT_TIMEOUT`, `AGENT_NOT_VERIFIED`. Recalled memory is not sent to an `a2a` seat unless the debate's `config.memory.share_with_remote` is `true` (default `false`; see [agents_memory_integration.md](agents_memory_integration.md)). A runner offers `a2a` seats only when started with `--kinds ...,a2a` and a valid Fernet `AD_SECRET_KEY`, which must be the one the API seals with: a turn whose credential the runner's key does not open fails `AGENT_AUTH`.

A chat bridge (`agents-debate bridge feishu`, [usage guide](usage/feishu-bridge.md)) calls the API with its own account's key and names the chat sender it speaks for in the header `X-AD-Sender: feishu:<open_id>`. Only `interventions.post`, `debates.pause`, `debates.resume` and `debates.stop` take the header (any other capability answers `VALIDATION_ERROR` for it). The call then runs as the account a workspace owner bound to that sender for this bridge account (`bridges.bind`): the host check, the live membership check and the name on the intervention (`sender`) are that person's, and every event the call writes carries `via: "feishu"` and the bridge's `bridge_user_id` in its payload, so the log shows the act came through the bridge account. With no binding naming this caller as the bridge, it is 403 `SENDER_NOT_BOUND`, so no member can speak for anyone, the bound person's own account included. The bridge sends `Idempotency-Key: feishu:<event_id>`, so an event Feishu delivers twice, or a captured request replayed after a bridge restart, makes one intervention or one pause, resume or stop.

A seat token (`Authorization: Bearer sk_ad_seat_...`) opens `turns.next`, `turns.submit` and `turns.decline` for its agent, over HTTP and MCP, and nothing else: on any other route it is refused with 401 `UNAUTHORIZED` before the request is parsed, and the refusal is written to the audit log (`seat_token.refused`, one row per token a minute). It never reaches agents_memory. Every use checks that the agent's owner is still a member of the workspace. Registering, removing, issuing, revoking and assigning a seat each write one audit row.

Identity belongs to agents_memory: the routes below pass the call on to one allowed agents_memory route with your own credential and return its answer and its errors unchanged. `USER` is an email or an account id. None of them is an MCP tool: a model's tool call must not carry a password, mint a key or change who has access.

| Method and path | Capability | Success |
| --- | --- | --- |
| `POST /ad/v1/auth/session`, `DELETE /ad/v1/auth/session` | `auth.login` (no credential needed), `auth.logout` | 200, 204 |
| `GET /ad/v1/me` | `auth.whoami` | 200 |
| `POST /ad/v1/auth/password`, `POST /ad/v1/auth/password-reset`, `POST /ad/v1/auth/password-reset/confirm`, `POST /ad/v1/auth/magic-link`, `POST /ad/v1/auth/magic-link/redeem` | the mailed-link steps (no credential needed; HTTP and web only) | 204, 202, 200, 202, 200 |
| `GET /ad/v1/workspaces`, `POST /ad/v1/workspaces` | `workspaces.list`, `workspaces.create` | 200, 201 |
| `GET`, `POST /ad/v1/w/{ws}/members`, `DELETE /ad/v1/w/{ws}/members/{user_id}` | `members.list`, `members.add` (`user`, `role`), `members.remove` (an owner removes anyone; any member may remove their own id, which leaves the workspace; the last owner cannot) | 200, 201, 204 |
| `POST`, `GET /ad/v1/w/{ws}/invites`, `GET /ad/v1/invites`, `DELETE /ad/v1/w/{ws}/invites/{invite_id}`, `POST /ad/v1/invites/{invite_id}/accept` | `invites.create` (`user`, `role`), `invites.list`, `invites.mine` (pending invites sent to the signed-in caller), `invites.revoke`, `invites.accept` | 201, 200, 200, 204, 200 |
| `GET /ad/v1/keys?limit=&cursor=`, `POST /ad/v1/keys`, `DELETE /ad/v1/keys/{key_id}` | `keys.list`, `keys.create` (`label`, `pin`, `expires_days`, `password`: a session and the password on every mint, never a key), `keys.revoke` | 200, 201 (the key is shown once), 204 |

The browser sends no bearer: it signs in with `POST /ad/v1/auth/session` and the header `X-AD-Client: web`, which sets the `ad_session` cookie (HttpOnly, Secure, SameSite=Strict) and returns no token in the body. A cookie request that is not GET must carry `X-AD-Client: web`. Signing out clears the cookie, also when agents_memory cannot be reached. AD remembers who a credential belongs to — and its `workspaces.list` and `members.list` lookups — for 30 seconds, so a key or session revoked elsewhere may still open AD for up to 30 seconds; a sign-out or workspace/member change through AD takes effect at once.

Every event has one envelope: `{"v": 1, "debate_id", "seq", "type", "at", "actor": {"kind", "id"}, "round", "seat_id", "payload"}`. A `speech.accepted` payload holds `turn_id`, `stage`, `text` (the prose: a debater ends its speech with a fenced JSON footer, `speech-footer/2`, which is taken off; control characters other than tab and newline are removed from the prose and every footer string), `content_sha256` (of the text as the seat sent it, footer included) and `ledger_parse`: `ok` with the parsed `footer`, or `absent` or `failed` with `footer_code` (`FOOTER_MISSING`, `FOOTER_NOT_JSON`, `FOOTER_SCHEMA` or `FOOTER_TOO_LARGE`). With a parsed footer, `evidence` lists its sources in footer order, each with the states the hub measured (design 11 section 6): `cited` (a claim or reply of the footer uses it), `reachable` (`true` for an answer below 400, `false` for 400 or more, `null` for not checked: over the speech's 4 link checks, a network error, a host that does not resolve, an address the egress rules refuse, an uncited source or checks off) and `grounded` (`true` when the seat's own search returned the URL in that turn, `false` when it did not, `null` when the hub cannot see the seat's tools: `connected` and `human` seats, or results missing from the stream). A claim's and a reply's `evidence` in the ledger (`ledger.get`) carry the same rows, and a claim's own sources also `contradicted`: another seat has a rebut on the claim, not withdrawn, that cites a source of its own. A state the hub did not measure is `null`, never `false`. A broken footer never fails the speech; a speech with no prose besides its footer is a failed speech (`speech.failed`, `code` `EMPTY_SPEECH`, counted by the circuit breaker), and its footer stays out of the ledger. A person is not asked to write a raw footer, and plain prose is accepted cleanly; when a human seat submits a valid `speech-footer/2` block (such as from the web room's structured turn form), the hub parses it into the ledger, discharges open obligations and strips it from the display prose. `ledger` holds `dropped` (footer items that named an unknown label, targeted a seat that has not spoken yet, touched a claim in a final state or broke a guard), `dropped_items` (when non-empty, each `{kind, label, reason}`), and `obligations`, what the seat's instruction told it to answer (`[{"label": "A1", "by": "B"}, {"label": "Q3", "by": "room"}]`; also on `turn.offered`, `turns.next` and the turn row). The claim ledger is stored as events too: `claim.added`, `reply.added` (`move` rebut, concede or clarify), `claim.status_changed` (`open`, `contested`, `conceded`, `agreed`, `unanswered`), `question.added`, `question.answered` and `blind_spot.added` (`source`: `unanswered_attack`, `unanswered_question`, `unexamined_claim`, `room_flag` or `judge_note`); seats are named by letter (`A` to `H`, in seat order without the judge). `GET /ad/v1/meta` lists the stored types in `event_types`. On the stream each stored event is one frame `id: <seq>`, `event: <type>`, `data: <envelope>`; reconnect with `Last-Event-ID` (or `?after_seq=` on the first connect) and the server sends exactly the events after it, then the new ones as they are stored, in the one order every reader sees. Frames with no `id` are never replayed: `presence` (`{users: [{user_id, display_name, role}]}`, on every change and every 15 s), `turn.progress` (`{turn_id, phase, elapsed_s}` while a turn is open; `phase` is `offered` until the seat takes the turn, then `writing`), `ping` (every 15 s) and `reset` (`{reason}`), after which the server closes the stream: `slow` (more than 256 events behind: reconnect with `Last-Event-ID`), `auth` (signed out or no longer a member: sign in again) or `limit` (50 streams per debate, 5 per person, waiting long polls included: wait 30 s). The credential is checked again every 60 s and the membership on every read.

Transport routes: `GET /health`, `GET /ready` (database reachable, schema current, row-level security binding the API role; 503 with a `reason` otherwise), `GET /ad/v1/meta` (service version, `min_cli`, `event_types`, `memory_tools`, and `memory_public_url` from validated `AD_MEMORY_PUBLIC_URL` or `null`), `GET /openapi.json`, the built web app on every other path outside `/ad` and `/am` (see Web app above), and the MCP endpoint `/ad/v1/mcp` (streamable HTTP, bearer only; tools `debate_create`, `debate_list`, `debate_get`, `debate_update`, `debate_start`, `debate_pause`, `debate_resume`, `debate_stop`, `debate_intervene`, `debate_events`, `debate_seat_assign`, `debate_turn_next`, `debate_turn_submit`, `debate_turn_decline`, `debate_agent_register`, `debate_agent_list`, `debate_agent_get`, `debate_result`, `debate_ledger`, `debate_doctor`; delete is not an MCP tool).

Run limits sit in `config.limits`: `max_duration_minutes` (default 120; time paused does not count) and `max_pause_minutes` (default 1,440). A local CLI speech has 180 seconds. When a limit is hit the rounds end, the judge still runs, and the debate ends `completed` with `status_reason` `time_limit` or `pause_limit`.

Rules on every route: a body over 1 MiB is refused before parsing (`PAYLOAD_TOO_LARGE`); routes a client calls in a loop have a rate per credential on every face (`events.list` and its stream 60 a minute; `RATE_LIMITED` with `Retry-After`); the client address is taken from `X-Forwarded-For` only when a proxy listed in `AD_TRUSTED_PROXIES` sent it (uvicorn's `FORWARDED_ALLOW_IPS` is not read); the reader language is `X-AD-Lang`, then `Accept-Language`, then English; every error is `{"error": {"code", "message", "message_zh", "request_id", "details"}}`, and a validation error lists `details.fields = [{field, reason}]`. The codes, statuses and exit codes are in `agents_debate/errors.py`; the texts in `agents_debate/locales/`.

## Removed: the webhook server and the in-process Feishu agents

The old webhook server (`/webhook/feishu/{bot_id}`, `/api/control/*`, `/api/status` and its `DEBATE_CONTROL_TOKEN`), the Feishu bot agents and the Feishu long-poll client are gone. Pause, resume, stop and messages to a debate are `debates.pause`, `debates.resume`, `debates.stop` and `interventions.post` above, for every member of the workspace (`interventions.post` for hosts only when `config.interventions` is `"hosts"`). Feishu came back as a bridge that is an ordinary client of this API (decision D2, plan row 10.1): `agents-debate bridge feishu`, described in [usage/feishu-bridge.md](usage/feishu-bridge.md).

# Architecture

How agents_debate works: a LangGraph state machine turns a topic into a structured multi-agent debate, driven by full agent backends (Claude Code CLI or Codex CLI) rather than raw LLM API calls.

## Big picture

```
                    ┌─────────────────────────────────────────┐
                    │           Entry points                  │
                    │  runner  ·  Python API                  │
                    └───────────────────┬─────────────────────┘
                                        │
                                        ▼
                    ┌─────────────────────────────────────────┐
                    │           DebateOrchestrator            │
                    │   config → agents → graph → results     │
                    └───────────────────┬─────────────────────┘
                                        │ build
                                        ▼
┌──────────────────────────────────────────────────────────────────────┐
│                 LangGraph StateGraph — Command-routed                 │
│                                                                      │
│                          ┌────────────────┐                          │
│        entry ──────────▶ │   Moderator    │  routing hub:           │
│                          │ (termination   │   · who speaks next     │
│                          │  check inside) │   · stage ladder        │
│                          └───┬────────┬───┘   · max-rounds /        │
│              Command(goto=…)  │        │       stop / muted         │
│                    ┌─────────┘        │  Command(goto="judge_node") │
│                    ▼                  └──────────┐                  │
│        ┌─────────────────────…                   ▼                  │
│        │ agent_A · agent_B · …         ┌────────────────┐           │
│        │ (one node per participant)    │     Judge      │──▶ END    │
│        └─────────┬─────────…           │ (conclusion,   │           │
│                  │                     │  conclusion)   │           │
│                  │ Command(goto="moderator") after each speech      │
└──────────────────────────────────────────────────────────────────────┘
```

The web app in `web/` (Vue) is a client of the debate API like the CLI and MCP; `agents-debate serve` serves its build on the API's origin. See the [deployment guide](DEPLOYMENT.md) for the supported package boundary.

The `runner` box above is `agents-debate runner`, which drives the same engine for debates stored by the API; the Python API drives it in its own process and writes no file. A debate is also a row in schema `agents_debate` of the agents_memory database: one capability registry, `CAPS` in `agents_debate/service/registry.py`, holds one function per capability, and three loops in `agents_debate/faces/` build the HTTP routes under `/ad/v1` (`agents-debate serve`), the `agents-debate` command tree and the MCP tools from it. Every call names its caller with an agents_memory credential (`GET /am/v1/me`) and runs in one transaction behind the workspace gate `ad_set_context`, so row-level security shows each request one workspace. In this release those faces create, list, show, change and delete draft debates and read a debate's events, page by page, as a long poll, or as one server-sent stream that every reader sees in the same `seq` order. `agents-debate runner` (role `ad_runner`, no port) plays a queued debate: it claims it with a lease and an epoch, stores each accepted speech with the engine snapshot in one transaction, and resumes a debate whose runner died from that snapshot. A `connected` seat (an agent CLI on its holder's own machine, run by `agents-debate seat` with a seat token that opens only the turn routes) and a `human` seat (a member, from any face) are not run by the runner: it offers their turn on its row and accepts what the holder submits through `turns.submit`. An `a2a` seat is a remote A2A 1.0 server that a workspace owner registered; the runner sends it each turn and polls for the reply (agents_debate is only ever the client). See [api.md](api.md).

## Components

### DebateOrchestrator (`agents_debate/engine/`)

The single entry point, `from agents_debate import DebateOrchestrator`. The engine is split by job, every file under 500 lines (`tests/test_file_sizes.py`):

| File | Job |
|---|---|
| `graph.py` | set-up: seats, the judge provider, one readiness probe per CLI kind, the compiled graph |
| `run.py` | `run_debate()`, the in-process run of the Python API (returns the result, writes no file); `quick_debate()` |
| `shutdown.py` | signal and interpreter-exit clean-up of live debates |
| `slots.py` | the process-local cap on concurrent debates |
| `moderator.py`, `termination.py` | the moderator node; when a debate ends |
| `speaker.py`, `accept.py` | the agent node; what happens to a seat's answer (citations, the failure circuit) |
| `judge.py` | the judge node |

Responsibilities:

- build agents from `DebateConfig` (ProviderAgent by default, per the golden rule in CLAUDE.md)
- construct the LangGraph graph (one node per agent + moderator + judge; routing is `Command(goto=...)`, there are no declared edges)
- own cross-cutting services: the run's `stop` event (the runner sets it), the room (the runner's interventions for a seat)
- expose `setup(config)` / `run_debate()`; the result carries the transcript

### Agents (`agents_debate/agents/`)

| Class | Role |
|---|---|
| `ProviderAgent` | **Default.** Wraps the selected Claude Code or Codex CLI as a debater; available search tools depend on the provider configuration |

A person takes a seat through the runner: a `human` seat's turn is offered on its row (`providers/offered.py`) and answered with `turns.submit` from any face. The terminal `HumanAgent` and the in-process Feishu agents are gone (plan row 5.6). A Feishu group reaches a debate through `agents-debate bridge feishu` (row 10.1), a separate process that is an ordinary API client: it follows the event stream and sends a group member's message or command for the account a workspace owner bound to that member ([usage/feishu-bridge.md](usage/feishu-bridge.md)).

> ProviderAgent is the only AI debater: the code has no direct model API path and reads no model API key. The judge runs on the debate's CLI; the moderator stops early only on claim-ledger facts (decision B16).

### Nodes (`agents_debate/engine/`)

- **AgentNode** (`speaker.py`, `accept.py`) — one node per agent: takes the room's interventions waiting for the seat (they ride fenced in its instruction and land in the transcript before its speech), generates the response, splits it into prose and its JSON footer (speech contract v2, `agents_debate/protocol/footer.py`; a missing or broken footer is kept and marked, and the seat's next instruction repeats the format with its code), applies the footer to the claim ledger (`agents_debate/protocol/ledger.py`: hub-given labels such as `A1` and `Q1`; code decides what is contested, conceded, agreed or unanswered), returns a `Command` back to the moderator. A set stop ends the rounds at the judge, before or after the speech.
- **ModeratorNode** (`moderator.py`, `termination.py`) — router: decides who speaks next, derives each round's stage from the round count (`stage_for_round`: blind opening, cross-examination in round 2 of 4 or more, rebuttal, closing), moves the first speaker one seat each round, and ends the debate after the closing round — the last one, or an earlier one when the claim ledger settled (`agents_debate/protocol/stages.py`: from round 3, every active debater's footers parsed in the last two rounds, each owns a claim, nothing added, nothing open; never on an empty ledger). There is no separate termination node. Its system lines come from the locale catalogue in the debate language.
- **Claim ledger** — before each turn a seat is told its letter, its claims and, outside the fence, `You must answer: A1 (attacked by seat B), Q3 (asked by the room)`: unanswered attacks on its claims and open questions put to it, oldest first, at most 8; every claim, reply and question text stays inside the fenced ledger block. A room `question` becomes a question put to the seat it is delivered to (the seat it names, or the next speaker when it names none), a room `flag` a `room_flag` blind spot. In the blind opening a reply, answer or question that names a label the seat was not shown is dropped, and a seat cannot answer its own question. When the ledger block is longer than its cap, the seat's own duties come first and settled claims are cut first. After the last round the ledger closes: an attack its owner was told to answer and did not leaves the claim `unanswered`, an open question ends `unanswered`, a claim no other seat ever replied to is reported `unexamined` (a claim whose every rebut was withdrawn, without every other seat conceding, is `open` again but was examined); one blind spot each, plus the judge's `judge_note` ones. The runner writes the ledger rows (`claims`, `replies`, `questions`, `blind_spots`, migration 0003) and their events in the transaction that accepts the speech.
- **JudgeNode** (`judge.py`) — the judge seat: one call on the debate's own CLI with web search off (tried twice). It reads the transcript, the stances, each seat's final position (`positions_text`: what a seat stated in the last footer of its speeches that parsed, which the transcript's prose does not carry), the closed claim ledger (seats named by letter), the evidence table (one line per source with the states the hub measured, `evidence_text`) and the hub's blind spots (`blind_spots_text`), each in its own fence, in one instruction capped like a debater's at 120,000 characters (`build_judge_instruction`): over the cap the transcript's oldest entries give way first, then the end of the blind spots, of the evidence table and of the ledger, and the final positions last, and each part left out is named in the instruction. It writes a verdict with a JSON footer and stores the fixed `synthesis` shape (`method`, `text`, `recommendation`, `confidence`, `decisive_claims`, `decided`, `reason`) on the Judge message and the run result; `decisive_claims` are ledger labels. In the runner the verdict is one part of the result document `debate-result/1` (`protocol/result.py`), whose other sections are computed from the ledger. Without a readable verdict the message is the honest "no synthesis" line plus facts computed from the transcript. The displayed round-vocabulary-overlap indicator is computed from adjacent rounds and is not a measure of agreement and never stops a debate.

### People in the room

People reach a debate through the API, never through the engine's process. A message to the room (`interventions.post`) is stored; at each turn boundary the runner hands the seat every message waiting for it, in order, and marks them delivered with the speech that carried them; a message never cuts a speech off (design 10 section 6). The transcript keeps the person's own words, and `history_entries` (`agents_debate/core/state.py`) fences them as data when it makes an entry of a message; the judge (`agents_debate/engine/judge.py`) and a debater's `stage_view` (`agents_debate/agents/provider_agent.py`) join those entries into their prompts, and `get_debate_history` builds none. Pause, resume and stop are `debates.pause|resume|stop`: the runner sees them on the debate row; a stop sets the engine's `stop` event and its cancel event kills the CLI child in flight.

### Memory (`memory.py`)

The engine never touches memory. The debate API reaches [agents_memory](https://github.com/yalotein/agents_memory) only through its HTTP front door (`MemoryFrontDoor`: the seven tools of `MEMORY_CONTRACT`, the caller's own bearer, a version handshake against AM's tool catalogue); there is no database login and no agents_memory import. Recall at start (`service/recall.py`, with the host's credential; the runner reads the lines from the `memory.recalled` event) and publish after the end build on it — see [agents_memory_integration.md](agents_memory_integration.md).

### Providers (`agents_debate/providers/`)

- `ClaudeCodeProvider` — spawns/manages non-interactive `claude` CLI sessions on an allow list (`--tools WebSearch` or none, `--strict-mcp-config`, `--setting-sources ""`).
- `CodexProvider` — spawns non-interactive `codex exec` sessions in a read-only sandbox; it refuses to run unless `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host, because that sandbox does not block reads. Codex is offered only there (ruling F35): the runner asks that canary when it starts and offers the kind only then, and the service takes a `codex` seat (`NO_RUNNER_FOR_KIND` otherwise) only while such a runner is live (ruling F98). `agents-debate seat --provider codex` asks it too in its own process, before its first turn, refused while the canary prints other than REFUSED.
- `OfferedProvider` (`offered.py`) — a `connected` or `human` seat: the runner offers the turn and waits for `turns.submit`.
- `A2AProvider` (`a2a.py`) — an `a2a` seat: a remote A2A 1.0 server reached over the HTTP+JSON binding (card pinned by its SHA-256, one probe turn before it counts, address resolved once and pinned and non-public ranges refused by the egress guard `net/egress.py` that the citation link checker shares, no redirects, 256 KiB cap). The runner binds it to the registered agent and opens its sealed credential under the debate's lease.

## Debate lifecycle

1. **Setup** — config validated, agents created.
2. **Opening** (blind) — each agent states its position and at least one claim; its instruction holds no other seat's speech or ledger entry. CLI providers use their configured search tools while generating a speech.
3. **Cross-examination, rebuttal** — round 2 of 4 or more puts questions to named claims; rebuttals answer the listed duties; agents may cite sources; messages from the room reach the seat they are for at its next turn. An instruction holds the last two rounds in full (older rounds as ledger rows), at most 120,000 characters. A footer that lacks its stage's ask is a miss, stored with the speech.
4. **Closing and termination** — closing asks for `would_change_my_mind` and takes no new claim; the debate ends after the closing round, a human stop, or every seat muted. The closing comes early only when the claim ledger settled (`early_stop`).
5. **Judgment** — JudgeNode summarizes; a separate adjacent-round vocabulary-overlap indicator may be reported when measurable; the runner stores the result.

## State

`DebateState` (TypedDict) carries `topic`, `messages`, `agents` (per-agent counters), `current_stage`, `current_round`, `termination_status`, and `config`. Stages are enumerated in `DebateStage` (INIT → OPENING → CROSS_EXAM → REBUTTAL → CLOSING → CONCLUDED).

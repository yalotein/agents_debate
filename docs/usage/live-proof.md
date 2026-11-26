# The live proof

`scripts/live_proof.sh` is the acceptance proof of goal conditions 4 and 5 of the rescue plan: two
browsers follow one live debate that has a local Claude Code seat, a connected seat and a remote
A2A seat; the debate ends in a result document; a second debate recalls it from memory; and the
same debate is created, steered and read from the CLI, the HTTP API and MCP, and followed by all
three: the CLI's `debates watch`, the API's event stream, and MCP's `debate_events` after the end.
One command does all of it, on a throwaway stack, and leaves an evidence bundle outside the
checkout.

```bash
AD_GATE_PG_PORT=55543 bash scripts/live_proof.sh
```

It can be started from any folder: it works in its own checkout, whatever the caller's, and the
bundle never goes there. The run takes a few minutes (about two on the machine it was written
on, the stack's start included).

## What it needs

- This checkout's `.venv` with the dev extra (`uv sync --all-extras`: the `a2a-sdk`, Playwright),
  Playwright's Chromium (`python -m playwright install chromium`) and the web app built
  (`pnpm -C web build`). A missing `claude` executable on PATH, `a2a-sdk` or Chromium is named,
  and the script exits 2.
- What gate tier 2 needs ([scripts/README.md](../../scripts/README.md)): a container runtime, an
  agents_memory checkout with its own `.venv` (`AD_GATE_AM_ROOT`; default: next to this checkout)
  and a loopback port for its Postgres (`AD_GATE_PG_PORT`). When another process on the host
  holds that port as a server (it listens on it, or is starting on it), the stack takes one the
  system picks and prints a line that says so: 55543 is in the range the system hands to every
  process (49152-65535 on macOS), so a server started since the last run may hold it. The stack
  is started first and removed on exit. One that cannot be set up prints `SKIPPED: <key name>`
  and exits 1. Run one proof at a time.
- No model key. The two accounts, their team, the seat token and the A2A server's bearer are made
  for the run and die with it. Every token in the bundle is `<token>`.

Optional: `AD_LIVE_PROOF_OUT`, the folder of the evidence bundle (default: a new
`/tmp/agents-debate-live-proof/run.*`). It is never written inside a checkout.

## What the run does

1. **The service.** `agents-debate serve --with-runner` on a free loopback port, with a team of
   two members, A and B. The runner it starts offers `claude_code` only, so the proof starts a
   second one, `agents-debate runner --kinds claude_code,a2a`, for the remote seat.
2. **The remote A2A seat.** An A2A 1.0 server on the official SDK (`a2a-sdk`), on loopback,
   behind a bearer: the test fixture [tests/a2a/sdk_server.py](../../tests/a2a/sdk_server.py),
   run by a thread of the proof's own process. It is registered as the agent `cy-remote` and
   probed by `agents.check`, as the product does
   before a debate starts. Every send is answered with one speech that carries the JSON footer the
   ledger reads. `summary.json` says where that speech comes from (`"a2a_seat"`): `"scripted"`
   in every run today, since no model stands behind the server.
3. **The connected seat.** The agent `bo-box` gets a seat token, which the proof writes to a file
   for it alone (mode 600). A second process takes the seat:
   `agents-debate seat --agent bo-box --provider claude_code --seat-token-file <file>`, with the
   service's address in `AGENTS_DEBATE_URL`.
4. **Who plays each seat.** The proof first asks the product whether a debater can log in
   (`ClaudeCodeProvider(model="haiku").readiness()`, the same call the engine's set-up makes) and keeps the
   answer in `probe.json` and `summary.json`.

   | Seat | A debater can log in | No debater can log in |
   | --- | --- | --- |
   | Ada, `claude_code` (the local seat, model `haiku`) | the Claude CLI | the scripted stand-in |
   | Bo, `connected` (the second process) | the Claude CLI | the scripted stand-in |
   | Judge, `claude_code` | the Claude CLI | the scripted stand-in |
   | Cy, `a2a` | scripted | scripted |
   | Lin, `human` | B, in the browser | B, in the browser |

   The scripted stand-in is the fake `claude` of
   [tests/runner/scripted.py](../../tests/runner/scripted.py), put first on PATH: it answers each
   turn with a speech written in `scripts/live_proof_debate.py`. Every other part is the
   product's own in both runs: the service and its runners, the seat token, the second process,
   the A2A client, the web app, the three faces.
5. **The debate.** Created through the HTTP API as A and started with both browsers on its room
   page: Ada for, Bo and Lin against, Cy neutral, and a judge; three rounds, web search off.
6. **Two browsers.** Two Chromium instances, each started on its own, each with one context of
   1440x900: one signed in as A, one as B. Both open the room page of the draft (which is its
   lobby) before the debate starts; the lobby moves them into the room when it does. B takes the
   human seat from the People panel and answers the hub's duties from the turn form, in three
   turns. Both follow the debate to its end and read the result.
7. **The three faces on the same debate**, while it runs and after it ends:

   | Face | While it runs | After it ends |
   | --- | --- | --- |
   | HTTP API | `debates.create`, the event stream as B, `debates.pause`, `debates.resume`, `interventions.post` | `result.get` |
   | CLI (`agents-debate --json`) | `debates watch`, `debates say`, `debates pause`, `debates resume` | `result show --format json`, then `debates create` (a draft) |
   | MCP | `tools/list`, `debate_pause`, `debate_intervene`, `debate_get` over stdio; `debate_resume` through `/ad/v1/mcp/` | `debate_events` (the stored feed, all twelve speeches and the end), `debate_result`, then `debate_create` (a draft) over stdio |

   The CLI and the stdio server get A's key by `AGENTS_MEMORY_API_KEY` and the service's address
   by `AGENTS_DEBATE_URL`, the variables the CLI's help names. Each draft is read back over HTTP.
   Each face follows the debate its own way: the CLI's `debates watch` polls `events.list` while
   it runs, the API's stream is read as B, and MCP reads `debate_events` once, after the end.
8. **Memory.** A publishes the result (`memory.publish`), creates the follow-up of the debate
   (`from_debate_id`) and starts it. Both browsers open the follow-up's room and its Memory tab.

Before it ends, the proof stops through the API any debate that still runs.

## Reading the exit

| Exit | Meaning |
| --- | --- |
| 0 | Every clause is true. |
| 1 | A clause is false that this host could have proven, or the run broke (`error.txt` says where). |
| 2 | A tool is missing; its name is printed. |
| 3 | The run came to its end with the local Claude Code seat left out: no debater can log in on this host. |

## What shows each clause

`summary.json` holds one boolean per clause, the bundle's files that show it (`evidence`), what
was skipped (`skipped`) and what the run does not show (`not_proven`).

| Clause in `summary.json` | True when | Shown by |
| --- | --- | --- |
| `two_browsers` | Two members in two browser objects (never one browser, never one member twice), one context of 1440x900 each, both in the room before the first speech, both still there at the end with every accepted speech in the stored order; and the person's speeches came from the turn form, answering a duty | `shots/a-*.png`, `shots/b-*.png` (the live room with the stream and the ledger, the People panel, the result), `shots/b-turn-form.png`, `debate-1.events.json` |
| `local_claude_code_seat` | The probe said a debater can log in, the Claude CLI itself played Ada, and her speeches were accepted | `debate-1.events.json`, `probe.json` |
| `connected_seat_second_process` | Bo's speeches were accepted; the second process's log holds exactly those turns, and the service's own access log shows the seat submitting each of them under its token; its token file is mode 600 | `seat.log`, `serve.log`, `debate-1.events.json` |
| `remote_a2a_seat` | Cy's speeches were accepted; the agent is `healthy`; the server was sent each of Cy's turns, in this debate's own context | `a2a-server.json` (the SDK's version, the binding, every message the server was sent), `debate-1.events.json` |
| `result_document` | The result is `debate-result/1`, and claims, evidence, concessions, open questions and blind spots are each present; `result` holds the counts | `debate-1.result.json`, `shots/a-result.png`, `shots/b-result.png` |
| `second_debate_recalls` | The follow-up's events hold a `memory.recalled` event that names the memory the first debate published | `debate-2.events.json`, `shots/a-follow-up-memory.png`, `shots/b-follow-up-memory.png`, `shots/a-follow-up-turn-form.png` (the follow-up's room in A's browser) |
| `cli` | Every CLI step held: the watch read all twelve speeches and the end; the intervention, the pause and the resume were accepted; the result came back with its schema; the draft was created and read back | `faces/cli.json` (what was called, whether it held, what is kept of the answer), `faces/cli-watch.jsonl` |
| `http_api` | Every HTTP step held: the create, the stream as B (all twelve speeches and the end), the pause, the resume, the intervention (handed to a speaker), the result | `faces/http_api.json`, `faces/http-stream.json` |
| `mcp` | Every MCP step held: the tool list, a pause, an intervention and `debate_get` over stdio, a resume through `/ad/v1/mcp/`, the events read after the end (all twelve speeches and the end), the result, and a draft created and read back | `faces/mcp.json` |

## How to read the bundle

```text
summary.json          each clause, its evidence, skipped, seat_providers, a2a_seat, not_proven, probe
                      and killed (empty unless a process had to be killed at the end)
probe.json            the product's own answer to "can a debater log in?", with its reason
debate-1.events.json  the stored events of the debate, speeches and control alike
debate-1.result.json  the result document
debate-2.events.json  the follow-up's first events, memory.recalled among them
a2a-server.json       what the A2A server was sent, and the agent's state
seat.log              the second process as its clause read it: each turn taken and submitted by then
runner-a2a.log        the second runner: what it offered, what it claimed, the engine's output
serve.log             the service: its access lines, and its own runner's lines
faces/                the three faces' transcripts and the stream's frames
shots/                ten screenshots, five in each browser
error.txt             only when the run broke
```

Start with `summary.json`: a clause that reads `false` names where to look next. `run` repeats
the facts the clauses were computed from (the speeches by seat, what each browser followed, the
second process's turns and the submits the service logged, the server's sends, the recall).
`killed` is empty unless a process had to be killed at the end (it had not stopped a minute after
it was told to): then one line per process, its log and every pid killed with it, itself and all
under it. `secrets_found_and_replaced` is empty unless a secret reached a file; the run then
fails (exit 1) and has rewritten the file.

`seat.log` is kept when the first debate's events are read, so it ends with that debate's turns;
to the end of the run the process logs the follow-up's turn too. `a2a-server.json` is written by
the proof's own process, which also serves the A2A server. `serve.log` and `runner-a2a.log` hold
access lines and runner output only: the product does not log the command a debater is spawned
with, so the bundle holds no spawn record. The debater flags (`--setting-sources ""`, `--tools`,
`--allowedTools`, `--disallowedTools`, `--strict-mcp-config`) are the product's code, which the
proof does not change, and `not_proven` says so in every run.

## The run without a debater login

A debater runs with `--setting-sources ""`, so a login kept only in the Claude CLI's own settings
is not read (ruling F18). When the probe says no debater can log in, the proof still runs
everything else:

- Ada, the judge and Bo's second process are played by the scripted stand-in. `summary.json`
  says who played each seat (`seat_providers`: `scripted`). The product's own records name each
  seat's kind and model wherever a seat is listed (`claude_code`, `haiku` for Ada and the judge):
  the result document and its markdown, the People panel, the faces' answers. Those say what was
  seated, not who played it; `seat_providers` alone says who played it.
- The local Claude Code seat is then **not proven**: `local_claude_code_seat` reads `false`, and
  `skipped` says why, in one line that starts with `SKIPPED: CLAUDE_CODE_OAUTH_TOKEN`.
- The exit is 3, and the same line is printed. The other eight clauses are proven exactly as in a
  run with the login.

The one thing the owner provides is a login a debater can use: `CLAUDE_CODE_OAUTH_TOKEN` (from
`claude setup-token`) or `ANTHROPIC_AUTH_TOKEN`, in the environment of the process that starts
`agents_debate` (here: the shell that starts `scripts/live_proof.sh`, whose environment reaches
the service, both runners and the seat process). With it the probe says a debater can log in, the
CLI plays the three seats, and the exit is 0 when every clause holds.

## What it does not prove

- A second machine. The service, the connected seat's second process and the A2A server all run
  on the host that runs the proof: the second process is a separate process and the A2A server a
  thread of the proof's own process, both on loopback, not other computers.
- A real remote agent behind A2A. The server is a real A2A 1.0 server on the official SDK and the
  product's own client speaks to it, but its speeches are written in the script.
- The Claude CLI on any seat, in a run without the login (the three seats in the table above).
- What each debater was spawned with. The product does not log the command it starts a debater
  with, so the bundle holds no spawn record; the flags are the product's code, which the proof
  does not change.
- Codex: the proof seats no Codex seat, so none is offered or run.
- Feishu: the bridge is not run.
- Chinese and dark screens: both browsers run in English, in the light theme.
- What a model writes. In a run with the login the speeches are the model's: the proof then
  checks that every section of the result is present and that both rooms show one order, not
  which claims were made.

## Unit tests

[tests/test_live_proof.py](../../tests/test_live_proof.py) plays the scripted debate through the
hub's own ledger, and holds what a reader was told (every speech, and the end), the record of an
MCP page of events, the result document's sections, what the stored events say and the scripted
A2A server behind the product's own client;
[tests/test_live_proof_clauses.py](../../tests/test_live_proof_clauses.py) reads facts like a
run's: a clause is false for an empty section, a wrong schema, a missing recall, one member in
both browsers or one browser object for both, and true for a good bundle; the exit is 3 only for
the missing login; and a kill walks down to a debater under the service's runner. Both run
without services (`pytest -q tests/test_live_proof.py tests/test_live_proof_clauses.py`).

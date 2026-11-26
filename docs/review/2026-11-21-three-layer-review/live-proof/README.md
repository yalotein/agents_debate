# The live proof of goal conditions 4 and 5: the evidence of one run

This run proves condition 5, and condition 4 but its local Claude Code seat. Eight of the nine
clauses of its `summary.json` are true. The ninth, `local_claude_code_seat`, is false and
`skipped`: on this host the debater's CLI cannot log in, so the seats it would have played were
played by the script's stand-in. That clause is blocked on the owner
([I-068](../../../issues/README.md)); the records of the run are in its
[changelog](../../../changelogs/2026-11-26-rescue-live-proof.md).

The proof is `scripts/live_proof.sh`, described in
[docs/usage/live-proof.md](../../../usage/live-proof.md). This folder holds the evidence of one
run, taken from the bundle the script wrote outside the checkout: fifteen files are the bundle's
byte for byte, and `serve.log` is the bundle's without two lines (the last section says which).
The files hold no token, password or real hostname; `<token file>` and `<host>` are the script's
own placeholders.

## The run

- **When:** 2026-11-26. The debate the run follows was created at 14:03:44 UTC, started at
  14:03:47, ended at 14:04:12 (three rounds in 24 seconds) and was published at 14:04:16; the
  follow-up was created in the same second. The bundle's files were written at 14:04 UTC (22:04 at
  UTC+8, the host's clock). The run began earlier with its throwaway stack, which the kept files do
  not time.
- **With which script:** the lane's last commit, the same patch the review branch carries as
  `726ba45` (the four commits of the lane are on the review branch as `04b3a9b`, `75598fc`,
  `854f88b` and `726ba45`, each the same patch as its source). None of the files kept here names
  a commit. That this is the one is read from the bundle: `faces/mcp.json` holds the `events` step
  and `summary.json` names the shot `a-follow-up-turn-form`, both of that commit
  (`scripts/live_proof_support.py:51`, `:62`).
- **Where:** one host, on loopback addresses. The service, the seat's second process, the runners
  and the A2A server all ran there.
- **How it ended:** exit 3, the code for a run that came to its end with the local Claude Code seat
  left out. `summary.json` has `error` null and `killed` empty: no process had to be killed, and
  `secrets_found_and_replaced` is empty.

## The files

| File | What it is |
|---|---|
| [summary.json](summary.json) | The script's summary: each clause, the files that show it, `skipped`, `seat_providers`, `a2a_seat`, `not_proven`, `result`, `probe`, `killed`, `run` |
| [serve.log](serve.log) | The service's log: its start on a loopback port, its own runner's one line, its access lines, its shutdown (the bundle's without two lines) |
| [debate-1.events.json](debate-1.events.json) | The stored events of the debate, seq 1 to 79 |
| [debate-2.events.json](debate-2.events.json) | The follow-up's first three events, `memory.recalled` among them |
| [faces/cli.json](faces/cli.json) | The CLI's seven steps |
| [faces/cli-watch.jsonl](faces/cli-watch.jsonl) | The 78 events `debates watch` printed |
| [faces/http_api.json](faces/http_api.json) | The HTTP API's six steps |
| [faces/http-stream.json](faces/http-stream.json) | The types of the 119 frames the event stream sent to B |
| [faces/mcp.json](faces/mcp.json) | MCP's nine steps |
| `shots/` | Seven screenshots: `a-live-room`, `b-live-room`, `b-turn-form`, `a-result`, `b-result`, `a-follow-up-memory`, `b-follow-up-memory` |

The transcripts keep the first 2,000 characters of an answer (`scripts/live_proof_debate.py:162`),
so a long answer in them is cut.

The bundle holds eight files that are not here; `summary.json`'s `evidence` names some of them:
`probe.json` (its answer is also in `summary.json`'s `probe`), `seat.log`, `a2a-server.json`,
`runner-a2a.log`, `debate-1.result.json`, and three screenshots (`a-people`, `b-people`,
`a-follow-up-turn-form`). Where a clause's row below names such a file, it says so.

## Who played each seat

| Seat | Kind and model, as the product records them | Who played it in this run |
|---|---|---|
| Ada (support) | `claude_code`, `haiku` | the scripted stand-in (`seat_providers.local`) |
| Bo (oppose) | `connected` | the scripted stand-in, in the second process (`seat_providers.connected`) |
| Cy (neutral) | `a2a` | the scripted A2A server (`a2a_seat`) |
| Judge | `claude_code`, `haiku` | the scripted stand-in (`seat_providers.judge`) |
| Lin (oppose) | `human` | B, in the browser |

The stand-in is the fake `claude` of `tests/runner/scripted.py`, put first on PATH
(`docs/usage/live-proof.md:67-71`). The product's own records name each seat's kind and model
wherever a seat is listed: the faces' answers (`kind: claude_code`, `model: haiku` for Ada and the
judge), the People panel of `shots/b-turn-form.png` ("LOCAL AGENT haiku") and the two result
screens. Those say what was seated, not who played it; `seat_providers` alone says who played it.

## What shows each clause

Every count below was read in the files of this folder.

| Clause | In `summary.json` | Files in this folder | What they show |
|---|---|---|---|
| `two_browsers` | true | `summary.json` (`run.browsers`, `run.human`), `shots/a-live-room.png`, `shots/b-live-room.png`, `shots/b-turn-form.png`, `debate-1.events.json` | Two members in two browser objects, one context of 1440x900 each, both in the room before the first speech (`before` 0) and still there at the end with all 12 speeches in the stored order (`seen` 12, `order` true). Both screenshots show the same room at 00:00:09 of round 1 with "2 HERE": A's with Pause and Stop, B's with its turn form open. B answered the hub's duties from the turn form: three speeches (seq 35, 49, 67), one answer (seq 51, `question.answered`) and two moves (`run.human`). |
| `local_claude_code_seat` | **false, skipped** | `summary.json` (`skipped`, `probe`, `seat_providers.local`) | **Not proven.** The product's own probe says a debater cannot log in on this host (`probe.ready` false). `skipped` holds the line the script printed, which starts `SKIPPED: CLAUDE_CODE_OAUTH_TOKEN`. The stand-in played Ada (`seat_providers.local`: `scripted`). |
| `connected_seat_second_process` | true | `summary.json` (`run.connected`), `serve.log`, `debate-1.events.json` | A second process took Bo's seat with `agents-debate seat --agent bo-box --provider claude_code --seat-token-file <token file>`; its token file was mode 600. The service's own access log shows the seat submitting three turns under its token (`serve.log:183`, `:205`, `:225`: `POST /ad/v1/w/me/turns/<id>/speech`, each answered 200), and their ids are Bo's three accepted speeches (seq 31, 44, 63). The stand-in answered in that process too (`seat_providers.connected`: `scripted`). `seat.log`, which `summary.json` also names, is not in this folder. |
| `remote_a2a_seat` | true | `summary.json` (`run.a2a`, `a2a_seat`), `debate-1.events.json` | Cy's three speeches were accepted (seq 27, 39, 72), each with its footer parsed (`ledger_parse` `ok`). The agent was `healthy`, and the server was sent three messages in this debate's own context (the debate's id and Cy's seat); the three message ids are the ids of Cy's three turns. The server is a real A2A 1.0 server on the official SDK (`a2a-sdk` 1.3.1, HTTP+JSON on loopback) whose speeches are written in the script: `a2a_seat` is `scripted`. `a2a-server.json` is not in this folder. |
| `result_document` | true | `summary.json` (`result`), `shots/a-result.png`, `shots/b-result.png`, `debate-1.events.json` (seq 77 and 78), `faces/cli.json`, `faces/mcp.json` | The debate ended after three rounds (`debate.completed`, reason `max_rounds`) and its result is `debate-result/1` with claims 5, evidence 5, concessions 1, open questions 1 and blind spots 4 (`result`). Both browsers show the report with its sections: the verdict, the claim map, the evidence, the concessions, the unanswered attacks, the open questions, the blind spots and the transcript. The CLI's `result show` and MCP's `debate_result` both answered `debate-result/1`. The result document itself (`debate-1.result.json`) is not in this folder. |
| `second_debate_recalls` | true | `debate-2.events.json`, `debate-1.events.json` (seq 79), `shots/a-follow-up-memory.png`, `shots/b-follow-up-memory.png` | A published the result (`memory.published`, seq 79) and made the follow-up. The follow-up's `memory.recalled` event has status `ok` and names the publication of the first debate (its `investigations[0].id` is the first debate's id), with five lines of it and two carried items (B1 contested, Q2 unanswered). Both browsers show the follow-up's room, "Follow-up to: Should the team split its test suite?", on its Memory tab with the first debate. |
| `cli` | true | `faces/cli.json`, `faces/cli-watch.jsonl` | Seven steps, each held: `debates say`, `debates pause`, `debates resume`, `debates watch` (78 events, seq 1 to 78: all 12 speeches, then `debate.completed`), `result show --format json` and `debates create`, the six calls each with exit 0, and the draft read back over HTTP. |
| `http_api` | true | `faces/http_api.json`, `faces/http-stream.json`, `serve.log` | Six steps, each held: the create (`serve.log` shows the `POST` answered 201), `debates.pause` (200), `debates.resume` (200), an intervention (queued), the event stream read as B (119 frames: all 12 speeches, `result.ready`, and `debate.completed` last), the result. |
| `mcp` | true | `faces/mcp.json` | Nine steps, each held: `tools/list` (22 tools), `debate_pause`, `debate_intervene` and `debate_get` over stdio; `debate_resume` through `/ad/v1/mcp/`; `debate_events` over stdio after the end (78 items: all 12 speeches, then `debate.completed`); `debate_result` (`debate-result/1`); `debate_create` (a draft) read back over HTTP. |

The three faces steered one debate. `debate-1.events.json` holds three `control.paused`, three
`control.resumed` and three `intervention.posted` events, one of each per face; the three
interventions were all delivered to Cy's turn (seq 24 to 26), and their texts name the HTTP API,
the command line and MCP.

`summary.json`'s `run.connected.served` is a sorted list of ids (`scripts/live_proof_support.py:177`),
so its order is not the order of the run.

The script's own readers were run on the copied files for these records: `exit_code` on
`summary.json` answers 3, `document_holds` on its `result` and `told` on the watch and on the MCP
page answer true, and every step of the script's `STEPS` reads `ok` in the three transcripts
(`scripts/live_proof_support.py:48-52`).

## What this run does not prove

These are the nine lines of `summary.json`'s `not_proven`, each with its row on the
[board](../../../issues/README.md).

- **The local Claude Code seat.** The stand-in played Ada; the clause is false and skipped. The
  owner provides the login (I-068).
- **The connected seat's second process on the real CLI.** The stand-in answered in it too
  (I-069).
- **The judge on the real CLI.** The stand-in wrote the verdict (I-070).
- **A second machine.** The service, the second process and the A2A server all ran on one host
  (I-060).
- **A real remote agent behind A2A.** The server's speeches are scripted (I-071).
- **What each debater was spawned with.** The product does not log the command it starts a
  debater with, so the bundle holds no spawn record; the flags are the product's code, which the
  proof does not change (I-072).
- **Codex.** The proof seats no Codex seat, so none is offered or run (I-028).
- **Feishu.** The bridge is not run (I-033).
- **Chinese and dark screens.** Both browsers ran in English, in the light theme (I-073).

The run also does not show the exit-2 path, since every tool the proof needs was present.

## How this folder was made

- **Taken, 16 files:** nine text files and seven screenshots, about 1.9 MB. Fifteen were compared
  with the bundle byte for byte. `serve.log` is the bundle's 326 lines without two, its lines 19
  and 70, each the access line of a web font file the app loads (`GET /assets/`, a
  `space-grotesk-` font with the build's hash in its name): that file name reads as a key to the
  redaction scan the records go through. Nothing else differs, and every line of this copy is the
  bundle's own; a line the bundle numbers after 70 is two lower here.
- **Read before copying.** A search of the nine text files for `Bearer` and `key` finds no line.
  `token` is on six lines, and none holds a value: three in `summary.json` name the environment
  variable `CLAUDE_CODE_OAUTH_TOKEN` in the product's own message, two are the seat's command
  (`--seat-token-file`, `<token file>`), and one is `serve.log:10`, the access line of the route
  that minted the seat's token. A path under a user's home folder, a temporary folder, the host's
  name and the names of the checkouts appear on no line.
- **Screenshots.** Each of the seven was opened before it was copied. They show the web app only:
  the debate's seats by name and kind, the team's letter and a two-letter avatar; no address bar,
  account, token or host name.
- **Records.** Written on 2026-11-26 on `726ba45`. The whole bundle stays outside the checkout;
  this folder is the part of it the repository keeps.

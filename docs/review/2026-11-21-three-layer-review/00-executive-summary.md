# 00 · Executive summary

**Score: 4.85 / 10** (seventeen roles; 4.5 after the critic's corrections).
`AD/` = agents_debate @ `f6d2a8d`. `AM/` = agents_memory @ `5677bdf`.

## Verdict per layer

| Layer | Where | State | Score range |
|---|---|---|---|
| Memory | AM | **Built and sound.** Its gate passes (1,060 database tests, 90% coverage). Accounts, sessions, teams, invites, keys and row-level security exist. Three real bugs sit on documented paths, and operations fail quietly | 6.2 to 6.6 (4.6 for the Workbench look) |
| Discussion | AD | **Runs, but does not do what the purpose asks.** A local debate between Claude Code sessions works. Speeches are free text; nothing forces an answer to an attack; the result is a transcript plus a template | 3.0 to 5.4 |
| Information exchange | nobody | **Does not exist.** No remote agent and no second person can join a debate. The only agent-to-agent code is a private dialect in AM whose one peer is a test fixture | 3.6 |
| The seam, debate to memory | both | **Refused at documented defaults.** When forced to work it stores the wrong things: a template as decided, speech fragments as findings | 4.0 |

The purpose has four verbs. Against each:

- **Invoke different user agents.** One agent product per debate, and only Claude Code is safe to run. Codex has a shell and was not tested.
- **Connect them through agent-to-agent communication.** Not built.
- **Cross-examine to uncover blind spots and gaps.** Not built. Claims, rebuttals and concessions are not data, so nothing can list what was never answered.
- **A vetted understanding.** Not produced. With no model key, which is the intended setup, the conclusion is a list of first lines.

## What is good and should be kept

- AM's store: scoped SQL with bound parameters, idempotent appends, row-level security rehearsed in every gate run, one registry that generates 26 tools on four surfaces.
- AD's process control: a hung, noisy or crashing CLI child is contained (own session, process-group kill, output cap, environment allow list).
- AD's prompt boundary: every piece of untrusted text is wrapped in a random per-call marker.
- AD's link checker cannot be turned against internal hosts.
- Both READMEs are honest about what does not work.

## Top ten, in the order to fix them

| # | Root cause | Severity | Proof | Fix size |
|---|---|---|---|---|
| 1 | RC-01 Credentials in git history, rotation never confirmed | Critical | CI `secrets` job | Owner: one hour at two provider consoles, then a 3-line baseline |
| 2 | RC-07 A debater can read files outside its sandbox | Critical | R10, run | 3 flags, 1 pinned test, 1 canary script |
| 3 | RC-02 The fourth human interruption ends a debate | Critical | R12, run | about 10 lines and 1 test |
| 4 | RC-03 The branch is red: 24 failing tests, 3 of 5 CI jobs | High | R1, run | about 15 files, half a day |
| 5 | RC-04, RC-05 A dead CLI yields a "completed" debate that reports success | High | executed by the reviewer | about 60 lines, 3 tests |
| 6 | RC-11 Debate memory is refused at defaults and says only "Failed to connect" | High | R3, run | stop-gap 20 lines; real fix is Wave 8 |
| 7 | RC-13, RC-14, RC-16 The conclusion is a template, it is stored as decided, and a debate recalls itself | High | R4, run | stop-gap 40 lines; real fix is Waves 3 and 7 |
| 8 | RC-40 An encoded `?` or `#` walks past the memory gateway's deny rules | High | R11, run | about 15 lines, 6 probes added to the tests |
| 9 | RC-19, RC-31 No remote agent and no second person can join a debate | High | R6, R8 | the rebuild: Waves 4, 5, 6 and 9 |
| 10 | RC-17, RC-32 No claim ledger, so no cross-examination and no blind spots | Medium today, the purpose itself | reading | Wave 7, about 1,500 lines |

Rows 1 to 8 need no design decision. Rows 9 and 10 are the product.

## The direction

All three design judges chose the same base: **the debate product becomes a tenant of
the memory platform.** AD gets no account system of its own. It uses AM's accounts,
sessions, teams and keys; keeps its debates in its own schema in the same Postgres,
behind row-level security; records every debate as an append-only event stream that
any number of browsers, terminals and agents can follow; and offers seats of five
kinds (local Claude Code, local Codex, a remote agent over A2A 1.0, an agent that
connects in and pulls its turns, a person). One capability registry generates the
HTTP routes, the CLI commands and the MCP tools, so the three cannot drift, and the
web app is built on the same routes. Memory is reached only through AM's front door.

## One line per role

| Role | Score | What it would do first |
|---|:---:|---|
| Purpose architect | 4.4 | Run the documented memory check against AM 0.3.1; land the identity fix |
| User journey | 4.4 | Make the judge a debater-CLI seat so the default debate ends in a synthesis |
| Attacker | 4.6 | Turn the debater's block list into an allow list and pin the command line in a test |
| Discussion layer | 4.6 | Speech contract v2: prose plus a parsed footer of claims and replies |
| Information exchange | 3.6 | A per-seat provider, then one round with a remote stub peer as a passing test |
| Memory fit | 4.0 | A real-database test of the debate's memory path |
| Bilingual user | 5.2 | Send the chosen language with every Workbench request (two lines) |
| Debate interfaces | 3.6 | Fix the failing CLI tests and the exit-0 typo before any redesign |
| Memory interfaces | 6.3 | One error envelope on every surface (about 20 lines) |
| Debate GUI | 3.0 | Agree five target pages; ship the three small fixes that stop harm today |
| Memory Workbench | 4.6 | Fix the double render; agree the token sheet before rebuilding a screen |
| Debate code quality | 4.8 | Make the gate green, then make a failed CLI call raise |
| Memory code quality | 6.3 | Health probes never rate-limited; the shared bucket off by default |
| Debate security | 5.4 | Rotate the credentials; run the read canary on a real debater |
| Memory security | 6.6 | Close the encoded-character hole in the gateway policy |
| Debate testing | 4.8 | One test that sends ten interruptions into a 3x5 debate |
| Memory operations | 6.2 | The retention job gets its settings and fails loudly without them |

## Effort

From the [rescue plan](../../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
Estimates, not measurements.

| Bucket | Waves | What it buys | Rough effort |
|---|---|---|---|
| Stop the harm | 0, 1 | Rotated credentials, a green and honest PR #2, a sandbox that holds | 1 hour for the owner, 2 days |
| Harden the base | 2 | A memory platform fit to carry a second product | 3 days |
| One engine, one service | 3, 4 | The duplicate stacks deleted; accounts, workspaces and three generated faces | 9 days |
| Shared live debates | 5, 6 | Rooms that several people follow at once; the new web app | 15 days |
| The purpose itself | 7, 8, 9 | Cross-examination and a vetted result; memory through the front door; remote agents | 10 days |
| Bridges and polish | 10 | Feishu as a client, a container that runs, the Workbench restyled, Chinese guides | 6 days |

About 45 working days for one developer; about seven calendar weeks when the waves
that can run side by side do.

## What not to do yet

- Do not extend the Streamlit GUI beyond the Wave 1 safety fixes. It is replaced.
- Do not build accounts or tokens in AD.
- Do not add a model API key surface for the judge.
- Do not enable Codex seats until its read canary is refused on the runner.
- Do not write a contract test for the direct database path to memory; that path goes away.
- Do not restyle the Workbench or rename AM's package before the seam is an HTTP contract.

The full list with reasons closes [40-remediation-plan.md](40-remediation-plan.md).

## Decisions the owner must take

Seven, each with a default the plan already uses: identity source (reuse AM), Feishu
(keep as a client bridge), who publishes a result to memory (a host), documentation
language (English plus three Chinese guides), web search for debaters (on, inside the
allow list), Codex seats (off until proven), and the leaked credentials (rotate
first). They are table D1 to D7 in the rescue plan.

# Release Notes — v0.2.0

**Date**: not yet. This is a release candidate, prepared on 2026-11-30; nothing is tagged, released or merged, and the scope, the number and where the tag points are the owner's to confirm.
**Tag**: none yet. **Where this version lives**: until the tag is published, the branch `review/2026-11-21-three-layer-review`; a plain clone gives `main`, which is still 0.1.0. [Try it](#try-it) says how each is cloned.

## Highlights

0.1.0 was a debate you ran on your own machine, with a GUI, a terminal and Feishu bots. 0.2.0 is a debate service a team shares: debates are rows in a store, people sign in with their agents_memory account, and a runner plays the agent CLIs. Each line below says what is new since 0.1.0. The full account, change by change, is in [`CHANGELOG.md`](../CHANGELOG.md).

- 🗣️ **A debate your team shares** — two or more people follow the same live room from their browsers, and the stream resumes after a reload. Anyone in the workspace may send a comment to the room or a question to one seat; it reaches that seat at its next turn and never cuts a speech off. The host pauses, resumes and stops. A member takes a human seat and writes from the browser.
- 📄 **A result you can read and act on** — every debate ends in a result document (`debate-result/1`): each seat's final position, the claim map (agreed, contested, unanswered attacks, unexamined, conceded), the evidence table (each source reachable, grounded, contradicted or not checked), the open questions, the blind spots, the dissent and the judge's synthesis with its confidence. When the judge writes no readable verdict, the result says "no synthesis" and why. 0.1.0 gave a conclusion and a transcript.
- 🔌 **The same capability on the HTTP API, the CLI and MCP** — all three are generated from one registry, so an MCP client, a script or a terminal can create, follow, steer and read a debate as the web app does. A parity test holds the three faces together.
- 💺 **Four kinds of seat in one debate** — a Claude Code seat the runner plays; an agent CLI on another machine or in another process, seated with a token (`agents-debate seat`); a remote agent over A2A; and a human seat.
- 🔒 **Debaters that stay in their sandbox** — each agent CLI runs in a scratch folder on an allow list of tools, with none of the operator's MCP servers, settings, hooks or permission rules, and a read canary at start must be refused. There is no model API key anywhere in the product.
- 🧠 **Memory through the front door** — a host publishes a finished debate once, with their own credential; a follow-up carries its parent's open items, and the report shows the line of debates. Recall at start comes through agents_memory's HTTP API too, fenced and labelled as unverified, and nothing is written to memory until a host publishes.
- 💬 **Feishu, as a bridge** — one debate in one group, through a bridge that is a client of the service. A workspace owner binds each sender to an account, so a message speaks as that account and the service's own host check decides.
- 🌏 **One language everywhere, two themes, any screen** — the API's errors, the CLI, MCP and the web app all answer in English or in Chinese, where 0.1.0's bilingual GUI covered its own screens; the web app has a light and a dark theme and a phone layout.
- 🛠️ **A local gate and two images** — `bash scripts/gate_local.sh` is the gate (this repository has no CI; the workflow file under `.github/workflows/` is kept for reference); `Dockerfile` builds an API image with the web app and a runner image with the pinned Claude Code CLI.

Codex is written and seated under a verdict, but it is not a highlight: a Codex seat runs only where a read canary on its host prints REFUSED, and no host has printed it ([I-082](issues/README.md)).

The live runs behind the first and the fifth line are on trees earlier than this candidate's: the live proof is of 2026-11-26, with a scripted stand-in in the local Claude Code seat, and the live read canary printed REFUSED on 2026-11-21 and INCONCLUSIVE on 2026-11-28; [Known open items](#known-open-items) says what ran on which tree.

## Try it

**Where this version lives.** Step 2's clone, as the [README's quick start](../README.md#-quick-start) gives it, fetches the repository's default branch, `main`, which is still 0.1.0 and carries this version only once the owner merges the release branch into it. A reader of the published tag clones that instead: `git clone --branch v0.2.0 https://github.com/yalotein/agents_debate.git` checks out the tag's commit into a folder named `agents_debate`, as the plain clone does, with `HEAD` detached (`git clone --help`: `--branch` also takes tags and detaches `HEAD` at that commit). Until the tag is published, the candidate is the branch `review/2026-11-21-three-layer-review`: `git clone --branch review/2026-11-21-three-layer-review https://github.com/yalotein/agents_debate.git` checks that branch out, and gives the candidate's commits once the branch is pushed with them; when these notes were written its head on GitHub was `24c7cee`, the commit before the candidate's, by this checkout's remote-tracking ref. From the tag or from the branch, the steps are the README's quick start, as they stand. Each command was read against the file or the program it names when these notes were written, the two clone commands against `git clone --help`; none was run for them.

**Prerequisites**

- **[agents_memory](https://github.com/yalotein/agents_memory)**, installed, migrated and started first. It is required: it provides the accounts, the sign-in, the Postgres database that hosts this product's schema, and shared memory. There is no standalone mode. This candidate runs only against that repository's rescue branch `rescue/2026-11-21-memory-hardening`, the branch of [its pull request #16](https://github.com/yalotein/agents_memory/pull/16): no released version of agents_memory carries what it needs. Which changes, and why, is under [Upgrade & compatibility](#upgrade--compatibility-from-010).
- **Python 3.13+**, and **Node 20.19+ with pnpm** for the web app (for the web unit tests, 22.22+, 24.15+ or 26+): the locked build tool (`vite`) declares Node `^20.19.0 || >=22.12.0`, and `jsdom`, which the same install brings in for the web unit tests, declares Node 20 unsupported (`^22.22.2 || ^24.15.0 || >=26.0.0`).
- The **Claude Code CLI** installed and logged in: it plays the debaters and the judge. No model API key is needed. A debater does not read a login kept only in Claude Code's settings: put `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the environment of the runner or seat process, or log in with a `claude login` that is not kept in Claude settings, as step 3 of What a 0.1.0 user must do says under [Upgrade & compatibility](#upgrade--compatibility-from-010) ([I-068](issues/README.md)).
- **Where it is shown:** on macOS with CPython 3.14 alone. No run of the local gate on Linux, or on Python 3.13, the floor, is recorded for this tree ([Where the gate has run](#known-open-items)). Both images run that platform, Python 3.13 on Alpine, which no recorded run shows ([I-037](issues/README.md)).

```bash
# 1. Install, migrate and start agents_memory FIRST (required: Postgres + platform API)
#    Follow https://github.com/yalotein/agents_memory — ensure Postgres has agents_memory
#    migration 0026+ applied and the platform API answers at AD_PLATFORM_URL (default http://127.0.0.1:8009).
#    This version also needs recall_investigation's `with_items` argument: deploy agents_memory's
#    branch rescue/2026-11-21-memory-hardening (the branch of pull request #16); no release of
#    agents_memory carries what this version needs.

# 2. Clone and install agents_debate, and build the web app
git clone https://github.com/yalotein/agents_debate.git
cd agents_debate
pip install -r requirements.txt
pnpm -C web install --frozen-lockfile && pnpm -C web build

# 3. Verify the debater engine. Its login is probed by one sandboxed call when a debate starts;
#    `claude auth status` reads settings a debater never loads.
claude --version

# 4. Generate secrets, point AD_PG_ADDR / AD_PLATFORM_URL at agents_memory, and provision/migrate once
./scripts/gen_secrets.sh
$EDITOR secrets.env                    # set AD_PG_ADDR and AD_PLATFORM_URL if not defaults
source scripts/secrets.sh
AM_PG_OWNER_DSN='postgresql://<owner>:<password>@127.0.0.1:5432/agents_memory' \
    agents-debate provision
agents-debate migrate

# 5. Start the API and a runner, then verify with doctor
agents-debate serve --with-runner      # loopback only: http://127.0.0.1:8010
# In another shell (after signing in with `agents-debate auth login` or setting AGENTS_MEMORY_API_KEY):
agents-debate doctor
```

Then open **http://127.0.0.1:8010**, sign in with your agents_memory account, type the question and start the debate. The first account is made on the agents_memory side: this product keeps no accounts of its own and has no sign-up (a workspace owner adds each member), and these notes do not cover that step. What each command names, as it was checked:

- `pip install -r requirements.txt` installs this package editable with its `server` and `dev` extras, which puts `agents-debate` on the path.
- `pnpm -C web build` is the web app's build script and writes `web/dist`, which `agents-debate serve` serves.
- `./scripts/gen_secrets.sh` is executable in the checkout and makes `secrets.env`; `scripts/secrets.sh` reads that file from the checkout's root and exports the settings, building the three role connection strings from `AD_PG_ADDR`.
- `agents-debate provision` reads `AM_PG_OWNER_DSN` (or asks for it) and creates the database roles and the schema; `agents-debate migrate` applies the migrations.
- `agents-debate serve --with-runner`, `agents-debate migrate` and `agents-debate doctor` are commands of the CLI as its help lists them.
- The README's block does not say in which Python to run steps 2, 4 and 5. Run them inside a virtual environment (`python3 -m venv .venv && . .venv/bin/activate`), as the installs of [ENVIRONMENT.md](../ENVIRONMENT.md) and [docs/DEPLOYMENT.md](DEPLOYMENT.md) do: a Python that marks itself externally managed (PEP 668), as Homebrew's and the system Python of recent Debian and Ubuntu releases do, refuses `pip install` outside one.
- Step 1 names the platform this version needs: migration 0026 and `recall_investigation`'s `with_items` argument. The migration number alone is not the test: against a platform without `with_items` every memory call fails closed with `MEMORY_CONTRACT_MISMATCH`. No released version of agents_memory carries them, so the platform comes from the branch named under [Upgrade & compatibility](#upgrade--compatibility-from-010) until its pull request is merged. agents_memory's own README was not read from this repository.

Without the service, one debate still runs in the current process on the same engine: `python examples/quick_start.py --confirm-live --provider claude_code`. It reaches no store and no memory. From a signed-in terminal, `agents-debate run "topic" --seat NAME:STANCE:claude_code ...` creates a debate, starts it, follows it, prints its result and publishes it to memory unless `--no-publish` is given; see [docs/api.md](api.md).

## What's inside 0.2.0

| Part | Where it lives | What it is |
|---|---|---|
| The engine | `agents_debate/engine/`, `agents_debate/protocol/`, `agents_debate/agents/`, `agents_debate/providers/`, `agents_debate/citations/`, `agents_debate/net/`, `agents_debate/core/`, `agents_debate/prompts/`, `agents_debate/utils/` | The LangGraph state machine (stages, speaker order, termination, the judge), the speech footer and the claim ledger, the evidence states, the result document and its Markdown, the Claude Code and Codex providers, the child-process runner and its allow list, the citation checks, the one egress guard; the helpers the engine, the service and the runner share: the link checker, the tokens of a title match, the sanitized failure diagnostics, the fence of untrusted text in an instruction, the terminal display helpers and the archive reader |
| The service | `agents_debate/faces/`, `agents_debate/service/`, `agents_debate/identity.py`, `agents_debate/memory.py`, `agents_debate/web_session.py`, `agents_debate/errors.py` | The HTTP API, the CLI and the MCP server, generated from one registry of 51 capabilities; the event stream; the capabilities themselves; who is calling, asked of agents_memory; the memory front door; the browser session; the one error catalogue |
| The store | `agents_debate/db.py`, `agents_debate/provision.py`, `agents_debate/migrate.py`, `agents_debate/migrations/` | The tenant store in agents_memory's database: eight migrations (`0001` to `0009`), each with a rollback twin, behind row-level security |
| The runner | `agents_debate/runner/` | Claims queued debates with a lease, stores each accepted speech with a snapshot, resumes after a lost runner, and starts the debater CLIs in their scratch folders |
| The Feishu bridge | `agents_debate/bridges/`, `agents-debate bridge feishu` | A client of the service that follows one debate into one group |
| Remote seats | `agents_debate/providers/a2a.py`, `agents_debate/service/card.py` | A remote agent over A2A's HTTP+JSON binding, its Agent Card pinned and checked |
| The catalogues | `agents_debate/i18n.py`, `agents_debate/locales/`, `web/src/locales/` | Every user-visible string in English and Chinese, for the server (three files per language, read through `i18n.py`) and the web app (five) |
| The web app | `web/` | Vue 3, TypeScript, Vite, Pinia, vue-i18n, Tailwind and Reka UI; its API types are generated from `/openapi.json`; built by `pnpm -C web build`, served by `agents-debate serve` |
| Import | `agents_debate/import_archive.py`, `agents-debate import-archive` | Loads the JSON archives of 0.1.0 as ended debates |
| Operations | `scripts/`, `Dockerfile`, `docker-compose.yml`, `deploy/agents-debate.service.example`, `config/secrets.env.example` | The local gate and its tier-2 stack, the pre-push hook, the secret tools, the container scan, the artifact check, the live proof, the demo recorder; the two images; the systemd unit; the settings template |
| Tests | `tests/` ([the index](../tests/README.md)) | Tier 1 runs without services; tier 2 needs a real Postgres, agents_memory and the built web app |
| Documents | [docs/](README.md) | The user guide, the API, deployment, secrets, the Feishu bridge, the live proof, the architecture |

The wheel ships the engine, the service and the runner (`pip install agents-debate[server]`). The web app is built from a source checkout and is in the Docker image. The source archive carries no tests.

## Upgrade & compatibility from 0.1.0

0.2.0 breaks how 0.1.0 was run. Read this before upgrading.

**The Streamlit GUI is gone.** The web app in `web/` is the only GUI. It is built from a source checkout and served by `agents-debate serve` at http://127.0.0.1:8010; there is no `streamlit run` any more.

**The Feishu bots are gone.** A group no longer holds two to four bots that debate on their own. `agents-debate bridge feishu --debate ID` follows one debate into one group as a client of the service, with a key a workspace owner issues, and a workspace owner binds each sender to an agents_memory account (`agents-debate bridges bind`). The bridge has been tested against a local stand-in for Feishu only; the check in a live group has not been made ([I-033](issues/README.md)). The steps are in [docs/usage/feishu-bridge.md](usage/feishu-bridge.md).

**A service, a store and agents_memory are required.** There is no standalone mode: `agents-debate serve`, `agents-debate runner` and `agents-debate doctor` exit with a clear error when agents_memory or its database is unreachable. Debates are rows of schema `agents_debate` in agents_memory's Postgres, so the database is provisioned and migrated once (`agents-debate provision`, `agents-debate migrate`). People sign in with agents_memory accounts; this product keeps no accounts of its own and offers no sign-up.

**Which agents_memory.** This candidate was built and tested against agents_memory's rescue branch `rescue/2026-11-21-memory-hardening`, the branch of [its pull request #16](https://github.com/yalotein/agents_memory/pull/16), open and not merged when these notes were written. No released version of agents_memory carries the changes it needs, among them the rule that a labelled source attaches to the finding of its label (migration 0026) and the `with_items` argument of `recall_investigation`; against a platform without that argument every memory call fails closed with `MEMORY_CONTRACT_MISMATCH`. Deploy agents_memory from that branch (the commit its last recorded gate ran on is `4a980994`) or from `main` after that pull request is merged, and deploy it first. That the pull request is open and that no released version carries these changes is the handoff's record: GitHub and agents_memory's releases were not read for these notes. Details are in [docs/agents_memory_integration.md](agents_memory_integration.md).

**The runner image.** 0.1.0 shipped one image, a shell for the old GUI with no CLI for debaters. 0.2.0's `Dockerfile` builds two: `docker build -t agents-debate .` gives the API with the built web app and no agent CLI; `docker build --target runner -t agents-debate-runner .` gives the runner with the pinned native Claude Code CLI, which opens no port and reads `AD_RUNNER_DSN` and a headless CLI login at run time. `docker-compose.yml` runs both. Both images run Python 3.13 on Alpine (`python:3.13-alpine`), a platform on which no run of the local gate is recorded for this tree ([Where the gate has run](#known-open-items)). No test or script starts the API image: it is built and scanned only. The gate's own scan of the two images was not run on the candidate's tree, and the runner image was not run on it: see [I-089](issues/README.md) under Known open items.

**What a 0.1.0 user must do**

1. Install, migrate and start agents_memory first, from the branch named above.
2. Update agents_debate and build the web app: `pip install -r requirements.txt`, then `pnpm -C web install --frozen-lockfile && pnpm -C web build`.
3. Give the debater's CLI a login it can read. A debater runs with `--setting-sources ""`, so a login kept only in Claude Code's settings is not read. Put `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) or `ANTHROPIC_AUTH_TOKEN` in the environment of the runner or seat process, or log in with a `claude login` that is not kept in Claude settings. `claude auth status` is not a check for this.
4. Make the settings: `./scripts/gen_secrets.sh`, edit `secrets.env` if agents_memory is not at the defaults, `source scripts/secrets.sh`, then `agents-debate provision` and `agents-debate migrate`.
5. Start `agents-debate serve --with-runner` for one machine (loopback only), or the API and the runner as separate processes or services (`agents-debate serve`, `agents-debate runner`, the two images, or the systemd unit in `deploy/`).
6. Load the debates worth keeping: `agents-debate import-archive PATH` turns each 0.1.0 JSON archive (`outputs/debate_*.json`) into an ended debate of a workspace. The Python API now returns its result and writes no file.
7. Decide what becomes of the memory 0.1.0 wrote. 0.2.0 does not read it: the findings 0.1.0 stored under tenant `agents_debate` stay in agents_memory's database untouched and unseen, so no debate recalls them and the Memory tab shows none of them. The owner moves them once, as the database owner, with the statement under [Rows written by the removed direct path](agents_memory_integration.md#rows-written-by-the-removed-direct-path) in the integration guide, or leaves or drops them.
8. Drop what no longer exists: the variable `AGENTS_MEMORY_DSN` and the sibling `agents_memory` package do nothing (memory is reached over HTTP at `AD_PLATFORM_URL` with the signed-in caller's credential); the legacy CLI modes (`agents-debate legacy`), `run.sh` and the terminal human agent are gone; a repository `.env` is read by the two Python examples alone and names one variable, `DEBATE_DEBUG`.
9. Replace CI with the local gate: `bash scripts/gate_local.sh`, or `--tier 2` with services; `git config core.hooksPath scripts/hooks` installs the pre-push hook that runs it.

A deployment made from an earlier build of this branch, before migrations `0008` and `0009` existed, runs `agents-debate migrate` again before the upgraded build starts; a 0.1.0 installation has no store yet and step 4 covers it.

**The Python API's settings.** `DebateOrchestrator` stays, and still runs a debate in the current process on an agent CLI, with no store and no memory; the first call asks the read canary. Its configuration refuses unknown fields, and 0.1.0's are gone: on `DebateConfig`, `ai_provider`, `model`, `api_key`, `memory`, `flow_control`, `shuffle_speakers`, `shuffle_seed` and `enable_research`; on `TerminationConfig`, `consensus_threshold`, `convergence_threshold`, `idle_rounds` and `enable_early_termination` (it keeps `max_rounds` and gains `early_stop`); on `AgentConfig`, `temperature` and `is_human` (a human is now a seat of kind `human`, answered through the service); and the classes `MemoryConfig` and `FlowControlConfig`. Structured output and the research report before a speech went with the model API they ran on: a speech now carries a JSON footer, and research is the debater CLI's own web search. The configuration also caps what 0.1.0 took as it came: on `DebateConfig`, `timeout` at most 600 seconds, the topic at most 2,000 characters and the brief (`description`) at most 20,000; at most 8 seats; on `AgentConfig`, a name of at most 80 characters, a role of 3,000, a model of 200 and a system prompt or system rules of 12,000; names unique, whatever their case, and none of them `human`, `judge`, `moderator` or `system`, the names the engine writes its own lines under. `DebateOrchestrator` takes `config` and `provider_type` alone: 0.1.0's keyword arguments `use_provider_agent`, `message_gateway`, `feishu_chat_id`, `feishu_bot_manager`, `bot_name_mapping` and `post_speech_delay` are refused with a `TypeError`.

**What carries over.** The two examples, `examples/quick_start.py` and `examples/run_provider_debate.py`. The old JSON archives import as above. `WorkspaceConfig` keeps its three fields (background documents, reference links, initial facts) and now caps them: 20 documents of 40,000 characters, 50 links of 2,048 and 50 facts of 4,000. The memory 0.1.0 wrote is not read by 0.2.0 as it stands: step 7 says what becomes of it.

## Known open items

No live proof ran on this candidate's own commits: the live proof's last run is of 2026-11-26, with the script of `726ba45`, on a tree before the candidate's. The gate's last recorded run before this candidate was of 2026-11-29, on the tree `576c5d0` carries; it ran once since, on 2026-11-30, on the tree of this candidate's own commits before the correction of 2026-11-30 to these notes, the README and the changelog (documents alone) and before the records that name the run were added (the paragraph below says what it answered). The live read canary behind the sandbox highlight printed REFUSED on 2026-11-21 (`18b59e0`); its run of 2026-11-28 named no tree and answered INCONCLUSIVE, for want of a login (I-068), and no run of it is on the candidate's tree. These items are open, each with its row on [the board](issues/README.md).

**The three items that are the owner's.** The gate ran on 2026-11-30 on the tree of this candidate's own commits, after the fixes the two reads of it asked for and before the correction of 2026-11-30, which changes documents alone: `bash scripts/gate_local.sh --tier 2` answers FAIL for the first two items alone. `secrets-history` fails until the keys are rotated (I-001); `container-audit` is skipped and one tier-2 test, the runner image's, fails while Docker's engine does not answer (I-089). Every other step passed there: 1506 tests passed and 203 skipped in tier 1, 200 passed in tier 2 beside that one failure, the wheel imports cleanly as 0.2.0, and the web step's unit tests passed 407 in 56 files. The run before it was of 2026-11-29, on the tree `576c5d0` carries: the candidate's code, before the six commits up to `24c7cee` (the commit the candidate was cut from), which change records under `docs/` alone, and before the candidate's own commits, which change the version, the changelog, these notes, the README's roadmap line and quick start, the install guides, two indexes and one test; it answered the same. The third item is no step of the gate: it is what the live proof and the live read canary wait on.

- **I-001: keys in the history, not yet rotated.** A Firecrawl key and two Feishu app secrets are still in git history. The files no longer hold them, but the values must be revoked at their providers. Until then the gate's `secrets-history` step fails. Rotation can be confirmed only at the providers, never from the source tree.
- **I-089: the gate's container audit and the runner image's test were not run on the release tree.** Docker's engine does not answer on the host that ran the gates, so `container-audit` is skipped and one tier-2 test, `tests/runner/test_runner_image.py`, fails for want of Docker. Their last passing run is on the tree of 2026-11-27, before waves L to O. Since then the image's definition did not change but for the version label this candidate adds; what it copies did. The owner restarts the engine and runs `bash scripts/gate_local.sh --tier 2` once more.
- **I-068: the debater's login.** On the host that ran the live proof a debater's CLI could not log in, for the reason in step 3 of the upgrade. The live proof's last run is of 2026-11-26, with the script of `726ba45`: eight of its nine clauses were run true there, with the scripted stand-in in the local Claude Code seat, so the ninth, that seat in a debate two browsers follow, is not shown. No run of the proof is on a later tree, and the live read canary's run of 2026-11-28, which named no tree, answered INCONCLUSIVE rather than REFUSED. The login is the owner's; one run of `scripts/live_proof.sh` after it proves the clause and closes I-069 and I-070.

By the acceptance spec's own checklist (`tests/acceptance/specs/feature-plan.md`, section 9), the candidate is not `RELEASE_READY`. The checklist asks for a green gate on the target commit and for the credentials in the history to be revoked or rotated, and for a remote deployment this product does not yet claim ([docs/DEPLOYMENT.md](DEPLOYMENT.md): the remote path is not release-qualified).

**Other checks that wait on the owner**

- I-082: the Codex read canary's verdict. The canary is written; no host has printed REFUSED, so no Codex seat runs. By the provider's own account an ordinary logged-in host is expected to print LEAKED, because the sandbox blocks writes, not reads. I-028, the board's P0 row on the debater sandbox, is the same wait: it is closed for Claude since 2026-11-21 (`18b59e0`, live read canary REFUSED), and its Codex half is this verdict, after the owner's `codex login`.
- I-033: the live Feishu group check. I-037: the headless debate run of the runner image and a real Linux systemd start.
- I-060: `agents-debate seat` from a second machine (a second process on one machine is covered). I-071: a real remote agent behind the A2A seat (the proof used a stub).
- I-090: agents_memory's Workbench browser suite. I-086: the recall case on a platform with a search index (written; its run needs the owner's search stack).
- I-038: the owner's decisions D1 to D6 and the keys the design lists.

**Where the gate has run.** This repository has no CI: the workflow file under `.github/workflows/` is kept for reference, and `bash scripts/gate_local.sh`, which the pre-push hook (`scripts/hooks/pre-push`) runs before a push once it is installed, is the gate. The two runs recorded above, of 2026-11-29 and of 2026-11-30, were both on macOS with CPython 3.14.7, and no run of the local gate on Linux, or on Python 3.13, the floor, is recorded for this tree. Both images run Python 3.13 on Alpine (`python:3.13-alpine`), so the platform they run on is unshown by any recorded run; the headless run of the runner image and a real systemd start on Linux are the owner's (I-037). Until a run of the local gate on Linux, or on Python 3.13, is recorded, take this candidate as shown on macOS with CPython 3.14 alone.

**Limits the board keeps open, by their rows**

- Accepted as limits, with the event that would reopen each: I-083 (three rulings on A2A turns and load, and the search-result cap of a speech), I-094 (the limits accepted in wave L), I-102 (two limits accepted in wave M), I-112 (what the Codex scope guard cannot read).
- Deferred with a written reason: I-073 (the live proof runs in English, in the light theme). Kept so that a recurrence has a row: I-076 (a stopped-CLI failure seen once), I-114 (two failures of the web unit suite nobody reproduced).
- The owner's call first: I-078 (three decisions on the key audit acts), I-081 (two unbuilt lines of a design: split or amend), I-084 (agreement of the frontend spec and the token sheet), I-065 (the demo videos' placeholder and sources), I-091 (three open issues of agents_memory), I-103 (the Agents page's command line for Codex), I-106 (a process is not refused a connection string it must never use: a deployment decision), I-107 and I-110 (the owner's call under ruling F108), I-116 (a debater's instruction is over its cap from 38 waiting interventions: ruling F109).
- The dev worker's, none blocking a release: I-108 (what the report scrubber leaves alone), I-109 (three stale families of the acceptance spec), I-113 (notes of the protocol and test files), I-115 (two small notes of the web app).
- The live proof's own, closed by the run of I-068: I-069, I-070.
- Closed and still listed in the board's Open table, with its closed status: I-032 (the debate memory stop-gap, closed 2026-11-22 by the stop-gap row and Wave 8). It waits on nothing and is named here so that every row of that table is in these notes.
- Opened after these notes were first written, by the candidate's records of 2026-11-30, and named for the same reason: I-117 (these notes named no branch or commit of this repository that holds the candidate, and step 2 as written gives `main`, which is still 0.1.0: since the correction of 2026-11-30, [Try it](#try-it) says where this version lives and how the tag is cloned; the row's other part, two lines of the README that these notes correct and it does not, the Node version and a virtual environment, is unchanged); I-118 (the workflow file under `.github/workflows/`, which is kept for reference and is not the gate: what becomes of it is the owner's call); I-119 (Linux with Python 3.13, the platform of both images, on which no run of the local gate is recorded: [Where the gate has run](#known-open-items)). None of the three is closed.

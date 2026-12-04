# 2026-11-30 · Release candidate 0.2.0 prepared: the version, the changelog's account and the release notes, with the lane's review, a reader of the notes and the Check; the tag waits on the owner

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md), its release
candidate section (row R.1).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-784 to NEW-811: twenty-eight rows; five open, each with its board row).; dated 2026-12-01, the second pass: NEW-812 to NEW-843, thirty-two rows, all closed, and three of the five closed since, two at I-120
Evidence: the tables and lists below, the [register](../review/2026-11-21-three-layer-review/01-findings-register.md),
the [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml), the gate's summary and
its step logs, the [board](../issues/README.md), the [release notes](../release_notes_v0.2.0.md) and the 0.2.0 section
of [`CHANGELOG.md`](../../CHANGELOG.md).

## What this entry is

The records of the release candidate 0.2.0 of agents_debate, the plan's row R.1: prepared on 2026-11-30 and not
tagged. The owner said that day that a version can be pushed; the plan added one row for the candidate, and four
choices stayed the owner's ("The four choices that are the owner's before any tag", below). The row was built in one
lane (branch `rescue/release-0.2.0`), cut from the review branch at `24c7cee`, the test first: two commits. Two reads
followed, the lane's own review of the whole diff (eight findings: one Medium and seven Low) and a reader of the
release notes who had seen none of the work (thirteen: one High, four Medium and eight Low); a fix round made two
commits; then the Check, the gate with tier 2 on the lane's tree; and the lane's four commits were cherry-picked onto
`review/2026-11-21-three-layer-review` as `542d156` to `74c4fed`, each the same patch as its source. These records
were written on 2026-11-30 by the host's clock (CST, UTC+8) on `74c4fed`, the head of the review branch. **Nothing is
tagged, released, merged or pushed by this step:** `git tag --list` shows `v0.1.0` alone, and the tag, the release
and any merge wait on the owner's word. The records step ran no gate, no tier-2 test and no live check; what it read
or ran itself is in "Checks run while writing these records".

Who ran what, in this entry: the row's test counts are the row's own account, as its commit messages and its answer
to the coordinator hold them, run in the lane unless a line says otherwise; the reads' are the readers'; the fixes' are
the fixer's; the gate is the coordinator's run, and its step logs were read for this entry; what the records step
read or ran itself is marked so.

One thing is said plainly before the rest, because it is the first thing a reader of the notes meets: **one High is
open on the tree.** The notes reader's RN-1 (NEW-792): Try it's step 2 clones the repository's default branch, `main`,
which is still 0.1.0, and the notes name no branch or commit of this repository that holds the candidate. The fix
round was not asked about it. The run's script sends a fixer the review's confirmed Highs, and every Medium and Low
of the two reads; the review raised no High, and the notes reader's High was in neither list. No skeptic read it, and
no recheck looked at a fix, there being none. It has its row, I-117, and these records changed no line of Try it.
**Dated 2026-11-30, after these records:** a correction made Try it name the branch, the tag and both clone commands,
so the High is no longer on the tree; I-117's other part, the README's Node version and a virtual environment, stands. Dated 2026-12-01: I-117 is closed, and the README's two lines are I-120's.

## The commits

As `git log` shows them on the review branch, from the base `24c7cee` (the plan's release candidate section) to
`74c4fed`. Each review commit was compared with its source in the lane by `git patch-id --stable`, on `git diff-tree
-p` of each, read by the records step from this checkout's object store (no command was run in the lane): the same
patch, four times; and the tree of the lane's head the gate names is the tree `74c4fed` carries ("The Check").

| Commit | What | Files | Size |
|---|---|---|---|
| `542d156` | Row R.1 (1 of 2): the version 0.2.0 in the four places that name it and one test that holds them to it; `CHANGELOG.md`'s section for the candidate; the release notes and their index line; the READMEs' roadmap line | 11 | +454, −14 |
| `5f44e6f` | Row R.1 (2 of 2): the notes and the changelog name the reference workflow's red run of that day on `24c7cee` | 2 | +15, −5 |
| `887f83e` | The reviews' fix (1 of 2): the notes say on which tree each run is and what a reader meets at each step; the README's and the install guides' step 1 names the platform; the two release-notes lines of `docs/README.md` moved below `learning/`'s sub-bullets | 6 | +48, −27 |
| `74c4fed` | The reviews' fix (2 of 2): the changelog says the same as the notes | 1 | +32, −14 |

The four commits change 13 files, +508 and −19 (`git diff --shortstat 24c7cee 74c4fed`): `CHANGELOG.md`, `Dockerfile`,
`README.md`, `README_zh.md`, `agents_debate/__init__.py`, `docs/README.md`, `docs/installation.md`,
`docs/installation_zh.md`, `docs/release_notes_v0.2.0.md` (new), `pyproject.toml`, `tests/README.md`,
`tests/test_version_is_one_thing.py` (new) and `uv.lock`. No commit touches agents_memory, and none is a merge. The
four commit bodies name four hashes of the lane's branch (the cherry-pick lines, and one cross-reference from the
second fix to the first): a document of this repository names the commits the review branch carries, never those.

## What the row made (R.1)

### The version (`542d156`)

- **Four places read 0.2.0**, read by the records step at `74c4fed`: `pyproject.toml:7`, `agents_debate/__init__.py:6`
  (`__version__`), the `version="0.2.0"` of the image's label (`Dockerfile:21`, a label that runs over two lines), and
  the lock's record of this package (`uv.lock:42`, under `name = "agents-debate"` at `:41`).
- **No dependency changed**, by the row's account: `uv lock` printed `Updated agents-debate v0.1.0 -> v0.2.0` and
  `Resolved 114 packages in 4.71s`; `git diff -- uv.lock` is one line, the version under this package's name. `uv lock
  --check` exited 0 before the bump and at the row's head (`Resolved 114 packages` both times), and `uv sync
  --all-extras --frozen` reinstalled the project alone (`- agents-debate==0.1.0` and `+ agents-debate==0.2.0`).
- **Two older tests keep 0.1.0 on purpose, read and not assumed:** `tests/test_artifact_boundary.py:67` writes a tar
  under `tmp_path` whose root folder is named `agents-debate-0.1.0/`, a made-up archive root, and
  `scripts/verify_artifact_boundary.py:38-40` drops every member's first path component whatever its name;
  `tests/test_am_required_preflight.py:251` is one field of a canned doctor report that a stub HTTP server returns,
  the test asserts on causes alone, and no code under `agents_debate/` reads a report's `version` (by the row's grep).
  Both files are among the gate's tier 1, which passed.
- **What `git grep -n "0\.1\.0"` leaves**, outside `docs/changelogs`, `docs/plans`, `docs/review` and `CHANGELOG.md`,
  run by the records step on `74c4fed` (counted when these records were corrected: RV-5, in the section on the first
  correction): 28 lines in nine files. The lockfile of the web app, `web/pnpm-lock.yaml`, three lines: a dependency's
  version (`yocto-queue@0.1.0`). History that is true as it stands: `docs/release_notes_v0.1.0.md` (four lines),
  `docs/release_notes_v0.2.0.md` (14: the upgrade section and the comparisons with 0.1.0), `docs/README.md` (two index
  lines), `docs/issues/README.md` (I-002's row) and one quoted wheel line of a past gate run in `docs/HANDOFF.md`. The two
  stand-ins above (`tests/test_artifact_boundary.py:67`, `tests/test_am_required_preflight.py:251`); and the new test's
  docstring, which names them (`tests/test_version_is_one_thing.py:10`). The row's account, as this entry first gave
  it, named the lockfile, the older documents, the two stand-ins and the docstring, and not the 0.2.0 notes. The records
  commit changed the count and not the files: it replaced the quoted wheel line of the handoff with the candidate's and
  wrote ten lines more that name 0.1.0: six as the version `main` still carries (four lines of the handoff, board row
  I-117 and the notes' last bullet) and four as the version the changelog's account and the upgrade start from (the
  handoff's State heading and three of its lines). 37 lines on `7873232`.

### The test

`tests/test_version_is_one_thing.py` (new, 58 lines), one test: `agents_debate.__version__`, the Dockerfile's
`version="..."` label and the lock's record of `agents-debate` (read with `tomllib`) are held to the version
`pyproject.toml` names, which the test reads and nowhere writes. It is listed in `tests/README.md:11` beside the
packaging and deployment contracts, as `tests/test_tests_index.py` asks. Red first, kept, by the row's account:
`.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_version_is_one_thing.py` gave `1 failed in 0.07s` with
`pyproject.toml` bumped alone (FAILED `test_the_version_is_one_thing_in_every_place_that_names_it`; Differing items:
'Dockerfile label', 'agents_debate.__version__' and 'uv.lock' at 0.1.0 against 0.2.0), and `1 passed in 0.04s` with the
four bumped. The same command on the untouched tree before any bump gave `1 passed in 0.04s`: the four places already
agreed, at 0.1.0, and a test that writes no version cannot be red there. The row says so itself: a literal in the test
would have made it red before the bump and would need an edit at the next, which the row also forbids.

### The account: `CHANGELOG.md`'s section for 0.2.0

- `## [Unreleased]` is one line ("Nothing since the 0.2.0 candidate below") and `## [0.2.0] - release candidate (not
  tagged)` (`CHANGELOG.md:13`) holds everything since 0.1.0: Added (`:24`), Changed (`:142`), Removed (`:182`), Fixed
  (`:225`) and Known limitations (`:241`); `## [0.1.0] - 2026-09-01` begins at `:279`. The section's first lines say it
  is a candidate for the owner's word and that nothing is tagged, released or merged (`:15-16`). `[Unreleased]`'s
  still-true lines (the Codex provider, the demo videos, the decision brief, the per-seat rules, the search activity)
  are folded into it corrected; the replaced ones (the GUI's sidebar and language selector, the Kimi K3 walkthrough,
  the Feishu screenshots) are dropped.
- Each claim was read from the tree or the dated changelogs, by the row: 51 capabilities, 46 on the CLI, 22 MCP tools;
  eight migrations `0001` to `0009` with rollback twins; `MAX_AGENTS` 8, `RUNNING_LIMIT` 2, `QUEUE_LIMIT` 10, `TAKE` 3,
  `SEARCH_SECONDS` 1.5; and 783 findings and 34 open, the register's lines when the row wrote. Read again by the
  records step at `74c4fed`: `len(CAPS)` is 51 in the venv, and the gate's own `tests.log` prints `face parity: 51
  capabilities, 0 missing`; `agents_debate/migrations/` holds eight files (`0001`, `0002`, `0003`, `0005` to `0009`)
  beside `rollback/`, which holds eight; the six limits are `MAX_AGENTS` at `agents_debate/core/config.py:19`,
  `QUEUE_LIMIT` and `RUNNING_LIMIT` at `agents_debate/service/control.py:26` and `:33`, and `TAKE` and
  `SEARCH_SECONDS` at `agents_debate/service/recall.py:73` and `:105`. The CLI's 46 and the 22 tools are the row's count. The register's figures in the
  section (`:237-239`) read 811 and 39 since this step ("The records this step wrote").
- Four Removed lines came from `git diff --name-status --diff-filter=D v0.1.0 HEAD` and a field-by-field read of
  v0.1.0's `agents_debate/core/config.py` against this tree's, by the row: the direct-LLM agents and their settings,
  structured output and the research report, the consensus and convergence conditions, 34 example scripts and four
  old guides.
- Proves it: `git show 542d156 -- CHANGELOG.md`; the document tests below; every relative link of the five changed
  documents resolves (a script over them: unresolved none), by the row.

### The notes: `docs/release_notes_v0.2.0.md`

New, on v0.1.0's shape: Highlights; Try it, with the README's quick-start block byte for byte, each command read
against what it names and none run (the notes say so at `:26`; **dated 2026-12-01, after these records:** true of the row; the second and third corrections ran some of them, and the section of this entry dated 2026-12-01 on what the corrections ran says which, with command, date and result); What's inside 0.2.0; Upgrade & compatibility from
0.1.0 (the Streamlit GUI and the Feishu bots gone; a service, a store and agents_memory required, the platform from
the rescue branch of pull request #16; what a 0.1.0 user must do; the settings' removed fields); and Known open items:
I-001, I-089 and I-068 in plain words, the spec's verdict (`tests/acceptance/specs/feature-plan.md:363-385`), the
other checks, and every open board row by its id. Its index line is in `docs/README.md` (`:56`, moved from `:52` by the
reviews' fix), and its first lines say it is a release candidate and nothing is tagged, released or merged (`:3-4`). It
was 149 lines at `542d156`, 150 at `5f44e6f` and 159 at `887f83e` and `74c4fed`; this step added one bullet, the last
(`:160`). Proves it:
`tests/test_public_docs_privacy.py` and `tests/test_codex_scope.py`, which reads `docs/*.md`, passed in the lane and in
the gate's run; a search of the added lines for a private path or a worktree's name found no hit, by the row.

### The roadmap line and the indexes

Under the house rule that a change which makes a document untrue changes it in the same commit: `README.md` and
`README_zh.md` had a roadmap line, `[ ] v0.2 — richer memory retrieval`, which the bump made untrue (0.2.0 is the
three-layer rescue). It now names 0.2.0 as the release candidate, built on this tree and not tagged or released, with
links to the changelog and the notes, and leaves `Richer memory retrieval` open without a version (`README.md:230` and
`README_zh.md:229` at `74c4fed`; the row cited 227 and 226 on its tree). The mirror changed on that line alone;
`tests/test_doc_mirrors.py` passed. The new test is in `tests/README.md:11`.

### The freeze check (the row's account, run three times)

`.venv/bin/python scripts/scan_secrets.py --candidate` printed `No credential-shaped strings in candidate paths.` and
`.venv/bin/python scripts/scan_secrets.py` printed `No credential-shaped strings in tracked files.`: after staging,
after the first commit and after the second's edits, the same two lines each time. The candidate mode, besides every
tracked and untracked file, read six ignored ones (under `agents_debate.egg-info/`); its skip folders are
`SKIP_CANDIDATE_DIRS` (`scripts/scan_secrets.py:45-62`: `.venv`, `node_modules`, `dist`, the caches and the like). The
lane holds no `.env` file, said by name and without opening one: `find` by name showed `.env.example` and
`config/secrets.env.example` alone, both tracked templates; `.env`, `.env.local` and `secrets.env` were absent. The
gate's run on the candidate's own tree repeats the second line ("The Check").

### The row's second commit (`5f44e6f`)

Found after the first commit was made, when the reference workflow under `.github/workflows/` was read on GitHub,
read-only, in the lane. It is "kept for reference and is not a gate" (`.github/workflows/README.md:3-5`), yet GitHub
still starts it (`.github/workflows/ci.yml:3-9`: pushes to `main` and `final-version`, tags `v*`, every pull request,
and by dispatch): its last eight runs, from 2026-11-29 to 2026-11-30, all failed. Its run of 2026-11-30 on `24c7cee`,
run 34 (a Linux runner with Python 3.13, the package's floor,
  `.github/workflows/ci.yml:11-18`), passed its audit, wheel and
container-audit jobs and failed its `secrets` job (I-001) and its test job on nine of 1,708 tests: two ask `git
cat-file` for plan commits its checkout of one commit does not hold (`tests/test_docs_gate_and_env.py:121` and `:157`),
and seven were undiagnosed when the row wrote. So the first commit's sentence "Python 3.13 and Linux were not run" was
not true, and the second corrected it in the changelog (the Removed line on CI, `CHANGELOG.md:220-223`, and the bullet
that is now at `:265-275`) and in the notes (the run under Known open items, `docs/release_notes_v0.2.0.md:150`; the
I-089 bullet and the runner-image paragraph say that the workflow scanned the API image alone and passed, and does not
build the runner image). The row's six notes are in "New findings". **Dated 2026-12-01, after these records:** the correction of 2026-11-30 (`46fb6bd`) took the run's account out of the notes and out of the changelog, the owner's rule being to leave the workflow file alone and to add, fix, wait on and report nothing of GitHub Actions (the goal's line 41), so "now" above is as of the row's second commit; this paragraph keeps the account as the row's, of its time, and no open row of the board names the run since I-118 and I-119 closed (2026-12-01).

### Tests, by the row's account, at its head unless said otherwise

- The new test: `1 failed in 0.07s` with `pyproject.toml` bumped alone; `1 passed in 0.04s` with the four bumped.
- `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_doc_mirrors.py tests/test_public_docs_privacy.py
  tests/test_api_docs.py tests/test_file_sizes.py`: `43 passed in 0.31s`; the same with `tests/test_version_is_one_thing.py`,
  `tests/test_tests_index.py`, `tests/test_codex_scope.py` and `tests/test_docs_gate_and_env.py` (on the second
  commit's content, before it was committed): `106 passed in 1.05s`.
- The 13 tier-1 files that read the changed documents, the Dockerfile or the scanner: `150 passed in 29.32s`.
- The gate's whole tests step, beyond the row's named checks: `.venv/bin/python -m pytest -q -p no:cacheprovider
  tests`: `1506 passed, 203 skipped, 3 warnings in 271.65s (0:04:31)`, run on the working tree that became the first
  commit (the second changed two documents only, covered by the 106).
- `.venv/bin/python -m build` at the row's head: `Successfully built agents_debate-0.2.0.tar.gz and
  agents_debate-0.2.0-py3-none-any.whl`; the wheel's METADATA and the source archive's PKG-INFO both read `Version:
  0.2.0`, and its `agents_debate/__init__.py` reads `__version__ = "0.2.0"`.
- The gate's artifact checks on them: `.venv/bin/python scripts/verify_artifact_boundary.py dist/*.whl dist/*.tar.gz`
  gave `dist/agents_debate-0.2.0.tar.gz: boundary clean (133 members)` (the wheel: 127); `.venv/bin/python
  scripts/scan_secrets.py --artifacts dist/*.whl dist/*.tar.gz` gave `No credential-shaped strings in artifacts.`
- `.venv/bin/python -m ruff check tests/test_version_is_one_thing.py agents_debate/__init__.py`: `All checks passed!`;
  `black --check` on the two: `2 files would be left unchanged.`; as the gate runs them: ruff on `agents_debate/`,
  `tests/` and `examples/` `All checks passed!`, black `332 files would be left unchanged.`, `.venv/bin/python -m mypy
  agents_debate/` `Success: no issues found in 99 source files`.

## Review and fixes: the lane's review

- **The review of the lane's whole diff: eight findings, RC-1 Medium and RC-2 to RC-8 Low.**
  - RC-1 (Medium): the upgrade part never said that the memory 0.1.0 wrote (tenant `agents_debate`) is unseen by 0.2.0
    until the owner moves it once, as the tree's own guide says (`docs/agents_memory_integration.md:236`); "What
    carries over" named the examples, the archives and `WorkspaceConfig`'s fields alone, and the changelog's Removed
    line on the memory database login was silent too. NEW-784.
  - RC-2: the changelog said the board's other open rows are listed in the notes, and I-028 (P0) and I-032 (P1) were
    named nowhere in the notes or the section. NEW-785.
  - RC-3: "on the tree this candidate was cut from" named the gate's last run, which was on `576c5d0`'s tree, six
    records-only commits before `24c7cee`. NEW-786.
  - RC-4: the Python API's settings named neither the caps gained since 0.1.0 (`timeout` at most 600, the topic 2,000,
    at most 8 seats) nor the six keyword arguments `DebateOrchestrator` no longer takes. NEW-787.
  - RC-5: Try it said the Claude Code CLI must be "logged in" and never that a debater reads no login kept only in
    Claude Code's settings (I-068). NEW-788.
  - RC-6: step 1 asked for "agents_memory migration 0022+ applied", weaker than the platform the tree needs (migration
    0026 and `with_items`), and a floor no release carries. NEW-789.
  - RC-7: the two release-notes lines of `docs/README.md` stood between `learning/` and its sub-bullets. NEW-790.
  - RC-8: the table of parts named neither `agents_debate/utils/` nor `agents_debate/errors.py`. NEW-791.
- **The skeptics' verdicts.** None stands for any of the eight: the review's list of verdicts came back empty. A
  skeptic reads a High or a Critical, and the review raised none. Each carries the reviewer's severity alone; none was
  refuted.
- **The recheck.** The review's recheck list is empty: a second read of the fixes is made for a review that raised a
  High, and this one raised none. So no independent reader looked at the fixes after they were made.
- **What the review ran** is not recorded here: this run kept its findings and its two empty lists, and no summary.

## A reader of the release notes

- **The reader of the notes and the changelog's new section, who had seen none of the work: thirteen findings, RN-1
  High, RN-2 to RN-5 Medium, RN-6 to RN-13 Low.**
  - RN-1 (High): Try it's step 2 clones the repository's default branch, which is still 0.1.0, and the notes never
    name the branch or commit of agents_debate that holds the candidate; they name only agents_memory's branch. NEW-792.
  - RN-2 (Medium): the gate's last run was said to be "on the tree this candidate was cut from"; no gate on the
    candidate's own commits, said only in their commit messages. NEW-793.
  - RN-3 (Medium): "The candidate works" and the first and fifth highlights read as shown on the candidate, but the
    live proof is of 2026-11-26 on the tree of `726ba45`, and the live read canary is INCONCLUSIVE on the final trees.
    NEW-794.
  - RN-4 (Medium): the prerequisite "Python 3.13+" and the image paragraphs left out the red Linux and Python 3.13 run
    and that both images are Python 3.13 on Alpine. NEW-795.
  - RN-5 (Medium): only "logged in" for the CLI; the rule of the debater's login and its remedy only in the upgrade
    list. NEW-796.
  - RN-6: no virtual environment named, where a Python that marks itself externally managed (PEP 668) refuses `pip
    install`. NEW-797.
  - RN-7: not said that no test or script starts the API image. NEW-798.
  - RN-8: the reference workflow's run had no link or run number, and the seven tests no node ids. NEW-799.
  - RN-9: "Since then the image's definition did not change" was false on the candidate's tree, the version label
    having changed. NEW-800.
  - RN-10: step 1's "0022+" against the branch's 0026: two floors in one document. NEW-801.
  - RN-11: "this repository has no CI" stood 124 lines above a paragraph on the workflow's failed runs. NEW-802.
  - RN-12: "sign in with your agents_memory account", with no word on how the first account is made. NEW-803.
  - RN-13: "Node 20+" is lower than the lock's build tool (20.19+) and its jsdom for the web unit tests (22.22+,
    24.15+ or 26+). NEW-804.
- **No verdict stands for any of the thirteen, and none was sent to a fixer as a High.** The reader is no review
  round: the run gives a skeptic to the review's Highs alone, so RN-1 was judged by nobody; and its High was in
  neither of the fixer's two lists ("What this entry is"). The twelve Mediums and Lows were.
- **What the reader said,** in its own words as this run kept them: it would not install this version from the text
  alone, because its Try it steps fetch `main`, which is still 0.1.0 (RN-1), and the text itself says the gate is red
  for two owner items, keys are unrotated in history, the only Linux and Python 3.13 run is red with failures
  undiagnosed, neither image was run on this tree, and agents_memory must come from an unmerged branch, nothing being
  tagged. "The text is otherwise true and candid about its limits: no sentence says the version is tagged or
  released, no local path, user name, worktree name or secret is in either file (the DSN at line 51 is a placeholder),
  and every id, path and command I checked resolves; what I could not check from the lane is the GitHub-side account
  of the workflow's runs and anything on agents_memory's side." It read both files whole and the diff, checked against
  the tree what the text made it doubt, and ran one tier-1 file,
  `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py` (5 passed); no gate, no tier
  2, no server and no Docker.

## The fixes, finding by finding

Two commits, cherry-picked as `887f83e` (the notes, 1 of 2) and `74c4fed` (the changelog, 2 of 2). The fixer's
account, read in the tree by the records step. The places are the same lines on `74c4fed` and on the tree of the records
commit, `7873232`, but three of the changelog's (`CHANGELOG.md:251-255`, `:265-275` and `:273-275`), which are one line
lower on `74c4fed` (the Notes say why); and three places, `docs/release_notes_v0.2.0.md:132`, `:134` and the changelog's
gate bullet (`CHANGELOG.md:243`), say, since the records commit, what "The records this step wrote" says: on `74c4fed`
that bullet, nine lines (`:243-251`), named the run of 2026-11-29 the last recorded one and listed the gate's commands
one by one, which is the fix the RC-3 and RN-2 row describes.

| Finding | Done | Where |
|---|---|---|
| RC-1 | fixed: a new step 7 of the upgrade says 0.2.0 does not read the findings 0.1.0 stored under tenant `agents_debate`, and names the guide's one-time move or leaving or dropping them; "What carries over" says the same; the changelog's Removed line carries the clause | `docs/release_notes_v0.2.0.md:120`, `:128`; `CHANGELOG.md:211-216` |
| RC-2 | fixed: I-028 is named with I-082 (closed for Claude 2026-11-21, `18b59e0`; its Codex half the canary's verdict) and I-032 as closed and still in the Open table; a script over that table and the notes finds 36 rows and none missing | `docs/release_notes_v0.2.0.md:144`, `:159` |
| RC-3, RN-2 | fixed: both documents name the gate's last recorded run, 2026-11-29 on the tree `576c5d0` carries, six commits that change 13 files under `docs/` alone before `24c7cee` (`git rev-list --count 576c5d0..24c7cee` is 6), and before the candidate's own commits; which of the gate's commands were run on the tree of the last of them, one by one, and which were not | `docs/release_notes_v0.2.0.md:132`, `:134`; `CHANGELOG.md:243` |
| RC-4 | fixed: the caps (`timeout` at most 600 seconds, the topic 2,000, the brief 20,000, 8 seats; on `AgentConfig` a name of 80, a role of 3,000, a model of 200, a system prompt or rules of 12,000; names unique and none of `human`, `judge`, `moderator`, `system`) and the six keyword arguments, refused with a `TypeError`; each reproduced in the lane's venv, and v0.1.0's two files read with `git show v0.1.0:` | `docs/release_notes_v0.2.0.md:126`; `CHANGELOG.md:173-180` |
| RC-5, RN-5 | fixed: the prerequisite says a debater does not read a login kept only in Claude Code's settings, where the token goes, and names step 3 and I-068 | `docs/release_notes_v0.2.0.md:32` |
| RC-6, RN-10 | fixed at the source and in the notes: step 1 of `README.md`, `README_zh.md`, `docs/installation.md` and `docs/installation_zh.md` reads migration 0026+ and, in a row of its own, `with_items`, the rescue branch of pull request #16 and that no release of agents_memory carries them; the notes' block is the README's (compared by a script; dated 2026-11-30, after these records: the second correction, `39d5fd2`, made step 2 of the notes' block clone the tag where the README's block still clones `main`, and the rest of the block is the README's), and the Prerequisites and the step-1 bullet say why the number alone is not the test. Read, not assumed, by the fixer: the rescue branch's checkout carries migration 0026 and `with_items`, and the main checkout's newest migration is 0019 | `README.md:93-96`, `README_zh.md:94-97`, `docs/installation.md:25`, `docs/installation_zh.md:20`; `docs/release_notes_v0.2.0.md:30`, `:38-41`, `:75` |
| RC-7 | fixed: the two release-notes lines sit below `learning/`'s four sub-bullets | `docs/README.md:52-57` |
| RC-8 | fixed: `agents_debate/utils/` with its six helpers in the engine row, `agents_debate/errors.py` in the service row, and `agents_debate/i18n.py` in the catalogues row, which no row held either | `docs/release_notes_v0.2.0.md:83`, `:84`, `:89` |
| RN-1 | **not done: the fixer was not asked** (its High in neither list). Dated 2026-11-30, after these records: a correction made Try it name the branch, the tag and both clone commands, and the README and the install guides name the tag while `main` lags | open, I-117; NEW-792 |
| RN-3 | fixed: "The candidate works" is gone; the live proof's last run is of 2026-11-26 with the script of `726ba45`, no run on a later tree; the live read canary printed REFUSED on 2026-11-21 and INCONCLUSIVE on 2026-11-28 on no named tree | `docs/release_notes_v0.2.0.md:22`, `:132`, `:138`; `CHANGELOG.md:251-255` |
| RN-4 | fixed: a "Where it is shown" prerequisite (macOS with CPython 3.14 alone; the one Linux and Python 3.13 run failed nine tests, six not yet diagnosed); the runner-image paragraph names `python:3.13-alpine`. Dated 2026-11-30, after these records: a correction took the run's account out, the owner's rule being not to report GitHub Actions, and the prerequisite says now that no run of the local gate on Linux, or on Python 3.13, is recorded for this tree | `docs/release_notes_v0.2.0.md:33`, `:110` |
| RN-6 | fixed in the notes alone: a bullet after the block says to run steps 2, 4 and 5 in a virtual environment, and why; **the README's block itself was not changed** (the fixer's named remainder) | `docs/release_notes_v0.2.0.md:74`; NEW-808 open at I-117 |
| RN-7 | fixed: no test or script starts the API image; it is built and scanned only | `docs/release_notes_v0.2.0.md:110`; `CHANGELOG.md:273-275` |
| RN-8 | fixed: the run is linked and numbered (run 34, `https://github.com/yalotein/agents_debate/actions/runs/46369193706`), with its counts (1491 passed, 208 skipped) and the node ids of the seven, read from the run's log with the GitHub CLI, read-only; one cause is read from its own assertion (the runner has no Playwright's Chromium, which `missing_tools()` names, `scripts/live_proof_support.py:129-134`); six are named and not diagnosed. Dated 2026-11-30, after these records: a correction took that account out of both documents, the owner's rule being not to report GitHub Actions; neither names the run now | `docs/release_notes_v0.2.0.md:150`; `CHANGELOG.md:265-275` |
| RN-9 | fixed: the image's definition did not change but for the version label this candidate adds | `docs/release_notes_v0.2.0.md:137` |
| RN-11 | fixed: the last highlight keeps "this repository has no CI" and says the reference workflow GitHub still starts is not the gate. Dated 2026-11-30, after these records: a correction changed the second half; the highlight says the workflow file is kept for reference | `docs/release_notes_v0.2.0.md:18` |
| RN-12 | fixed: the first account is made on the agents_memory side; this product has no sign-up; the notes do not cover that step. **Dated 2026-12-01, after these records:** the third correction made the notes name where the first account is made, agents_memory's operator CLI, with the personal workspace every account has and the mail setting a mailed link needs | `docs/release_notes_v0.2.0.md:67` |
| RN-13 | fixed in the notes alone: Node 20.19+ with pnpm (22.22+, 24.15+ or 26+ for the web unit tests), from `web/pnpm-lock.yaml:1536-1538` and `:1078-1080`; **the README's own "Node 20+" lines were not changed** (the fixer's named remainder) | `docs/release_notes_v0.2.0.md:31`; NEW-809 open at I-117 until 2026-12-01 and at I-120 since |

By the fixer's account: no test was written, every change being a document (a guard binding the notes to the board,
or the README to a branch that pull request #16 will merge, would break at the next wave or at that merge); each
command the notes name was run by it on the clean tree after the commits, before them on the working tree; nothing
was tagged, released, merged, pushed or amended; two new commits on the lane's branch, the tree clean, no tag on
either. No independent reader looked at the two fixes after they were made (the recheck list is empty).

### What the fixes left open

- **RN-1, High, open at I-117:** the notes' Try it is still the README's quick start as it stands, `git clone
  https://github.com/yalotein/agents_debate.git` and no branch (`README.md:90-120`, `docs/release_notes_v0.2.0.md:43-47`),
  and the notes name no branch or commit of this repository. Read by the records step on the review branch: `main` is
  at `981a27c` (2026-11-02), its `pyproject.toml:7` reads 0.1.0, `git ls-tree --name-only main` has `gui/` and no
  `web/`, its `requirements.txt` installs `-e .[server,gui,memory,dev]`, and `git merge-base --is-ancestor 24c7cee
  main` fails. This step named I-117 in the notes' list of the board's rows (`:160`), which tells a reader of Known
  open items what Try it still does not; Try it itself was for a fixer or for the tag.
  **Dated 2026-11-30, after these records:** a correction made Try it (`:26`) name the branch, the tag and both clone
  commands and say what a plain clone gives; the README and the install guides name the tag while `main` lags.
- **The README's two lines, open at I-117** (NEW-808, NEW-809): the quick-start block names no virtual environment
  (`README.md:90-120`; `ENVIRONMENT.md:8-9` and `docs/DEPLOYMENT.md:33-34` make one), and `README.md:83`,
  `README_zh.md:84`, `docs/installation.md:70` and `docs/installation_zh.md:65` say Node 20+. The notes say both
  (`:74`, `:31`). **Dated 2026-12-01:** open at I-120 since, I-117 being closed.
- **The reference workflow's triggers, the owner's decision, open at I-118** (NEW-805; RULING NEEDED, with no F row):
  a push of a tag `v*`, or of `main`, starts the workflow, whose `secrets` job fails until I-001 and whose test job is
  red on Linux with Python 3.13, so the tag and `main` would carry a red check. The owner's options, by the row: leave
  it as a reference that shows red, or keep `workflow_dispatch` alone. The row changed no line of the workflow. **Dated 2026-12-01:** closed as no row: the owner's rule being to leave the workflow file alone and to add, fix, wait on and report nothing of GitHub Actions (the goal's line 41), so no decision is asked for; the account above is the row's, of its time.
- **The reference run's nine failures, open at I-119** (NEW-806): two are explained (a checkout of one commit without
  the plan's commits), one's cause is named (no Playwright's Chromium on the runner), and six are not diagnosed: in
  `tests/test_report_redaction.py`, four; in `tests/test_gate_local.py`, two. The lane's gate, on macOS with CPython
  3.14.7, passed all nine. Both images run Python 3.13 on Alpine (`Dockerfile:18`, `:47`), so the platform they run
  has no green run of the suite. **Dated 2026-12-01:** closed into I-037's row with the platform fact alone; the account of the run above is the row's, of its time, and no open row of the board names the run since.
- **Two claims of the notes and the changelog are the ask's and the handoff's, not verified against agents_memory's
  repository,** which the row might not touch and this step does not read: that pull request #16 is open and not
  merged, and that no released version of agents_memory carries the changes the candidate needs. (The fixer read, in
  two checkouts, that the rescue branch carries 26 migrations and `with_items` and `main` 19.)
- **Passed by the Check, and closed by this step's edit of two documents** (NEW-810): the notes and the changelog
  said that no gate ran on the candidate's own commits; the gate ran on their tree after the fixes were made. The
  notes also said every row of the board's Open table is named in them, and this step opened three rows.

## The Check

The gate ran on the candidate's own tree on 2026-11-30, in the lane, by the coordinator's script: `bash
scripts/gate_local.sh --tier 2`, on a clean tree (`dirty=no`), its step logs written from 17:08 to 17:33 by the host's
clock. The tree it ran on is the review branch's tree: the head it names in the lane and `74c4fed` here have one tree
id (`git rev-parse <commit>^{tree}` gives `72b23f1deadf333e47de220d8708b53860af093a` for both, read by the records step
from this checkout's object store), so every result below holds for `74c4fed`, the head of the review branch when
these records were written. The run came after the two fixes: the tree is the lane's head at its fourth commit of the
candidate. The summary is the gate's own summary block as the coordinator's record holds it, with two lines changed by
hand: its `logs:` line (the folder of the step logs on the coordinator's machine) is left out, and its `commit:` line
named the lane's head, a commit of the lane's branch, which these records do not name: the line says where the tree is
instead.

```
== gate_local summary ==
commit: <the lane's head of 2026-11-30; its tree is the review branch's `74c4fed`'s> dirty=no
tier: 2
tests: PASS 1506 passed, 203 skipped, 2 warnings in 277.72s (0:04:37)
ruff: PASS All checks passed!
black: PASS 332 files would be left unchanged.
mypy: PASS Success: no issues found in 99 source files
web: PASS src/api/limits.json matches /openapi.json
secrets-self-test: PASS scan_secrets.py self-test passed
secrets-tracked: PASS No credential-shaped strings in tracked files.
secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
dependency-audit: PASS agents-debate distribution marked as editable
container-audit: SKIPPED docker not running
wheel: PASS wheel imports cleanly: 0.2.0
tier2: FAIL 1 failed, 200 passed, 1508 deselected in 1354.95s (0:22:34)
result: FAIL
```

Three steps do not pass, the same three as on wave O's tree the day before (tests 1505 passed, 203 skipped; tier2 200
passed, 1 failed) and on every tree since `2f33031`, each for the owner's:

- `secrets-history` waits on the owner's rotation (I-001). Its log was counted (25 lines), not read.
- `container-audit` is SKIPPED, and `tier2` fails on one test, both for want of Docker's engine (I-089; the
  coordinator's record says the engine was not up: its socket gave no answer). By the step's log the failure is
  `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py:94`, "the
  runner image test needs Docker"), and the other 200 passed.

So the Check of the release candidate stands as the plan's other Checks do: every step passes but the owner's two
items, and the candidate's own test is in the counts. Against wave O's tree: `tests` is one more (1506 against 1505,
the new test) and its skips are 203 as before; `tier2` ran 201 tests against 201 (200 passed against 200, the one
failure the same) and deselected 1508 against 1507, the new test being collected; `black` 332 files against 331, the
one more `tests/test_version_is_one_thing.py`; `mypy` 99 source files as before; `wheel` prints `0.2.0` where it
printed `0.1.0`. Every test marked tier 2 ran: 1506 passed and 203 skipped in tier 1 make 1709 collected, of which the
step deselected 1508 and ran 201; none was skipped there, since the step fails on a skipped marked test and printed no
such line.

What the records step read of the logs, on the host that ran the gate: `tests.log`, which ends `1506 passed, 203
skipped, 2 warnings in 277.72s`, prints `face parity: 51 capabilities, 0 missing`, and whose warnings summary names
`tests/test_debate_concurrency_limit.py::test_debate_slot_limit_is_process_local_not_aggregate` twice, Python 3.14's
`fork()` in a multi-threaded process (NEW-774: the `SyntaxWarning` of `tests/test_export_images.py:200` is not among
them on a tree with a bytecode cache); `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`,
`secrets-tracked.log` and `dependency-audit.log`, which holds its lines of the summary (the last: "agents-debate
distribution marked as editable", after "No known vulnerabilities found"); `wheel.log`, which holds `Successfully
built agents_debate-0.2.0.tar.gz and agents_debate-0.2.0-py3-none-any.whl`, `No credential-shaped strings in
artifacts.`, `boundary clean (127 members)` for the wheel and `(133 members)` for the source archive, and ends `wheel
imports cleanly: 0.2.0`; `web.log`'s own run: `typecheck` (`vue-tsc --noEmit`), `lint` (`2 problems (0 errors, 2
warnings)`, `vue/require-default-prop` on `web/src/pages/room/MemoryTab.vue:29-30`, a file the candidate does not
touch: NEW-772's), `test` (`Test Files 56 passed (56)`, `Tests 407 passed (407)`), `test:locales` (11 passed),
`build` (`built in 594ms`) and `check:api`, whose last two lines say both generated files match; `tier2.log` whole
(the dots, the one failure and its last line); and the three setup logs (`tier2-pg.log`, `tier2-ad-setup.log`, which
ends at `0009_claim_running_cap.sql`, and `tier2-am-setup.log`, which ends at `0026_claim_provenance_source_label.sql`).
`container-audit` left no log file, and `tier2-am-platform.log` (the platform's own) was not read.

The gate's web step ran whole on the candidate's tree, `install` included, and its unit tests are 407 in 56 files, as
on wave O's tree: the candidate adds none.

agents_memory's gate has no run on this day: nothing of agents_memory changed in the candidate, and its last run is
the clean-environment one of 2026-11-28 on `4a980994`, in [the final records](2026-11-28-rescue-final-state.md).

## Rulings

None. The row raised none, and no F row was added: the [design README](../plans/2026-11-21-three-layer-rescue/design/README.md)
holds F1 to F109 as wave O left it. One RULING NEEDED stands without an F row, its choice the owner's and no option at
once stricter on security and smaller in code: the reference workflow's triggers (the row's note, NEW-805), on the
board as I-118. **Dated 2026-12-01:** none stands since the second pass: I-118 was closed as no row, the owner's rule being to leave the workflow file alone and to add, fix, wait on and report nothing of GitHub Actions (the goal's line 41), so no decision is asked for.

## New findings

- **The lane's review's eight, NEW-784 to NEW-791:** RC-1 Medium, the rest Low; all fixed in `887f83e`, and three of
  them in `74c4fed` too (RC-1, RC-3 and RC-4, the changelog's halves; the changelog's line RC-2 named was true as it
  stood). No verdict stands for any.
- **The notes reader's thirteen, NEW-792 to NEW-804:** RN-1 High, open at I-117 (not asked of the fixer); RN-2 to RN-5
  Medium and RN-6 to RN-13 Low, fixed in `887f83e`, and in `74c4fed` for RN-2, RN-3, RN-7 and RN-8; RN-6 and RN-13 in
  the notes alone, their README lines open as below. No verdict stands for any, and no skeptic read the High. **Dated 2026-12-01:** RN-1 is fixed by the corrections and I-117 closed; RN-6's and RN-13's README lines are at I-120.
- **The row's six notes:** NEW-805 (the workflow's triggers: the owner's decision, open at I-118, Low); NEW-806 (one
  run on Linux with Python 3.13, and it is red: open at I-119 for the six undiagnosed, its first half closed by
  `5f44e6f`, Medium); NEW-807 (I-089's wording: closed by this records commit, which dates the row; Low); the "0022+"
  note is RC-6's (NEW-789, fixed); the list of `docs/README.md` is RC-7's (NEW-790, fixed); and the `SyntaxWarning` of
  `tests/test_export_images.py:200` is NEW-774's, at I-113, which needed no row and has a dated clause now. **Dated 2026-12-01:** NEW-805 closed with I-118, as no row, and NEW-806 with I-119, into I-037's row.
- **The fixer's two named remainders, NEW-808 and NEW-809:** Low, open at I-117 (the README's block names no virtual
  environment; four lines say Node 20+). **Dated 2026-12-01:** open at I-120 since, I-117 being closed.
- **The records step's two, NEW-810 and NEW-811:** Low, closed by this records commit. NEW-810: the notes and the
  changelog were behind the gate by one run, and the notes' claim about the board's rows by three rows. NEW-811: the
  candidate had no records.
- **The register now:** 811 new findings, 772 fixed, 39 open. The open ones, each with its written reason and its open
  row: the thirty-four that were open before this step (NEW-150 at I-060 and NEW-445 at I-065, the owner's; NEW-529 at
  I-076; NEW-534 at I-078; NEW-622 at I-081; NEW-691 at I-086; NEW-582 at I-090 and NEW-690 at I-091, with their issue
  rows in agents_memory; NEW-704 at I-082; NEW-711 to NEW-713 at I-094; NEW-729 and NEW-735 at I-102; NEW-732 at
  I-103; NEW-745 at I-106 and NEW-746 at I-107; NEW-751 at I-110; NEW-753 at I-112; NEW-773 at I-108; NEW-777 to
  NEW-779 at I-109; NEW-754, NEW-755, NEW-774, NEW-780 and NEW-782 at I-113; NEW-771 and NEW-781 at I-114; NEW-770 and
  NEW-772 at I-115; NEW-775 and NEW-776 at I-116), and the five this step leaves: NEW-792, NEW-808 and NEW-809 at
  I-117; NEW-805 at I-118; NEW-806 at I-119. 47 of 48 root causes closed; the candidate closes none. **Dated 2026-12-01:** 843 new findings, 807 fixed, 36 open: the second pass's thirty-two rows are all closed, NEW-792, NEW-805 and NEW-806 closed with their rows, and NEW-808 and NEW-809 are at I-120.

## The board

- **No row is closed by this step.** **Dated 2026-12-01:** the second pass closed I-117, I-118 and I-119 and opened I-120.
- **Opened, three rows:** I-117 (P1: the notes name no branch or commit of this repository that holds the candidate,
  and step 2 as written gives `main`, 0.1.0; with it the README's two lines the notes correct and it does not:
  NEW-792, NEW-808, NEW-809; the dev worker's, with the owner's choice of where the tag points); I-118 (P2: the
  reference workflow's triggers, the owner's decision before the tag is pushed or the pull requests are merged:
  NEW-805); I-119 (P2: the one run on Linux with Python 3.13, red: nine tests, six not diagnosed: NEW-806; the dev
  worker's). None of the three is closed. **Dated 2026-11-30, after these records:** the corrections of 2026-11-30, `46fb6bd` and `39d5fd2` fixed the first half of I-117 (NEW-792), Try it's clone; its second half and I-118 and I-119 stay as they are. **Dated 2026-12-01:** all three are closed since: I-117 by the corrections, I-118 as no row (the rule asking no decision on the workflow file) and I-119 into I-037's row; I-120 is opened for I-117's second half, the README's two lines; and the account of the run in I-119's description above is the first pass's, of its time.
- **Dated, one row:** I-089 (the reference workflow scanned the API image alone on `24c7cee` and passed, by row R.1's
  account; the gate's run on the candidate's own tree the same day left `container-audit` SKIPPED and the runner
  image's test failed, so the row stands as far as the gate goes). **Dated 2026-12-01:** the account of the hosted workflow's scan in this bullet is the first pass's, of its time; the board's row carries no word of it since the second pass, the owner's rule (the goal's line 41) adding, fixing, waiting on and reporting nothing of GitHub Actions since, and the gate's run of 2026-12-01 answered the same for I-089.
- **Counts:** the Open table holds 39 rows, 38 that wait and I-032 with a closed status; the Closed table holds 80.
  Before this entry: 36 (35 that wait) and 80. **Dated 2026-12-01:** 37 rows, 36 that wait, and 83.

## The four choices that are the owner's before any tag

Asked of the owner on 2026-11-30 and unanswered when the plan's section was written; unanswered when these records
were. No row of the plan tags, releases or merges until the owner's word, and nothing here is a recommendation: each
choice is stated with what the records say of it.

1. **The scope: agents_debate alone, or agents_memory first from its rescue branch.** The candidate runs only against
   agents_memory's `rescue/2026-11-21-memory-hardening`, the branch of its pull request #16: it needs migration 0026's
   rule and `recall_investigation`'s `with_items` argument, without which every memory call fails closed with
   `MEMORY_CONTRACT_MISMATCH` (`agents_debate/memory.py:30-38`, `:124`), and, by the notes and the handoff, no released
   version of agents_memory carries them (`docs/release_notes_v0.2.0.md:30`, `:108`; `README.md:93-96`). agents_memory's
   gate last ran on `4a980994` in `--fast` mode (PASS, its image step not running: I-089), and nothing of agents_memory
   changed since. agents_debate released alone would be a product that no release of its required platform serves.
2. **The number: 0.2.0 is proposed, and built.** `pyproject.toml:7` and the three other places read 0.2.0, and one
   test holds them together (`tests/test_version_is_one_thing.py`). Why not 0.1.x: the Streamlit GUI and the Feishu
   bots are gone, the Python API's settings refuse 0.1.0's fields and keyword arguments, and a service, a store and
   agents_memory are required (`CHANGELOG.md`'s Removed; the notes' Upgrade). Another number is the four places and
   `uv lock`; the test needs no edit.
3. **Where the tag points: the review branch's head, or `main` after the owner merges the pull requests** (by the plan,
   both fast-forwards). What the records add:
   - The review branch's head is `74c4fed` and, after this step, the records commit on it; by this checkout's
     remote-tracking ref and its reflog, the remote's head is `24c7cee` (pushed at 14:50 by the host's clock on
     2026-11-30), so the candidate's four commits and these records are not pushed, and a tag on the review branch
     would be pushed with them. Dated 2026-12-01: the head is `147c71e` and this records commit after it; the candidate's nine commits and its records are not pushed.
   - `main` is at `981a27c` (2026-11-02): version 0.1.0, `gui/` and no `web/`. A reader who clones the default branch
     today gets 0.1.0, which is RN-1 (I-117); a tag makes the notes' step 2 true only when the notes say to check it
     out. Dated 2026-11-30, after these records: since a correction the notes say how to clone the tag and the branch.
   - A push of a tag `v*`, or of `main`, starts the reference workflow (`.github/workflows/ci.yml:3-9`), whose `secrets`
     job fails until I-001 and whose test job failed nine tests on `24c7cee` on Linux with Python 3.13: the tag and
     `main` would carry a red check. **Dated 2026-12-01:** the account of the reference workflow in this bullet is the first pass's, of its time, and the owner's rule (the goal's line 41) adding, fixing, waiting on and reporting nothing of GitHub Actions since; I-118 and I-119 are closed, and the choice stands as its first line states it.
   - The pull requests are open and neither is merged, with no reviewer asked: agents_debate's #3, against PR #2's
     branch (`codex/sync-local-updates-2026-11-14`), and agents_memory's #16, against `main`.
4. **How the release treats the gate's three owner items.**
   - **I-001, the rotation.** A Firecrawl key and two Feishu app secrets are still in git history. Until they are
     rotated at their providers and the dead blobs listed in `config/secrets-history-allow.txt`, the gate's
     `secrets-history` step fails on every tree, the candidate's own included, and the reference workflow's `secrets`
     job with it; a tag changes nothing in the history. Dated 2026-12-01: the clause on the reference workflow's `secrets` job is the first pass's, of its time, and the owner's rule (the goal's line 41) adding, fixing, waiting on and reporting nothing of GitHub Actions since; the gate's `secrets-history` step fails on the final tree as on every tree.
   - **I-089, Docker's engine.** On the candidate's own tree `container-audit` is SKIPPED and the runner image's one
     tier-2 test fails for want of Docker (the other 200 passed). Their last passing run in the gate is on the tree of
     2026-11-27, before waves L to O. By row R.1's account the reference workflow built and scanned the API image
     alone on `24c7cee` and passed; no test or script starts that image, and the runner image was not run on the
     candidate's tree. The owner restarts the engine and runs `AD_GATE_AM_ROOT=<agents_memory checkout>
     AD_GATE_PG_PORT=<a free port> bash scripts/gate_local.sh --tier 2` once more. Dated 2026-12-01: the sentence on the reference workflow's run above is the first pass's, of its time, the owner's rule (the goal's line 41) adding, fixing, waiting on and reporting nothing of GitHub Actions since; the gate's run of 2026-12-01 answered the same for this item.
   - **I-068, the debater's login.** The live proof's ninth clause and the live read canary have no passing run on any
     tree: the proof's last run is of 2026-11-26 with the script of `726ba45`, and the canary answered INCONCLUSIVE on
     2026-11-28, on no named tree. They close with the login in the environment of the process that starts
     agents_debate (ruling F18) and two commands, in the handoff's "Blocked on the owner".
   - By the acceptance spec's own checklist (`tests/acceptance/specs/feature-plan.md:363-385`), which asks for a green
     gate on the target commit and for the credentials rotated, the candidate is not `RELEASE_READY`, as the notes say
     (`docs/release_notes_v0.2.0.md:140`). A tag is the owner's word on whether to release with the three open, named
     in the notes, or to close them first.

**In every document this step wrote: nothing is tagged, released or merged.** `git tag --list` shows `v0.1.0` alone.

## What stays open, and why

On the [board](../issues/README.md) the Open table holds 39 rows: 38 that wait, and I-032, which is listed there with
a closed status. Each that waits, with why it is open and whose it is, is in the handoff's Next; what this step adds **Dated 2026-12-01:** 37 rows: 36 that wait, and I-032, the second pass having closed I-117, I-118 and I-119 and opened I-120.
to it:

- **the owner's, before any tag:** the four choices above. I-118 (the workflow's triggers) is the owner's decision. Dated 2026-12-01: I-118 is closed as no row, no decision being asked for under the owner's rule.
- **the dev worker's, before the tag if the owner wants the notes to stand alone:** I-117 (RN-1 first: the notes name
  no branch or commit of this repository; then the README's Node version and virtual environment); I-119 (the six
  failures of the reference run, and a green run on Linux with Python 3.13). Neither blocks a tag as the owner decides
  it; the first blocks a reader who installs from the notes as they stand. Dated 2026-11-30, after these records: since
  a correction the notes say where this version lives, so that reader is no longer blocked by the first. Dated 2026-12-01: I-117 is closed; I-119 is closed into I-037's row; the README's two lines are I-120's.
- Everything else is as the records of wave O left it.

## What was not run

- **By the row, by its account:** the commands of the notes (each read against what it names, none run, as the notes
  say; **dated 2026-12-01, after these records:** the second and third corrections ran some of them, in the section of this entry dated 2026-12-01 on what the corrections ran); the gate as a whole (it then ran, above); tier 2; Docker; agents_memory's side.
- **By the reads:** no skeptic's verdict on any of the twenty-one findings (the review's list of verdicts is empty, and
  the reader is no review round); no second read of the fixes (the recheck list is empty). The reader ran one tier-1
  file and no gate, tier 2, server or Docker; what the review ran is not recorded here.
- **By the gate:** `container-audit` (SKIPPED) and the runner image's test, for want of Docker's engine (I-089);
  `secrets-history` until the rotation (I-001). agents_memory's gate, on any tree of this day (nothing of it changed).
- **Still not run from before the candidate:** the live proof on any tree after its script (`726ba45`; I-068); the
  live read canary of condition 3 (I-068); agents_memory's browser suite (I-090); the live Feishu group check (I-033);
  the two live checks of row 10.2 (I-037); a second machine (I-060); the recall index case on a platform with an index
  (I-086); the real Codex CLI as a debater (I-082); the API image started (no test or script starts it). And new with
  the candidate: a green run of the suite on Linux with Python 3.13 (its one run is red: I-119), and the six failures
  of that run read. Dated 2026-12-01: I-119 is closed into I-037's row, which keeps that no run of the local gate on Linux, or on Python 3.13, is recorded for the candidate's tree.
- **By the records step:** the gate, every tier-2 test and live check, the web unit tests and checks, the canaries, the
  recall index case, `uv`, the build and the artifact checks, `scan_secrets.py --history` and `--candidate`, and
  anything on GitHub: the workflow's runs stand by the row's and the fixer's accounts, read from GitHub read-only in the
  lane. It ran what "Checks run while writing these records" lists.

## The records this step wrote

- This entry; its line in [the changelogs' index](README.md).
- The plan's [release candidate section](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md): the
  table's row with the commits the review branch carries and what the row and the two reads left; the Check in place of
  "to be recorded at the close"; and a dated clause on the plan's status line.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): the release candidate
  step `done as prepared`, with its evidence and its `blocked_on` (the owner's four choices and the gate's three
  items); `main.status` (the candidate prepared, what the tag waits on, the new counts and rows),
  `main.next_evidence` (the four choices first, then I-117 and I-119 among the dev worker's) and `updated_at`; and one
  line in its history. Its other steps are as they were.
- The [board](../issues/README.md): a paragraph naming where rows I-117 to I-119 come from; the three rows; a dated note
  on I-089's row; and the board's counts.
- The [handoff](../HANDOFF.md): its State block (the heading; condition 1's counts; condition 2's list of Checks;
  condition 3's tree and counts; condition 6's sentence on the two reads; condition 7's sentence; "Where the work is",
  with the candidate's commits and the pushed head, which moved since wave O's records; "Done", with what the candidate
  is; "The gate", with the new summary; "Blocked on the owner", with the four choices and I-118; "New findings while
  working"; and Next, with the four choices first and the new rows), and one line of its Recent slices, the older rows
  byte for byte.
- The [plans board](../plans/README.md): the rescue plan's row (the release candidate, the counts, the next action).
- The register's data: twenty-eight rows in the coordinator's `new_extra_release.json` (NEW-784 to NEW-811) and one
  status in its `status_override.json` (NEW-774, dated); `43-new-findings.md` was generated again, and only those
  rows, that row's status and the count line changed.
- **Two documents of the candidate itself changed, because the facts of this step had made them untrue** (the house
  rule: a change that makes a document untrue changes it in the same commit). They are the record-keeper's sentences,
  not the row's account of the product:
  - `docs/release_notes_v0.2.0.md`, three lines: the first sentence of Known open items (`:132`), which said no gate
    ran on the candidate's own commits; the paragraph of the three owner items (`:134`), which said the same and listed
    the gate's commands run one by one instead: both name the gate's run of 2026-11-30 on the candidate's own tree now;
    and one bullet at the end of the list of the board's rows (`:160`), naming I-117 to I-119, since the line above it
    says every row of the Open table is in the notes.
  - `CHANGELOG.md`, two places in the 0.2.0 section: its first Known-limitations bullet (`:243-250`), which said the
    same of the gate; and its figures of the register (`:237-239`), 783 and 34, which read 811 and 39.
  - No other line of either file changed: `git show` of this commit on the two files is those five places. Try it is
    as the fixes left it, RN-1 open, until the correction of 2026-11-30 named the branch and the tag in it. This is NEW-810, closed by this commit.
- Not changed: the changelogs of the earlier days, which speak of their time (their "Python 3.13 and Linux were not
  run" was true when written, and the notes and the changelog's 0.2.0 section named the run from `5f44e6f` until the
  correction of 2026-11-30 took it out, the owner's rule being not to report GitHub Actions); the design files (no
  ruling); `tests/README.md`; `web/README.md`; the live proof's evidence folder.

## The tally

- The generator prints `811 findings 39 open 27 Critical/High`, and the register's own line reads "811 new findings; 772
  fixed, 39 open". It counts every row whose status does not start with "open" as fixed. **Dated 2026-12-01:** `843 findings 36 open 27 Critical/High`, and the register's line reads "843 new findings; 807 fixed, 36 open".
- This step's twenty-eight rows (NEW-784 to NEW-811) are one High (NEW-792), six Medium (NEW-784, NEW-793 to NEW-796,
  NEW-806) and twenty-one Low: twenty fixed by the two fixes, three closed by this records commit (NEW-807, NEW-810,
  NEW-811) and five open (NEW-792, NEW-805, NEW-806, NEW-808, NEW-809). **Dated 2026-12-01:** three of the five closed since (NEW-792 fixed by the corrections; NEW-805 and NEW-806 with their rows) and two at I-120 (NEW-808, NEW-809).
- Before this step: 783 rows, 34 open.
- Root causes: 47 of 48 closed; RC-01 (the credentials in git history) waits on the owner. The candidate closes none.
- Board: 39 rows in the Open table (38 that wait and I-032 with a closed status), 80 in the Closed table. Before: 36
  and 80. **Dated 2026-12-01:** 37 and 83, the second pass having moved I-117, I-118 and I-119 to Closed and opened I-120.
- Rulings: F1 to F109; none written. One RULING NEEDED without an F row, the owner's decision (I-118). **Dated 2026-12-01:** none stands since I-118 closed as no row.
- The two reads: the lane's review one Medium and seven Low; the reader of the notes one High, four Medium and eight
  Low; no Critical; one High left open, the fixer not having been asked. **Dated 2026-12-01:** the High is fixed by the corrections and I-117 closed; the second pass's three reads found thirty, all fixed.
- The gate on the candidate's own tree: FAIL, for the owner's two items (I-001, I-089), as on every tree since
  `2f33031`; tests 1506 passed, 203 skipped; tier2 200 passed, 1 failed; the web step's unit tests 407 passed in 56
  files; the wheel imports cleanly as 0.2.0.
- Tagged, released, merged, pushed: nothing.

## Notes

- **The date.** These records are dated 2026-11-30 by the host's clock (CST, UTC+8), the candidate's commits and the
  gate's run being of the same day. The tracker's history line carries the UTC time, as its lines before it do.
- **The gate's `commit:` line.** The summary names the lane's head. A commit of the lane's branch is not written in a
  document of this repository (it resolves only on the lane's branch), so the line in "The Check" says where the tree
  is: the tree id is one for the lane's head and for `74c4fed`, and any reader can ask `git rev-parse 74c4fed^{tree}`
  for it.
- **Line numbers** are those of the tree the records commit carries (`7873232`), read by the records step, unless a
  line says the tree it names. That tree is `74c4fed`'s for every file but the eleven the records commit changed. In
  `CHANGELOG.md` the gate's first Known-limitations bullet is eight lines where it was nine, so what stands below it
  is one line higher than on `74c4fed`: the heading of 0.1.0 is at `CHANGELOG.md:279` here and `:280` there; the
  live-proof bullet `CHANGELOG.md:251-255` here and `:252-256` there; the Python 3.13 and Linux bullet
  `CHANGELOG.md:265-275` here and `:266-276` there, its last lines `CHANGELOG.md:273-275` here and `:274-276` there. In
  `docs/release_notes_v0.2.0.md` lines 132 and 134 changed in place and one was added at the end (`:160`). In
  `docs/HANDOFF.md` and `docs/issues/README.md` the records commit moved lines
  (the handoff's gate block begins at `:250` where it began at `:231`; the board's first open row is `:71` where it was
  `:62`, and its count line `:43` where it was `:35`), and the register's rows cite those two files as they were on
  `74c4fed`. This entry's first version said its numbers were those of `74c4fed` and that the records step had moved
  none: both were false, and the section on the first correction says so (RV-2). Each correction changes lines in place
  in every file but this one and the tracker's history, which gains one line at its end with each, so neither moves any
  of these numbers.
- **The lane's hashes.** Each of the four commits was cherry-picked from the lane, and a document of this repository
  names the commit the review branch carries, never the lane's. The commit bodies carry the lane's four, as git writes
  them at a cherry-pick; no commit is amended.
- **A row that names no hash.** NEW-807, NEW-810 and NEW-811 are closed by this records commit, which cannot hold its
  own hash. This entry, its line in the changelog index and the commit's subject are how a reader finds it.
- **The pushed head.** By the remote-tracking ref in this checkout and its reflog, the review branch was pushed four
  times on 2026-11-30 by the host's clock: at 02:18, to `890c8fe` (wave O's records and their two corrections); at
  02:19, to `2ba13de`, the record of that wave's push; at 02:21, to `7d5f9d6`, a learning note; and at 14:50, to
  `24c7cee`, the plan's release candidate section. The head on the remote is `24c7cee`, so pull request #3 holds everything to it, and the
  candidate's four commits and these records are not in it. This step pushed nothing, and installed no hook (`git Dated 2026-12-01: the candidate's nine commits and its records are not in it, the remote's head being still `24c7cee`.
  config core.hooksPath` is unset in this checkout), so no gate ran at a push: the gate's result is the Check above,
  run on the lane's tree, which is the tree `74c4fed` carries.
- **Why RN-1 is open.** The run's fix round is sent the review's confirmed Highs and every Medium and Low of the two
  reads; a reader of the notes is added to a release run to read as a person would, and its High went to no list. The
  records keep it as it is: a High on the tree, with its row, the first thing to fix in the notes if the owner wants
  them read without the tag. **Dated 2026-11-30, after these records:** a correction fixed it in Try it, which names the
  branch, the tag and both clone commands and what a plain clone gives; the row's other part, the README's Node version
  and a virtual environment, is not changed by it. Dated 2026-12-01: the row is closed, its second half being I-120's.
- **The script's fast checks.** The run's own fast checks after the row (ruff, black, the guards, the web's checks)
  returned nothing, the row's list of problems being empty; their result after the fix is not among the facts this run
  handed the records step. The gate ran on the tree after both.
- **The seven conditions** are restated in the handoff's State block as this step leaves them. Condition 1 holds with
  the new counts; condition 2 holds but for the owner's items, the candidate's Check among them now; condition 3 does
  not hold for the same three parts, on the candidate's tree; condition 6 holds, the candidate's two reads being no
  whole-system round (their one High was open with its row when these records were written, and is fixed since, by the dated clause under "Why RN-1 is open"); condition 7 holds by these records, which independent
  readers have read twice since (the two last sections).

## Checks run while writing these records

Run by the records step before this section was written, and again after it was written, on the tree this commit holds;
the gates themselves were not run by it. Paths and line numbers are those of the tree the records commit carries
(`7873232`), as the Notes say, unless a line says otherwise.

- From the review checkout: `git log`, `git merge-base --is-ancestor` and `git patch-id --stable`, on `git diff-tree -p`
  of each, over the four commits `542d156..74c4fed` and their four sources in the lane, the latter read from this
  checkout's object store (no command was run in the lane)
  - each exists on the review branch and is an ancestor of its head, in the order of the table under "The commits", and
    each carries the same patch as its source: the same patch id, four times; `git rev-parse <commit>^{tree}` gives
    `72b23f1deadf333e47de220d8708b53860af093a` for the lane's head the gate names and for `74c4fed`, and
    `2f382747f235cde1c523fb7824c38a2c48f75c3e` for the lane's third commit and for `887f83e`; `git diff --shortstat
    24c7cee 74c4fed` is 13 files, +508 and −19; `git rev-list --count 576c5d0..24c7cee` is 6, and `git diff --stat` of
    that range lists 13 files, none outside `docs/`
  - `git rev-parse --short origin/review/2026-11-21-three-layer-review` and its reflog: `24c7cee`, four pushes on
    2026-11-30 by the host's clock; `git tag --list`: `v0.1.0` alone; `git config core.hooksPath` is unset; `main` is at
    `981a27c`, its `pyproject.toml` reads 0.1.0, `git ls-tree --name-only main` has `gui/` and no `web/`, and
    `git merge-base --is-ancestor 24c7cee main` fails; `git show <commit>:docs/release_notes_v0.2.0.md | wc -l` gives
    149, 150, 159 and 159 for the four commits in order
- The gate's step logs of the run on the candidate's own tree, read on the host that ran the gate, in the folder its
  summary names
  - `tests.log` (34 lines: the dots, `face parity: 51 capabilities, 0 missing`, the warnings summary and its last line),
    `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`, `dependency-audit.log`,
    `wheel.log` (the build's list and its last lines), `web.log` (each command it runs and the lines that summarize it:
    typecheck, lint, the two unit-test summary lines, locales, the build and `check:api`), `tier2.log` whole (15 lines:
    the dots, the one failure and its last line) and the three setup logs; `secrets-history.log` was counted (25 lines), not read; `container-audit` left
    no log file; `tier2-am-platform.log` (the platform's own) was not read.
- The tree at `74c4fed`, read for every place this entry cites, and the two documents the records step then changed
  (`CHANGELOG.md` and the notes) again on the tree of the records commit: the four files that name the version;
  `tests/test_version_is_one_thing.py` whole; `tests/README.md`; `CHANGELOG.md` (its first 24 lines and its lines 170 to
  280, the part this entry cites on either tree);
  `docs/release_notes_v0.2.0.md` whole; `README.md` and `README_zh.md` (their prerequisites, their quick start and their
  roadmap); the two install guides; `docs/README.md`; `.github/workflows/ci.yml` and its README;
  `tests/test_docs_gate_and_env.py`, `scripts/live_proof_support.py`, `scripts/scan_container.sh`,
  `tests/runner/test_runner_image.py`, `agents_debate/core/config.py`, `agents_debate/engine/graph.py`,
  `agents_debate/memory.py`, `agents_debate/providers/claude_code_provider.py`, `agents_debate/service/recall.py` and
  `control.py`, the listing of `agents_debate/utils/` and of `agents_debate/migrations/` with its `rollback/`,
  `agents_debate/errors.py`, `scripts/scan_secrets.py`, `scripts/verify_artifact_boundary.py`,
  `tests/test_artifact_boundary.py`, `tests/test_am_required_preflight.py`, `tests/test_export_images.py`,
  `web/pnpm-lock.yaml`, `web/package.json`, `web/vite.config.ts`, `ENVIRONMENT.md`, `docs/DEPLOYMENT.md`,
  `docs/user_guide.md`, `docs/agents_memory_integration.md`, `docs/release_notes_v0.1.0.md`,
  `tests/acceptance/specs/feature-plan.md` (its section 9) and the changelogs of 2026-11-28 and of wave O at the lines
  named; and, in the venv, `len(CAPS)` of `agents_debate.service.registry`: 51.
- From the tooling folder: `python3 gen_new_findings.py`, each time after the data file changed (twice)
  - `811 findings 39 open 27 Critical/High` (exit 0) both times. `git diff` of the generated file against the committed
    one: the twenty-eight new rows, the rewritten row of NEW-774 and the count line, nothing else (30 insertions, 2
    deletions; 794 lines before, 822 after). Before any change, a dry copy of the generator, writing outside the
    repository, printed `783 findings 34 open 26 Critical/High` on the data as it stood and reproduced the committed file
    byte for byte; on the new data its output is byte for byte what the real run wrote. `status_override.json` was read
    and written back in its own format (indent of one, a final newline), one key added.
- From the tooling folder: `python3 gen_register_plan.py <the review folder>`, after the plan file changed
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0);
    `01-findings-register.md`, `40-remediation-plan.md`, `41-fix-list.md` and `42-fix-list-part-2.md` came out byte for
    byte as committed (`git status` names none of them), the plan's numbered rows being the generator's input and none
    having changed.
- From the tooling folder: `python3 redact_scan.py`, its whole output read
  - files 65 hits 766 (exit 0; run twice, before and after this section was written, the same 767 lines): 760 uuid (in the eight files of the live-proof bundle and one in design 40 line 178)
    and 6 ip (one in `01-findings-register.md` line 328, and five in `43-new-findings.md`, in lines 33 and 133, the rows
    of NEW-025 and NEW-125); no other pattern. Every line of the output was matched by a script to one of its two
    shapes. The scanner's own patterns, read from its source, run on its five targets as the working tree holds them and
    as HEAD holds them: 766 and 766, file for file, so nothing this step added is flagged and no hit sits on a line this
    step added. The count is the one wave O's entry counted, and the six ip are in the same three lines.
- The scanner's eight patterns and its exemption for slugs and paths, over whole files it does not read: this entry,
  `docs/changelogs/README.md`, `docs/plans/README.md`, `docs/release_notes_v0.2.0.md`, `CHANGELOG.md` and the new data
  file: no hit in any of the six.
- From the review checkout:
  `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py
  tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.42s before this section was written, in 0.48s with every file of this step staged and in 0.53s after
    this section was written (exit 0 all three), the count of the last records step.
- From the review checkout: `.venv/bin/python scripts/scan_secrets.py`, with every file of this step staged
  - No credential-shaped strings in tracked files. (exit 0) Its two other modes, as extras: `--candidate`, No
    credential-shaped strings in candidate paths. (exit 0); `--self-test`, scan_secrets.py self-test passed (exit 0).
- From the review checkout: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_codex_scope.py`, an extra
  check, since this step edits `docs/HANDOFF.md`, which the guard reads line by line
  - 39 passed in 0.04s (exit 0): no line this step added names the command the guard reads.
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 20 steps, the release candidate step the last); the step has `status`, `evidence`,
    `owner` and `blocked_on`; its other 19 steps and the file's other keys are as committed but `main.status`,
    `main.next_evidence` and `updated_at`. The history's 53rd line has the keys of the line before, is ASCII, in order
    of time, and its `at` is the tracker's `updated_at`; its first 52 lines are as committed.
- The board and the register
  - 39 open rows of six cells and 80 closed rows of three, no id in both tables and none twice; the Open table in the
    order of its ids; the Closed table in no order of its ids (a script counts 31 places where an id is lower than the
    one before it) and byte for byte as committed; of the Open table's rows one changed (I-089) and three were added;
    of the register's 39 open rows, 37 name a row of the Open table in their Status and the other two (NEW-582 and
    NEW-690, whose issue rows are in agents_memory) are named by the Source cells of I-090 and I-091. Every `NEW` id a
    board row names is a row of the register. The board's count line matches its two tables.
- A script of the records step over the added lines of the eleven files and of the new data file: every hex token of
  seven to forty characters, every relative link, and every citation of a path and a line
  - 35 distinct tokens are hex: 26 are commits on the review branch (`981a27c`, the tip of `main`, among them, the review
    branch holding `main`'s history), three are agents_memory's (`4a980994`, `3ef13fb6`, `8ff43c44`), two are tree ids,
    and four are no object of this repository (the run's number, and three of agents_memory's commits that the handoff
    already named); none is a commit of a lane's branch alone. 60 relative links on the added lines, each resolving to
    its file. 307 citations of a path and a line in 43 files, none unresolved, none out of bounds.
  - no worktree's name, no local path, no user's name, no lane's hash and no address on the added lines.

## Corrected after an independent reader read these records

An independent reader read these records on 2026-11-30, after they were committed (`7873232`), and found seven errors
(RV-1 to RV-7); the scans found nothing. Each was read again in the tree before it was corrected, by the commands the
block at the end of this section names. The records step then read every citation in this entry, in the board's three
rows and in the register's twenty-eight rows beside the line it names, and found four more of the same kinds (a wrong
line or range, or a line cited without its tree) and two sentences to make precise; they are corrected here and named
after the reader's. The sweep of the first commit had
checked that every cited line was in bounds, not that it held the text its claim described: that is how RV-1 and RV-7
stood. No status, count or state moved: the register's count line is as it was, and its five rows changed in their text
alone. The lines above keep their words except where this section says a line was changed in place. The errors of a
records step get no `NEW` id.

**What the reader found, and what changed.**

- **RV-1. A line number one short.** Under "The roadmap line and the indexes" this entry cited `README.md:229` for the
  line that names 0.2.0 the release candidate and leaves `Richer memory retrieval` open without a version. On
  `74c4fed`, and on the tree of `7873232`, line 229 is the Codex CLI provider's and the roadmap line is 230; the
  mirror's `README_zh.md:229` was right. Changed in place: the entry (`README.md:230`).
- **RV-2. The rule for line numbers was false.** The Notes said the entry's line numbers were those of the tree at
  `74c4fed`, and that the records step had moved none; the opening of "Checks run while writing these records" said
  the same. But the records commit made the changelog's first Known-limitations bullet eight lines where it was nine,
  so what stands below it in `CHANGELOG.md` is one line higher than on `74c4fed`, and the entry's own citations there
  (`CHANGELOG.md:279`, `:251-255`, `:265-275`, `:273-275`) were those of the tree of `7873232`, not of `74c4fed`, where
  they are at 280, 252-256, 266-276 and 274-276. The numbers stood; the rule did not. Changed in place: the Notes say
  which tree each number is of and where the records commit moved lines (the notes' line 160; the handoff's and the
  board's lines, which the register's rows cite as they were on `74c4fed`), and the checks section's opening says the
  same.
- **RV-3. The handoff's count of the pushes.** "Where the work is" in `docs/HANDOFF.md` said the review branch was
  pushed once on 2026-11-30; the reflog of this checkout's remote-tracking ref shows four pushes that day, at 02:18,
  02:19, 02:21 and 14:50 by the host's clock, as the same paragraph goes on to list and as the entry's "The pushed
  head" and the tracker's `main.status` say. Changed in place: the line says four times.
- **RV-4. A check's claim of an order.** The board check above said each table of the board was in the order of its
  ids. Only the Open table is; the Closed table is as committed, in no order of ids (a script counts 31 places where
  an id is lower than the one before it). Changed in place: the check says so.
- **RV-5. A list given as complete that was not.** Under "The version" this entry gave the row's list of what
  `git grep -n "0\.1\.0"` leaves outside `docs/changelogs`, `docs/plans`, `docs/review` and `CHANGELOG.md` as if it
  were the whole of it, and it left out `docs/release_notes_v0.2.0.md` (14 lines on `74c4fed`). Run by the records step
  on `74c4fed`, the grep leaves 28 lines in nine files; the bullet gives them all now, and what the records commit made
  of the count (37 lines on `7873232`).
- **RV-6. A count in the hand-off text, not in the repository.** The records step's report to the run called this
  entry 719 lines; committed, it has 720 (before this section). No record in the repository states a count, so nothing
  changed here.
- **RV-7. A block cited two lines short.** The README's quick-start block was cited as `README.md:90-118` in this
  entry (twice), in board row I-117 and in three register rows (NEW-792, NEW-797, NEW-808). The fenced block runs from
  its opening fence at 90 to its closing fence at 120, its last command at 119, and its last two lines say how to sign
  in and to run `doctor`; the claims tied to the range are true of it. Changed in place: all cite `README.md:90-120`
  (the data file `new_extra_release.json`, the register regenerated).
- **Found by the records step while correcting, each read beside its line:**
  - NEW-810's evidence cited `CHANGELOG.md:243-250` on `74c4fed` for the gate's bullet, which is `:243-251` there
    (nine lines, as RV-2 says); it cites so now (the data file, the register regenerated).
  - This entry cited `SKIP_CANDIDATE_DIRS` as `scripts/scan_secrets.py:45-65`; the set ends at 62 and 65 is the
    `PATTERNS` line. Changed in place: `scripts/scan_secrets.py:45-62`.
  - The checks section said `CHANGELOG.md` was read on `74c4fed` "to 279, the part this entry cites"; on that tree the
    part runs to 280, and the records step read the two documents it then changed again on the tree of its commit.
    Changed in place: the line says both.
  - NEW-791's evidence cited `README.md:124`, the resource-limits line, inside the reviewer's sentence; 124 is the line
    on `74c4fed`, and on the reviewer's tree it is 121. It names its tree now (the data file, the register
    regenerated).
  - The table of fixes said its places were on `74c4fed`; three of the changelog's are one line lower there (RV-2),
    and `docs/release_notes_v0.2.0.md:132` and `:134` say since the records commit what "The records this step wrote"
    says. Changed in place: the table's opening says both, and its bare line numbers name their files.

The handoff's condition 7, the plan's status line and the tracker's `main.status` say that these records have been read
once by an independent reader; the tracker's history has one line more, its 54th, `records-corrected`, and its 53rd
keeps its text, the file being append-only. Each of the five documents this correction edits in place has as many lines
as on `7873232`.

**Checks, run on the final text of this correction.** The scan, pytest and the secrets scanner ran before this block
was written and again after it; the two generators ran after their inputs changed and before it; the rest ran on the
text as it stands:

- Each finding, read in the tree before its line was changed: `git show 74c4fed:README.md` (229 the Codex provider's
  line, 230 the roadmap line's; `README_zh.md` 229); `git show 74c4fed:CHANGELOG.md` against the tree of `7873232` (the
  gate's bullet 243-251 there and 243-250 here, the heading of 0.1.0 280 there and 279 here); `git reflog show
  --date=iso origin/review/2026-11-21-three-layer-review` (nine pushes on 2026-11-29 and four on 2026-11-30); the
  board's two tables by a script (39 rows ascending; 80 with 31 descents); `git grep -c '0\.1\.0' 74c4fed -- .
  ':!docs/changelogs' ':!docs/plans' ':!docs/review' ':!CHANGELOG.md'` (nine files, 28 lines; 37 on `7873232`);
  `README.md` lines 88 to 121 (the fences at 90 and 120, `agents-debate doctor` at 119, the block identical on
  `74c4fed`).
- From the tooling folder: `python3 gen_new_findings.py`, after the data file changed: `811 findings 39 open 27
  Critical/High` (exit 0); five rows changed against the committed file, NEW-791, NEW-792, NEW-797, NEW-808 and
  NEW-810, and the count line as it was.
- From the tooling folder: `python3 gen_register_plan.py <the review folder>`, after the plan file changed: the JSON
  line as before (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0),
  and its four files byte for byte as committed.
- From the tooling folder: `python3 redact_scan.py`, its whole output read, before this block was written and again
  after it: files 65 hits 766 (760 uuid, 6 ip; exit 0 both), byte for byte the output the records commit's runs read;
  nothing this correction added is flagged, no hit sits on a line it added, and the scanner's own patterns find no hit
  in the six files it does not read.
- From the review checkout:
  `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py
  tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.46s before this block was written and in 0.43s after it (exit 0 both), the count of the records
    commit's runs.
- From the review checkout: `.venv/bin/python scripts/scan_secrets.py`, with the seven files staged, before this block
  was written and again after it
  - No credential-shaped strings in tracked files. (exit 0 both) Its two other modes, as extras: `--candidate`, No
    credential-shaped strings in candidate paths. (exit 0); `--self-test`, scan_secrets.py self-test passed (exit 0).
- An extra run of pytest, since this correction edits `docs/HANDOFF.md`, which the scope guard reads:
  `tests/test_codex_scope.py`, 39 passed in 0.05s before this block was written and in 0.04s after it (exit 0 both).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history): it parses (version 2, 20 steps,
  no step's status or evidence changed, `main.status` and `updated_at` alone of it); the history's 54th line has the
  keys of the 53rd and its `blocked_owner`, `new_findings` and `root_causes_closed`, is ASCII, in order of time, and
  its `at` is the tracker's `updated_at`; its first 53 lines are as committed.
- A script of the records step over the lines this correction added to the seven files and over the data file: every
  hex token of seven to forty characters, every relative link and every citation of a path and a line
  - 28 distinct tokens are hex: 24 are commits on the review branch, and four are no object of this repository (three
    commits of agents_memory, `3ef13fb6`, `8ff43c44` and `c11abba5`, and the run's number); none is a lane's hash, and
    no lane hash is in any tracked text. 8 relative links, each resolving to its file. 102 citations of a path and a
    line in 15 files, none unresolved, none out of bounds, and each read beside its line.
  - no worktree's name, no local path, no user's name and no address on the added lines.

## Corrected after a second independent read

A second independent reader read these records and their first correction on 2026-11-30, after they were committed
(`84531f4`), against the tree at `84531f4`, and found two errors (RV2-1, RV2-2), both in the first correction's own
words; the scans found nothing. Each was read again against the two trees before it was corrected, by the commands the
block at the end of this section names. No coordinator data file was wrong, so no row of the register changed. The
records step read the first correction's other counts and lists again beside what they count (RV-3's pushes, RV-4's
descents, RV-5's files and lines, RV-7's places, the handoff's and the board's moved lines, its four findings and five
rows) and found no other to correct. The lines above keep their words except where this section says a line was changed
in place.

**What the reader found, and what changed.**

- **RV2-1. Ten lines described as one kind, being two.** The first correction's end of the bullet on what
  `git grep -n "0\.1\.0"` leaves said the records commit "wrote ten lines that name 0.1.0 as what `main` still is".
  `git diff 74c4fed 7873232` over the nine files adds ten lines that hold `0.1.0` and removes one, the quoted wheel
  line. Six of the ten name it as what `main` is: four lines of the handoff (`docs/HANDOFF.md:337`, `:342`, `:444`,
  `:449`), board row I-117 and the notes' last bullet (`docs/release_notes_v0.2.0.md:160`). The other four name it as
  the version the changelog's account or the upgrade starts from: the handoff's State heading (`docs/HANDOFF.md:6`) and
  three of its lines (`:244`, `:245`, `:535`). Changed in place: the bullet says both kinds. The count stands: 37 lines on
  `7873232`, and the same ten on `84531f4`.
- **RV2-2. The fixes table's opening named two of the three places the records commit had rewritten.** The first
  correction made the table's opening say that `docs/release_notes_v0.2.0.md:132` and `:134` say, since the records
  commit, what "The records this step wrote" says. The RC-3 and RN-2 row cites a third such place, `CHANGELOG.md:243`,
  the changelog's gate bullet. On `74c4fed` it is nine lines (`:243-251`) that name the run of 2026-11-29 the last
  recorded one and list the gate's commands one by one: the fix the row describes. The records commit rewrote it
  (NEW-810) into eight lines (`:243-250` on `7873232` and on `84531f4`) that name the run of 2026-11-30. Changed in
  place: the opening names the third place and says what stands on each tree.
- **With them, three phrases of this entry that called the first correction's section the last, or its read the only
  one, and one that spoke of the correction in the singular, are changed in place:** two now name the section on the
  first correction, one says the reads are two, and one speaks of each correction.

No status, count or state moved. The handoff's condition 7, the plan's status line and the tracker's `main.status` say
that these records have been read twice by independent readers, nine errors of record; the tracker's history has one
line more, its 55th, `records-corrected`, and its 54th keeps its text, the file being append-only. The three documents
this correction edits in place have as many lines as on `84531f4`.

**Checks, run on the final text of this correction.** The scan, pytest and the secrets scanner ran before this block
was written and again after it; `gen_register_plan.py` ran after the plan changed and before it; the rest ran on the
text as it stands:

- Each finding, read against the two trees before its line was changed: `git diff 74c4fed 7873232` over the nine files
  of the grep, each added line that holds `0.1.0` printed with the words around it (ten added, one removed);
  `git grep -c '0\.1\.0' 84531f4` on the three files that hold the ten (8, 2 and 15); `git show 74c4fed:CHANGELOG.md`
  and `git show 7873232:CHANGELOG.md`, lines 243 to 251 (the gate's bullet: nine lines there, naming the run of
  2026-11-29; eight here, naming the run of 2026-11-30).
- From the tooling folder: `python3 gen_register_plan.py <the review folder>`, after the plan file changed: the JSON
  line as before (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0),
  and its four files byte for byte as committed. `gen_new_findings.py` was not run: no data file changed.
- From the tooling folder: `python3 redact_scan.py`, its whole output read, before this block was written and again
  after it: files 65 hits 766 (760 uuid, 6 ip; exit 0 both), byte for byte the output the first correction's runs read;
  nothing this correction added is flagged, no hit sits on a line it added, and the scanner's own patterns find no hit
  in the six files it does not read.
- From the review checkout:
  `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py
  tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.44s before this block was written and in 0.32s after it (exit 0 both).
- From the review checkout: `.venv/bin/python scripts/scan_secrets.py`, with the five files staged, before this block
  was written and again after it
  - No credential-shaped strings in tracked files. (exit 0 both) Its two other modes, as extras: `--candidate`, No
    credential-shaped strings in candidate paths. (exit 0); `--self-test`, scan_secrets.py self-test passed (exit 0).
- An extra run of pytest, since this correction edits `docs/HANDOFF.md`, which the scope guard reads:
  `tests/test_codex_scope.py`, 39 passed in 0.04s before this block was written and in 0.05s after it (exit 0 both).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history): it parses (version 2, 20 steps,
  no step's status or evidence changed, `main.status` and `updated_at` alone of it); the history's 55th line has the
  keys of the 54th and its `blocked_owner`, `new_findings` and `root_causes_closed`, is ASCII, in order of time, and
  its `at` is the tracker's `updated_at`; its first 54 lines are as committed.
- A script of the records step over the lines this correction added to the five files: every hex token of seven to
  forty characters, every relative link and every citation of a path and a line
  - 21 distinct tokens are hex, each a commit on the review branch, and none a lane's hash (no lane hash in any tracked
    text). 7 relative links, each resolving to its file. 19 citations of a path and a line in 3 files, none unresolved,
    none out of bounds, and each read beside its line.
  - no worktree's name, no local path, no user's name and no address on the added lines.

## Dated 2026-12-01: what the corrections ran of the notes' commands

The row read each command of Try it against what it names and ran none ("What this entry is" and "What was not run"
above). Two corrections of the notes since ran some of them. None was run against GitHub, and no command of the block
was run end to end. The commands, their dates and their results, as the notes say of them:

- **2026-11-30, the second correction (`39d5fd2`), git 2.54.0**, against a throwaway local bare repository standing in
  for GitHub (a `main` at version 0.1.0, a branch at 0.2.0, then a tag on the branch):
  - a plain clone: on `main`, version 0.1.0;
  - `git clone --branch v0.2.0 <repository>` before the tag existed: `fatal: Remote branch v0.2.0 not found in upstream
    origin`; once it existed: `HEAD` detached at the tag's commit, version 0.2.0;
  - `git clone --branch <branch> <repository>`: on that branch;
  - in a clone of `main`, `git fetch --tags && git checkout v0.2.0`: `HEAD` detached at the tag's commit, `gui/` gone,
    `web/` present, nothing untracked left;
  - the tag's clone into a folder `agents_debate` that already holds one: `fatal: destination path 'agents_debate'
    already exists and is not an empty directory.`;
  - in a clone that has not seen a branch pushed since, `git checkout <branch>`: `error: pathspec '<branch>' did not
    match any file(s) known to git`; after a `git fetch`: `Switched to a new branch '<branch>'`.
- **2026-11-30, the same correction, pip 26.1.2**, dry runs in a fresh throwaway venv, in a folder holding this
  repository's `pyproject.toml` (the last in an empty folder, in the lane's venv, pip 26.3):
  `pip install --dry-run --no-deps 'agents-debate[server]'`: `ERROR: No matching distribution found for
  agents-debate[server]`; `'.[server]'` with build isolation: `Would install agents-debate-0.2.0`;
  `'<the built wheel>.whl[server]'`: `Would install agents-debate-0.2.0`; with no requirement: `You must give at least
  one requirement to install`.
- **2026-11-30, zsh 5.9**: `zsh -c 'echo agents-debate[server]'`: `no matches found`, exit 1.
- **2026-11-30, `claude --version`**, on the host where the notes were corrected: `2.1.332 (Claude Code)`.
- **2026-12-01, the third correction (`0efbfe3`)**, on a throwaway copy of `web/package.json` and `web/pnpm-lock.yaml`:
  `npx -y pnpm@8 install --frozen-lockfile --lockfile-only --ignore-scripts`, pnpm 8.15.9:
  `ERR_PNPM_LOCKFILE_BREAKING_CHANGE Lockfile <copy>/pnpm-lock.yaml not compatible with current pnpm`. In `web/`,
  corepack 0.34.5 with its network off, for a project that declares no `packageManager`: `corepack pnpm --version`
  printed `10.28.1`. In bash, `export CLAUDE_CODE_OAUTH_TOKEN='<token>'` assigns the placeholder, and unquoted the
  line is a syntax error.
- **Read, not run, for the same correction:** the counts of the faces (a script over `tests/golden/faces.json`: 51
  capabilities, 46 on the CLI, 22 MCP tools, 29 without MCP); `tests/acceptance/specs/feature-plan.md:385`;
  agents_memory's `docs/usage/accounts.md` in the rescue checkout, the first account's command; and the code the notes
  cite for the runner's exit, the personal workspace and `import-archive`.

What these are not: a run of the block on a machine, a login of a CLI (none was logged in for these notes), a run of
the gate, of tier 2 or of any live check.

## Dated 2026-12-01: the second pass on the candidate

### What this section is

The records of the second pass on the release candidate 0.2.0: the correction of the row's second round, the lane's
review of it, two readers of the notes after it, the fixes, the Check on the final tree and this records step. Written
on 2026-12-01 by the host's clock (CST, UTC+8; 2026-11-30 after 17:00 by UTC) on `147c71e`, the head of the review
branch, as the last section of the candidate's own entry: the run's ask named a file of today's date and said to add a
section to the changelog already on the branch, so no second file was opened. **Nothing is tagged, released or merged:**
`git tag --list` shows `v0.1.0` alone, `main` is `981a27c`, the remote's head is `24c7cee` by this checkout's
remote-tracking ref (no fetch), and the tag, the release and any merge wait on the owner's four choices, which this pass
leaves as the first pass put them. The records step ran no gate, no tier-2 test and no live check; what it read or ran
itself is in the last subsection.

Who ran what, in this section: the correction's and the fixes' counts are their authors' accounts, as the run kept
them, read in the tree by the records step; the reads' are the readers'; the gate is the coordinator's run, and its step
logs were read for this section on the host that ran it; what the records step read or ran itself is marked so.

### The commits

As `git log` shows them on the review branch, from `53fdcf5` (the second correction of the first records) to `147c71e`.
Each was compared with its source in the lane by `git patch-id --stable`, on `git diff-tree -p` of each, read by the
records step from this checkout's object store (no command was run in the lane): the same patch, five times, and one tree
for each pair. The five change 15 files, +194 and −117 (`git diff --shortstat 53fdcf5 147c71e`); no commit touches
agents_memory, and none is a merge.

| Commit | What | Files | Size |
|---|---|---|---|
| `46fb6bd` | The correction: where the version lives in the notes and the quick start, and no account of the reference workflow | 7 | +49, −44 |
| `39d5fd2` | The second correction: the notes' step 2 clones the tag, the deployment guide says what its clone gives, and the notes say what is recorded of each platform (RC-9 to RC-13, RN-01 to RN-11) | 8 | +78, −46 |
| `33a5710` | Records made true after the two corrections: the notes' clone is fixed, and the rows say where the run's account lived (RC-14, RN-04) | 6 | +27, −27 |
| `0efbfe3` | The third correction: what the service needs and what one machine serves, where the first account is made, and how a runner is logged in (RN2-1 to RN2-13, and RN-02's second half) | 7 | +29, −29 |
| `147c71e` | Records after the third correction: this entry says which of the notes' commands were run, and four records pair the runner's token with its base URL (RN2-7) | 5 | +48, −8 |

The last commit that changed anything but records is `0efbfe3`. The commit bodies name the lane's five commits, as git
writes them at a cherry-pick; a document of this repository names the five the review branch carries ("The lane's
hashes", below).

### What the correction changed

- **Where this version lives**, in the notes (`docs/release_notes_v0.2.0.md:4` and `:26`) and in the clause the
  correction added after the quick-start block of `README.md`, `README_zh.md`, `docs/installation.md` and
  `docs/installation_zh.md`, which the second and the third corrections worded for both states of the tag and carried
  into `docs/DEPLOYMENT.md:43` (`README.md:122`, `README_zh.md:123`, `docs/installation.md:54` and `:58`,
  `docs/installation_zh.md:49` and `:53`). For a reader of a plain clone: step 2's clone gives `main`, which is still
  0.1.0 and carries this version only once the branch `review/2026-11-21-three-layer-review` is merged into it. For a
  reader of the tag: `git clone --branch v0.2.0 https://github.com/yalotein/agents_debate.git` checks the published tag's
  commit out with `HEAD` detached, and fails with `Remote branch v0.2.0 not found in upstream origin` until the tag is
  published; a reader who already holds a clone of `main` runs `git fetch --tags && git checkout v0.2.0` in it. Until
  the tag is published the same two commands serve with the branch in place of the tag, giving the candidate's commits
  once the branch is pushed with them: its head on GitHub was `24c7cee`, the commit before the candidate's, when the
  notes were written. The notes' own block clones the tag since the second correction (`:43-44`), its step 3 exports
  the runner's login since the third (`:51`), the upgrade's step 2 moves a 0.1.0 checkout to the tag (`:115`), and one
  test holds the tag each guide clones to the version (`tests/test_version_is_one_thing.py:79`: red on the tree as it
  stood, red on a mutant README cloning v0.2.1, green after, by the fixer's account). The four quick-start blocks of the
  README and the install guides are byte for byte as they were (by the correction's account, and the mirror test passes).
- **The account of the reference workflow is out of the notes and out of `CHANGELOG.md`.** The correction took it from
  the highlight's parenthesis, the "Where it is shown" prerequisite, the runner image paragraph, the I-089 bullet and its
  paragraph and the list of the board's rows in the notes (ten places, in place, dated), and from the Removed line on CI
  and the Known-limitations bullet on Python 3.13 and Linux in the changelog. What they say now is only what the rule
  allows: this repository has no CI; `scripts/gate_local.sh` is the gate, run by the pre-push hook
  `scripts/hooks/pre-push` when one is installed; the workflow file under `.github/workflows/` is kept for reference.
  The owner's rule, as the goal states it (`docs/plans/2026-11-21-three-layer-rescue/goal.md:41`): "No CI: agents_debate
  uses no CI. The local gate (scripts/gate_local.sh, run by a pre-push hook) is the only gate. Do not add, fix, wait on or
  report GitHub Actions; leave .github/workflows/ci.yml alone unless the owner says to delete it." Ruling F12 in the
  [design README](../plans/2026-11-21-three-layer-rescue/design/README.md) says the same. In plain words: agents_debate
  uses no CI, the local gate is the only gate, and GitHub Actions are neither added, fixed, waited on nor reported.
- **What the correction left to the records:** its author's first note said so itself (NEW-842): the rule and the first
  run's records disagreed, the records still making the owner wait on the workflow and read its runs, and no F ruling was
  written, the rule being the owner's own. The fixer's records (`33a5710`) dated the board's three rows, the handoff,
  the plan, the plans board and the register; this step finishes it ("The board", and "The four choices", below). The
  first run's records keep their words as records of their time, with dated clauses where a line had become untrue.

### The lane's review and the two readers of the notes

- **The lane's review of the correction's whole diff: six findings, RC-9 and RC-10 Medium, RC-14 Medium, and RC-11 to
  RC-13 Low.**
  - RC-9 (Medium): `docs/DEPLOYMENT.md`'s "Install and preflight" block still cloned with no branch, so from this tree
    it installed `main`, 0.1.0, and the notes sent the reader to that guide for the install. NEW-812.
  - RC-10 (Medium): the upgrade list never said that a 0.1.0 checkout is on `main`, or how it moves to the tag or the
    branch; "Where this version lives" was written for a new clone alone. NEW-813.
  - RC-11 (Low): the quick start's new clause spoke of the tag as published, named no route before the tag, and told a
    reader who already ran step 2 to clone into a folder git refuses beside a non-empty one; the tag name stood in six
    places no test held. NEW-814.
  - RC-12 (Low): "Python 3.13 and Linux are shown by no recorded run" was broader than what the tree records, in both
    directions: the runner image's one test had passed in the gate on `3d9d49c`, and the board's I-119 held a red run on
    that platform of which the text did not tell. NEW-815.
  - RC-13 (Low): the changelog still dated the gate's last recorded run to the candidate's own commits without the
    "before the correction" the notes had. NEW-816.
  - RC-14 (Medium): the first correction had made records untrue and changed none: seven places still said the notes
    name no branch, I-119's row cited text the correction removed, and the High of NEW-792 stood open while this entry
    said it was off the tree. NEW-817.
- **The first reader of the notes after the correction: eleven findings, RN-01 to RN-03 Medium and RN-04 to RN-11 Low.**
  - RN-01 (Medium): the block a reader copies still cloned the default branch. NEW-818.
  - RN-02 (Medium): the header said the version lives on a branch whose head on GitHub is `24c7cee`, not the candidate;
    "the release branch" was never named. NEW-819.
  - RN-03 (Medium): "no green run of the suite" on Linux with Python 3.13 "is recorded" said less than the board row it
    pointed to. NEW-820.
  - RN-04 (Low): after the correction the board rows the notes linked still said the notes and the changelog give the
    workflow's account. NEW-821.
  - RN-05 (Low): `pip install agents-debate[server]` unquoted fails in zsh and names no source. NEW-822.
  - RN-06 (Low): "eight migrations (`0001` to `0009`)" without saying there is no `0004`. NEW-823.
  - RN-07 (Low): the prerequisite named no Claude Code CLI version. NEW-824.
  - RN-08 (Low): "the handoff's record" named a document the notes never linked. NEW-825.
  - RN-09 (Low): the notes sent the reader to the README's quick start "as they stand". NEW-826.
  - RN-10 (Low): "Where the gate has run" named neither the Node nor the pnpm of the recorded runs. NEW-827.
  - RN-11 (Low): the pre-push hook was said to run the gate; it runs tier 1 alone. NEW-828.
- **The second reader of the notes: thirteen findings, RN2-1 to RN2-5 Medium and RN2-6 to RN2-13 Low.**
  - RN2-1 (Medium): "There is no standalone mode" contradicted the sentence that one debate still runs in the current
    process. NEW-829.
  - RN2-2 (Medium): the notes stopped at "sign in with your agents_memory account", saying nothing of where the first
    account is made, of the workspace a debate needs, or of the mail settings invites depend on. NEW-830.
  - RN2-3 (Medium): the lead sold a service a team shares, but the only install was loopback and the notes never said how
    a teammate's browser reaches it. NEW-831.
  - RN2-4 (Medium): "no green run of the suite is recorded" on Linux with Python 3.13 understated the red run of I-119's
    row. NEW-832.
  - RN2-5 (Medium): the block never gave the runner a login it can read, and the prose named two of the three routes.
    NEW-833.
  - RN2-6 (Low): "the same capability on the HTTP API, the CLI and MCP" overstated it: 22 of the 51 capabilities are MCP
    tools and 46 are on the CLI. NEW-834.
  - RN2-7 (Low): three checks the notes called run were recorded nowhere, and this entry said the notes' commands were
    "none run". NEW-835.
  - RN2-8 (Low): the header said the pushed head carries no 0026+ requirement; its integration guide names 0026, its
    quick start asks 0022+. NEW-836.
  - RN2-9 (Low): the block's step 2 comment named the branch without the caveat that its head is not the candidate.
    NEW-837.
  - RN2-10 (Low): "Node 20.19+ with pnpm" named no pnpm version, where the lockfile is of version 9. NEW-838.
  - RN2-11 (Low): `import-archive` was said without where it runs, under which credential or into which workspace.
    NEW-839.
  - RN2-12 (Low): "not `RELEASE_READY`" softened the spec's rule for an unmet item, DO NOT RELEASE. NEW-840.
  - RN2-13 (Low): the changelog said a `human` seat is taken "in the terminal" and 125 lines later that the terminal human
    agent is gone. NEW-841.
- **The skeptics' verdicts.** None stands for any of the thirty: the review's list of verdicts came back empty, and so
  did the two readers'. A skeptic reads a High or a Critical, and none of the three raised one: no Critical, no High.
  Each finding carries its reader's severity alone; none was refuted.
- **The recheck.** All three recheck lists are empty: a second read of the fixes is made for a review that raised a
  High, and none did. So no independent reader looked at the fixes after they were made.
- **What the two readers said of the text as a whole,** in their own words as the run kept them. The first: it would not
  install this version from the text alone, because the text says itself that the gate fails on two owner items, that the
  candidate is not `RELEASE_READY`, that the shared room has no live proof on a real Claude seat and that it binds to an
  unmerged branch of agents_memory, nor could it get this exact version from the notes' block, which cloned `main`
  (RN-01), the branch the notes named as the candidate's home not holding the candidate's commits (RN-02). The second:
  it would not install for a team, the text saying plainly that the gate answers FAIL, that the candidate is not
  `RELEASE_READY`, that no clone gives the candidate yet and that the real Claude Code seat in a shared room and the live
  read canary have no run on this tree, and the steps cannot be completed as written (no first-account step, loopback
  only); for one machine, after the tag and after I-068, I-089 and I-001 close, it would. Both read the notes whole and
  the 0.2.0 section of the changelog, checked against the lane what raised a doubt, and ran one tier-1 file each
  (`tests/test_face_parity.py`, 7 passed and 1 skipped; `tests/test_version_is_one_thing.py`, 2 passed); neither says a
  sentence reports the hosted workflow, and neither found a local path, a user name, a worktree's name or a secret.

### The fixes, finding by finding

Two fix rounds, cherry-picked as `39d5fd2` and `33a5710` (the first: the second correction and its records) and as
`0efbfe3` and `147c71e` (the second: the third correction and its records). The fixer's account, read in the tree by the
records step; the places are those of the tree this commit carries.

| Finding | Done | Where |
|---|---|---|
| RC-9 | fixed: the paragraph after the block's clone opens with what it gives (`main`, still 0.1.0), how the tag is cloned instead or checked out inside a clone of `main`, and the branch for until the tag is published | `docs/DEPLOYMENT.md:43` |
| RC-10 | fixed: step 2 of the upgrade says a 0.1.0 checkout is on `main` and moves it with `git fetch --tags && git checkout v0.2.0` (the branch until the tag is published) before the install; the changelog carries the sentence | `docs/release_notes_v0.2.0.md:115`; `CHANGELOG.md:166` |
| RC-11 | fixed: the six lines worded for both states of the tag, saying what replaces a clone of `main`; held by the new guard of the tag a guide clones | `README.md:122`, `README_zh.md:123`, `docs/installation.md:54` and `:58`, `docs/installation_zh.md:49` and `:53`; `tests/test_version_is_one_thing.py:79` |
| RC-12 | fixed as far as the owner's rule allows: the three places say what is recorded of each image and of the gate on that platform; the red run itself is not written, it reporting what the hosted workflow ran | `docs/release_notes_v0.2.0.md:33`, `:150`, `:160`; `CHANGELOG.md:266-272` |
| RC-13 | fixed: the gate's last recorded run is said to be on the candidate's own commits before the corrections; dated 2026-12-01: this step named the run after them | `CHANGELOG.md:243-245`; `docs/release_notes_v0.2.0.md:132`, `:134` |
| RC-14 | fixed in the documents by dated clauses in place, no status or count moved; the tracker and the counts were left for this step, which closed the rows and moved the counts | the board, `docs/HANDOFF.md`, the plan, `docs/plans/README.md`, the register's NEW-792 and NEW-806; and this step: the tracker, the counts, the rows |
| RN-01 | fixed: step 2 of the block clones `--branch v0.2.0`, under one comment naming the branch to clone until the tag is published and saying that its head is not the candidate | `docs/release_notes_v0.2.0.md:43-44` |
| RN-02 | fixed in two steps: the header no longer says the version lives on the branch (the second correction); the branch is named at `:26` and in the five guides' clauses (the third) | `docs/release_notes_v0.2.0.md:4`, `:26`; the guides of RC-11 and `docs/DEPLOYMENT.md:43` |
| RN-03 | fixed as far as the owner's rule allows: what is recorded of the platform is said in the changelog's bullet and in the notes; the sentence the finding suggests was not written, and the wording is the owner's | `CHANGELOG.md:266-272`; `docs/release_notes_v0.2.0.md:33`, `:150`, `:160` |
| RN-04 | fixed in the records: the rows and NEW-806 said where the account lived and what the two documents say; this step closed the two rows it was about | the board's rows I-089, I-118 and I-119; the register's NEW-806 |
| RN-05 | fixed, with a correction to the suggested fix: the install is by path (`pip install '.[server]'` in a clone, or the built wheel's path with its extra), nothing is on a package index, and the source archive is named with what it lacks; the bare form in the READMEs and the deployment guide corrected with it | `docs/release_notes_v0.2.0.md:96`; `README.md:75`, `README_zh.md:76`, `docs/DEPLOYMENT.md:110-113` |
| RN-06 | fixed: "eight migrations (`0001` to `0009`; there is no `0004`), each with a rollback twin" | `docs/release_notes_v0.2.0.md:85`; `CHANGELOG.md:44` |
| RN-07 | fixed as far as the tree records: no floor is named and none lower is recorded as working; the runner image pins 2.1.330; `claude --version` printed 2.1.332 on the host of the correction | `docs/release_notes_v0.2.0.md:32` |
| RN-08 | fixed: the handoff is linked | `docs/release_notes_v0.2.0.md:108` |
| RN-09 | fixed: the notes say to follow their own block and bullets, because the README's prerequisite and block are I-117's other part (I-120's since this step) | `docs/release_notes_v0.2.0.md:26` |
| RN-10 | partly fixed: the notes say the two runs' records name neither version; the versions of those runs are in no record and no log of either is on the host. Dated 2026-12-01: the run after the corrections is the first whose pnpm its log names, and this step said so in the notes and the changelog | `docs/release_notes_v0.2.0.md:150` |
| RN-11 | fixed: the pre-push hook runs the gate's tier-1 steps, and `--tier 2` is run by hand | `docs/release_notes_v0.2.0.md:122`, `:150`; `CHANGELOG.md:124`, `:222-223` |
| RN2-1 | fixed: "the service has no standalone mode", and the in-process engine alone still runs one debate; "`serve`, `runner` and `doctor` have no standalone mode" | `docs/release_notes_v0.2.0.md:30`, `:106` |
| RN2-2 | fixed: where the first account is made (agents_memory's operator CLI, from its `docs/usage/accounts.md`, read in the rescue checkout and not run), the personal workspace every account has, a team's workspace, and the mailed link's mail setting | `docs/release_notes_v0.2.0.md:67` |
| RN2-3 | fixed: step 5 of the upgrade says each way serves one machine, and that reaching it from other machines is the remote path, which the candidate does not claim; the first highlight is qualified | `docs/release_notes_v0.2.0.md:10`, `:118` |
| RN2-4 | not fixed as asked: the notes said that I-119's open row held what else is recorded of the platform, the sentence the finding asks for reporting what the hosted workflow ran. Dated 2026-12-01: this step closed that row into I-037's, so the notes and the changelog state the platform fact itself and send the reader to I-037; the wording is the owner's | `docs/release_notes_v0.2.0.md:33`, `:150`; `CHANGELOG.md:266-272` |
| RN2-5 | fixed: step 3 of the block exports the token, its placeholder quoted; `:32` and `:116` name the three routes | `docs/release_notes_v0.2.0.md:51`, `:32`, `:116` |
| RN2-6 | fixed: the numbers are in the highlight (51 capabilities, 46 on the CLI, 22 MCP tools), with the 29 without an MCP face in the file's three groups | `docs/release_notes_v0.2.0.md:12` |
| RN2-7 | fixed: this entry's section dated 2026-12-01 on what the corrections ran, and dated clauses on its two "none run" lines | this entry, `:134`, `:532` and that section |
| RN2-8 | fixed: the header says the pushed head asks in its quick start for 0022+ where 0026 is needed, its integration guide naming 0026 | `docs/release_notes_v0.2.0.md:4` |
| RN2-9 | fixed: the block's step 2 comment says to clone the branch once it carries the candidate, its head on GitHub not doing so as the notes were written | `docs/release_notes_v0.2.0.md:43` |
| RN2-10 | fixed: "Node 20.19+ with pnpm 9 or newer", pnpm 8 stopping on the lockfile, and `corepack enable pnpm` | `docs/release_notes_v0.2.0.md:31` |
| RN2-11 | fixed: `import-archive` is an operator command on the API host with `secrets.sh` sourced, filed under the credential's holder, who must be a member of the workspace and becomes the host | `docs/release_notes_v0.2.0.md:119` |
| RN2-12 | fixed: by the spec's rule for an unmet item the verdict on the candidate is **DO NOT RELEASE** | `docs/release_notes_v0.2.0.md:140` |
| RN2-13 | fixed: "in the browser or through the CLI (`agents-debate turns next`, `turns submit`), which replace the terminal human agent" | `CHANGELOG.md:67` |

By the fixers' accounts: one test was written (the guard of RC-11), every other change being a document; the clone and
checkout forms were run against a throwaway local repository standing in for GitHub and pip's dry runs in a throwaway
venv, never against GitHub (the section dated 2026-12-01 on what the corrections ran lists each with its date and
result); the document tests passed (120) and the gate's tests step alone on the final tree of each round (1507 passed,
203 skipped), with ruff, black and the secret scanner clean; nothing was tagged, released, merged, pushed or amended. No
independent reader looked at the fixes after they were made (the three recheck lists are empty).

### The Check on the final tree

The gate ran on 2026-12-01, in the lane, by the coordinator's script: `bash scripts/gate_local.sh --tier 2`, on a clean
tree (`dirty=no`), its step logs written from 00:21 to 00:45 by the host's clock (their modification times). The tree it
ran on is the review branch's tree: the head it names in the lane and `147c71e` here have one tree id
(`git rev-parse <commit>^{tree}` gives `6506d69840e5d64bd398c395ba5eff793e6210d8` for both, read by the records step
from this checkout's object store), so every result below holds for `147c71e`, the head of the review branch when these
records were written, and for the candidate as the second pass leaves it. The run came after the corrections and their
records. The summary is the gate's own summary block as the coordinator's record holds it, with two lines changed by
hand: its `logs:` line (the folder of the step logs on the coordinator's machine) is left out, and its `commit:` line
named the lane's head, a commit of the lane's branch, which these records do not name: the line says where the tree is
instead.

```
== gate_local summary ==
commit: <the lane's head of 2026-12-01; its tree is the review branch's `147c71e`'s> dirty=no
tier: 2
tests: PASS 1507 passed, 203 skipped, 2 warnings in 274.28s (0:04:34)
ruff: PASS All checks passed!
black: PASS 332 files would be left unchanged.
mypy: PASS Success: no issues found in 99 source files
web: PASS src/api/limits.json matches /openapi.json
secrets-self-test: PASS scan_secrets.py self-test passed
secrets-tracked: PASS No credential-shaped strings in tracked files.
secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
dependency-audit: PASS agents-debate distribution marked as editable
container-audit: SKIPPED docker not running
wheel: PASS wheel imports cleanly: 0.2.0
tier2: FAIL 1 failed, 200 passed, 1509 deselected in 1328.57s (0:22:08)
result: FAIL
```

Three steps do not pass, the same three as on the candidate's tree the day before (`74c4fed`: tests 1506 passed, 203
skipped; tier2 200 passed, 1 failed) and on every tree since `2f33031`, each for the owner's:

- `secrets-history` waits on the owner's rotation (I-001). Its log was counted (25 lines), not read.
- `container-audit` is SKIPPED, and `tier2` fails on one test, both for want of Docker's engine (I-089; the
  coordinator's record says the engine was not up). By the step's log the failure is
  `test_the_runner_image_completes_a_debate_with_the_cli_on_its_path` (`tests/runner/test_runner_image.py:94`, "the
  runner image test needs Docker"), and the other 200 passed.

So the Check of the second pass stands as the first pass's did: every step passes but the owner's two items. Against
the tree of the day before: `tests` is one more (1507 against 1506, the new guard of the tag a guide clones) and its
skips are 203 as before; `tier2` ran 201 tests against 201 (200 passed against 200, the one failure the same) and
deselected 1509 against 1508, the new test being collected; `black` 332 files and `mypy` 99 source files as before;
`wheel` prints `0.2.0`. Every test marked tier 2 ran: 1507 passed and 203 skipped in tier 1 make 1710 collected, of which
the step deselected 1509 and ran 201; none was skipped there, since the step fails on a skipped marked test and printed no
such line.

What the records step read of the logs, on the host that ran the gate: `tests.log`, which ends `1507 passed, 203 skipped,
2 warnings in 274.28s`, prints `face parity: 51 capabilities, 0 missing`, names the interpreter in its warning's path
(`cpython-3.14.7-macos-aarch64-none`), and whose two warnings are the same `fork()` `DeprecationWarning` of Python 3.14
in a multi-threaded process, on `tests/test_debate_concurrency_limit.py::test_debate_slot_limit_is_process_local_not_aggregate`
(NEW-774's); `ruff.log`, `black.log`, `mypy.log`, `secrets-self-test.log`, `secrets-tracked.log` and
`dependency-audit.log`, which holds its lines of the summary (the last: "agents-debate distribution marked as editable",
after "No known vulnerabilities found"); `wheel.log`, which holds `Successfully built agents_debate-0.2.0.tar.gz and
agents_debate-0.2.0-py3-none-any.whl`, `No credential-shaped strings in artifacts.`, `boundary clean (127 members)` for the
wheel and `(133 members)` for the source archive, and ends `wheel imports cleanly: 0.2.0`; `web.log`: its install's own
line `Done in 412ms using pnpm v10.29.2`, then `typecheck` (`vue-tsc --noEmit`), `lint` (`2 problems (0 errors, 2
warnings)`, NEW-772's two), `test` (`Test Files 56 passed (56)`, `Tests 407 passed (407)`), `test:locales` (11 passed),
`build` (`built in 751ms`) and `check:api`, whose last two lines say both generated files match; `tier2.log` whole (the
dots, the one failure and its last line); and the three setup logs (`tier2-pg.log`, the container of the throwaway
Postgres started; `tier2-ad-setup.log`, three roles created and `0001_tenant.sql` to `0009_claim_running_cap.sql` applied;
`tier2-am-setup.log`, which ends at `0026_claim_provenance_source_label.sql`). `container-audit` left no log file, and
`tier2-am-platform.log` (the platform's own) was not read. The log names no Node: the step prints none. The host's
`node --version` printed v25.6.0 and `pnpm --version` 10.29.2 when the records step ran them after the gate, in its own
shell; v25.6.0 is outside the three ranges the notes quote for the web unit tests (`docs/release_notes_v0.2.0.md:31`),
whose 407 tests passed on it. This is the first recorded run whose pnpm can be named (RN-10); the records step made the
notes say so (`:150`).

The gate's web step ran whole on the final tree, `install` included, and its unit tests are 407 in 56 files, as on every
tree since wave O's. agents_memory's gate has no run on this day: nothing of agents_memory changed in the candidate, and
its last run is the clean-environment one of 2026-11-28 on `4a980994`, in [the final records](2026-11-28-rescue-final-state.md).

### The board

- **Closed, three rows, and opened, one.** The ask of this step put it so: I-117 closed by the correction, I-118 closed
  as no row, I-119 reworded or closed into I-037's row, taking the smaller true record. What was done, and why:
  - **I-117 is closed** by the corrections `46fb6bd` and `39d5fd2`: the notes say where this version lives, their step 2
    clones the tag, and the guides say what a plain clone gives and what replaces it (NEW-792, the one High of the
    candidate's reads, fixed). The row's other part, two lines of the README that the notes correct and it does not
    (NEW-808, NEW-809: Node 20+; no virtual environment in the block), is still on the tree, and an open finding needs
    an open row (the goal's first condition); the ask named no row for them, so **I-120 was opened** to carry them, the
    dev worker's, neither blocking a release. The notes' last bullet names it (`docs/release_notes_v0.2.0.md:160`).
  - **I-118 is closed as no row.** It asked the owner to decide the reference workflow's triggers before any tag. The
    owner's rule is to leave the workflow file alone and to add, fix, wait on and report nothing of GitHub Actions (the
    goal's line 41; F12), so no decision is asked for and nothing waits on the owner there; the file is left as it is,
    and whether to delete it stays the owner's call, as F12 says. NEW-805 closed with the row.
  - **I-119 is closed into I-037's row**, the smaller true record. Reworded in place, the row would have said what the
    notes already say (no run of the local gate on Linux, or on Python 3.13, is recorded for this tree, and both images
    run that platform) and would have asked the dev worker for nothing that can be done without the workflow's log, which
    the rule keeps out; closed into I-037, the fact has one home, beside the headless run of the runner image and the
    systemd start that already wait on the owner's Linux run, and the board is one row the smaller. I-037 carries the
    clause, dated; the notes and the changelog state the fact and send the reader to I-037 (`docs/release_notes_v0.2.0.md:33`,
    `:150`, `:160`; `CHANGELOG.md:266-272`). NEW-806 closed with the row. The row's account of the hosted workflow's run, which
    the correction's author had read on GitHub, left every open record with the row: the board, the handoff, the plan, the
    plans board, the tracker, the notes and `CHANGELOG.md` name neither the run nor its counts since this step, and this
    section reports none of it. On the tree it stands in two files, each line a record of what was found at its time. In
    this entry's first pass, every place dated since: the section on the row's second commit (`:167-179`); the reader's
    list (`:247`); two rows of the table of fixes (`:292-295`); three bullets of "What the fixes left open" (`:322-330`);
    the row's six notes under "New findings" (`:427-429`); "The board", its opened rows and the I-089 note (`:453-457`);
    the third choice's bullet (`:488-490`) and two bullets of the fourth (`:496-497`, `:500-503`); and "What stays open"
    (`:524`, `:542`). In the register (`docs/review/2026-11-21-three-layer-review/43-new-findings.md`): the first pass's rows
    NEW-795, NEW-799, NEW-802, NEW-805, NEW-806 and NEW-807 (`:803`, `:807`, `:810`, `:813-815`) and the second pass's NEW-815,
    NEW-820 and NEW-832 (`:823`, `:828`, `:840`), whose Finding, Evidence and Fix cells keep what their authors raised of
    it, the counts included, and whose statuses say what became of them. None of those rows was rewritten, and the first
    pass's lines keep their words: whether either is to be changed under the owner's rule is the owner's word, the rule
    being the owner's; and the board's rows keep their account in this repository's history, at `147c71e` and before.
- **Dated, two rows:** I-037 (the clause above); I-089 (the gate ran once more with the same answer for it; and its note
  of 2026-11-30 held an account of a hosted workflow's run, which left the row under the rule and stays in the file's
  history; what stays is the gate's own: its audit of the two images and the runner image's test have no run on the
  candidate's tree).
- **Counts:** the Open table holds 37 rows: 36 that wait, and I-032 with a closed status; the Closed table holds 83.
  Before this step: 39 (38 that wait) and 80.

### The four choices that are the owner's before any tag, unchanged

Asked of the owner on 2026-11-30 and unanswered when the plan's section was written; unanswered when the first records
were, and when these are. No row of the plan tags, releases or merges until the owner's word, and nothing here is a
recommendation. The second pass changes none of the four; it takes the account of the reference workflow out of the third
and the fourth, as the owner's rule requires, and leaves each choice where it stood:

1. **The scope: agents_debate alone, or agents_memory first from its rescue branch.** The candidate runs only against
   agents_memory's `rescue/2026-11-21-memory-hardening`, the branch of its pull request #16 (migration 0026's rule and
   `recall_investigation`'s `with_items`), and, by the notes and the handoff, no released version of agents_memory carries
   them. Nothing of agents_memory changed in the candidate or in its second pass.
2. **The number: 0.2.0 is proposed, and built,** in the four places that name it, held by one test. The second pass
   added the tag the guides clone to what a test holds; another number is the four places, `uv lock` and the six lines
   that name the tag, the test needing no edit.
3. **Where the tag points: the review branch's head, or `main` after the owner merges the pull requests.** The review
   branch's head is `147c71e` and, after this step, this records commit on it; the remote's head is `24c7cee`, so the
   candidate's nine commits and its records are not pushed. `main` is `981a27c`: version 0.1.0, `gui/` and no `web/`; a
   plain clone gives it, which is why the notes now say how the tag and the branch are cloned. What a push of a tag or of
   `main` starts is not reported in these records since the second pass (the owner's rule).
4. **How the release treats the gate's three owner items.** I-001, the rotation: `secrets-history` fails on every tree,
   the final tree included, until the keys are rotated at their providers and the dead blobs listed. I-089, Docker's
   engine: `container-audit` is SKIPPED and the runner image's one tier-2 test fails for want of it on the final tree as on
   every tree since `2f33031`; their last passing run in the gate is on the tree of 2026-11-27. I-068, the debater's
   login: the live proof's ninth clause and the live read canary have no passing run on any tree. Each with its command in
   the handoff's "Blocked on the owner". By the acceptance spec's own checklist, which asks for a green gate on the
   target commit and for the credentials rotated, the candidate is not `RELEASE_READY`, and by the spec's rule its
   verdict is DO NOT RELEASE, as the notes say (`docs/release_notes_v0.2.0.md:140`). A tag is the owner's word on
   whether to release with the three open, named in the notes, or to close them first.

**In every document this step wrote: nothing is tagged, released or merged.** `git tag --list` shows `v0.1.0` alone.

Dated 2026-12-04: the owner's word answered the four ("yes please", taken as it was offered: agents_debate alone,
`v0.2.0` on the head of the review branch when the tag was made, `7d04a34`, the three items open and named in the
notes), and 0.2.0 is tagged and released: [the release's record](2026-12-04-release-0.2.0.md).

### What stays open, and why

On the [board](../issues/README.md) the Open table holds 37 rows: 36 that wait, and I-032 with a closed status. Each
that waits, with why it is open and whose it is, is in the handoff's Next; what this step changes in it:

- **the owner's, before any tag:** the four choices above. I-118 no longer asks a decision.
- **the dev worker's, before the tag if the owner wants the notes to stand alone:** I-120 (the README's Node version and
  a virtual environment), the second half of I-117; the notes say where this version lives, so a reader who installs
  from them is no longer blocked. A run of the local gate on Linux, or on Python 3.13, is the owner's with I-037's two
  live checks.
- Everything else is as the records of wave O and of the candidate's first pass left it.

### New findings

- **The lane's review's six, NEW-812 to NEW-817:** RC-9, RC-10 and RC-14 Medium, the rest Low; all fixed, RC-12 as far as
  the owner's rule allows and RC-14 in two steps (the documents by `33a5710`, the tracker, the counts and the rows by this
  records commit). No verdict stands for any.
- **The first notes reader's eleven, NEW-818 to NEW-828:** RN-01 to RN-03 Medium, the rest Low; fixed in `39d5fd2`, RN-02
  again in `0efbfe3`, RN-04 in `33a5710` and by this step, RN-03 as far as the owner's rule allows and RN-10 partly (the
  versions of the two earlier runs are in no record). No verdict stands for any.
- **The second notes reader's thirteen, NEW-829 to NEW-841:** RN2-1 to RN2-5 Medium, the rest Low; fixed in `0efbfe3`,
  RN2-7 in `147c71e`, and RN2-4 closed under the owner's rule, its wording the owner's to change. No verdict stands for
  any.
- **The correction's two notes that are no read's finding, NEW-842 and NEW-843:** the owner's rule against the first run's
  records (closed by `33a5710` and this commit: no F ruling, the rule being the owner's own), and the citations the
  records step was to read again (closed the same way). The correction's other eight notes are each a finding of the
  three reads: the deployment guide's plain clone is RC-9's, the records made untrue RC-14's, the tag name in six
  untested places RC-11's, the pushed head RN-02's and RN2-9's, the README's two lines NEW-808's and NEW-809's, the gate's
  runs on earlier trees RC-13's, the platform's wording RC-12's, and the two claims about agents_memory rest on the
  handoff's record as before.
- **The register now:** 843 new findings, 807 fixed, 36 open. The open ones, each with its written reason and its open
  row: the thirty-four that were open before the candidate's reads (listed under "New findings" above), and the
  candidate's NEW-808 and NEW-809 at I-120. Of the five the first pass left open, three are closed since (NEW-792,
  fixed; NEW-805 and NEW-806, with their rows) and two moved to I-120. The generator counts every row whose status does
  not start with "open" as fixed; among the thirty-two of this pass, one is partly fixed (NEW-827) and three as far as
  the owner's rule allows (NEW-815, NEW-820, NEW-832). 47 of 48 root causes closed; the second pass closes none.

### The lane's hashes

The fixer's records (`33a5710`) and the records after the third correction (`147c71e`) named the commits of the lane's
branch in the records: the three commits of the lane's branch that the second pass cherry-picked stood in 32 places of six files (the handoff 10, the board 6,
the plan 6, the plans board 2, the register 3 and this entry 5). A commit of the lane's branch resolves only there, and
the register's own head says its commits are on the review branch. This step replaced each by the commit the review
branch carries, of the same patch and the same tree (`46fb6bd`, `39d5fd2`, `0efbfe3`); no other word of those places
changed. The commit bodies keep the lane's five, as git writes them at a cherry-pick, and no commit is amended.

### What was not run

- **By the corrections and the fixes, by their accounts:** the gate as a whole (it then ran, above); tier 2; mypy and the
  web checks outside the gate; any live check; any CLI login; anything against GitHub (the clone and checkout forms were
  run against throwaway local repositories); agents_memory's side (its first-account command was read, not run).
- **By the reads:** no skeptic's verdict on any of the thirty findings, and no second read of the fixes. Each reader ran
  one tier-1 file and no gate, tier 2, server or Docker; what the review ran is not recorded here.
- **By the gate:** `container-audit` (SKIPPED) and the runner image's test, for want of Docker's engine (I-089);
  `secrets-history` until the rotation (I-001). agents_memory's gate, on any tree of this day.
- **Still not run from before the candidate:** the live proof on any tree after its script (`726ba45`; I-068); the live
  read canary of condition 3 (I-068); agents_memory's browser suite (I-090); the live Feishu group check (I-033); the two
  live checks of row 10.2 (I-037); a run of the local gate on Linux, or on Python 3.13 (I-037's row since this step); a
  second machine (I-060); the recall index case on a platform with an index (I-086); the real Codex CLI as a debater
  (I-082); the API image started (no test or script starts it).
- **By the records step:** the gate, every tier-2 test and live check, the web unit tests and checks, the canaries, the
  recall index case, `uv`, the build and the artifact checks, `scan_secrets.py --history` and `--candidate`, and anything
  on GitHub or agents_memory's side. It ran what the last subsection lists.

### The records this step wrote

- This section; its line in [the changelogs' index](README.md).
- Two documents of the candidate itself, because the facts of this step had made them untrue (the house rule; the
  record-keeper's sentences, not the row's account of the product): `docs/release_notes_v0.2.0.md`, five lines in place,
  the file keeping its 160 lines (`:33` and `:150`, which sent the reader to I-119's open row and now send it to I-037
  and name the run of 2026-12-01 and its pnpm; `:132` and `:134`, which said no run on a later tree is recorded; and
  `:160`, the list of the rows opened after the notes, which now says they are closed and names I-120); and
  `CHANGELOG.md`, three places in the 0.2.0 section, the file keeping its 321 lines (the figures of the register, `:237-238`;
  the gate's bullet, `:243-250`, which names the run of 2026-12-01; and the bullet on Python 3.13 and Linux, `:266-272`,
  which sends the reader to I-037).
- This entry's earlier lines: dated clauses in place, no line moved, where a line had become untrue (the head's count of
  the rows, "What this entry is", "The register now", "The board", the third and the fourth of the four choices, "What
  stays open", "What was not run", "The tally", "The pushed head", "Why RN-1 is open"); and the lane's hashes ("The lane's
  hashes", above).
- The plan's [release candidate section](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md): the
  table's row with the second pass's commits and what became of the three rows; a second Check paragraph with the gate's
  run on the final tree; and a dated clause on the plan's status line.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): the release candidate
  step still `done as prepared`, its status, evidence and `blocked_on` updated (the tag and the release waiting on the
  owner's word); `main.status`, `main.next_evidence` and `updated_at`; and one line, the 56th, in its history. Its other
  steps are as they were. Its first-pass narrative lost the workflow's run, dated.
- The [board](../issues/README.md): the paragraph naming where rows I-117 to I-119 came from and what closed them; the
  three rows moved to the Closed table; I-120; the dated clauses on I-037 and I-089; and the counts.
- The [handoff](../HANDOFF.md): its State block (the heading; condition 1's counts; condition 2's tree; condition 3's
  tree and counts; condition 6's sentence on the reads; condition 7's; "Where the work is", with the second pass's
  commits; "Done", with what the second pass built; "The gate", with the new summary; "Blocked on the owner", the four
  choices without the workflow's account, I-118 gone from Decisions and from the paragraph on rulings; Next, with the
  four choices first and I-120 in I-117's and I-119's places; and "New findings while working"), and one line of its
  Recent slices, the older rows byte for byte.
- The [plans board](../plans/README.md): the rescue plan's row (the second pass, the counts, the next action).
- The register's data: thirty-two rows in the coordinator's `new_extra_release2.json` (NEW-812 to NEW-843); six statuses
  in its `status_override.json` (NEW-792, NEW-805, NEW-806, NEW-808 and NEW-809, and NEW-803 to carry a dated clause the
  committed register held and no data file did); and two cells of `new_extra_release.json` taken from the committed
  register for the same reason (the fixer's and the last records step's in-place edits of NEW-792 and NEW-806, which the
  generator would have reverted), with their lane hashes replaced. `43-new-findings.md` was generated again: the
  thirty-two new rows, the six statuses, NEW-806's evidence and the count line changed, nothing else.
- Not changed: the README, the install guides and the deployment guide (the fixes' documents, as `0efbfe3` left them);
  the design files (no ruling); the changelogs of the earlier days; `tests/README.md`; `web/README.md`; the live proof's
  evidence folder.

### The tally

- The generator prints `843 findings 36 open 27 Critical/High`, and the register's own line reads "843 new findings; 807
  fixed, 36 open". It counts every row whose status does not start with "open" as fixed.
- This step's thirty-two rows (NEW-812 to NEW-843) are eleven Medium (NEW-812, NEW-813, NEW-817 to NEW-820, NEW-829 to
  NEW-833) and twenty-one Low; all closed, one partly fixed (NEW-827) and three as far as the owner's rule allows
  (NEW-815, NEW-820, NEW-832).
- Before this step: 811 rows, 39 open. Three closed since (NEW-792, NEW-805, NEW-806) and two moved to I-120.
- Root causes: 47 of 48 closed; RC-01 waits on the owner. The second pass closes none.
- Board: 37 rows in the Open table (36 that wait and I-032 with a closed status), 83 in the Closed table. Before: 39
  and 80.
- Rulings: F1 to F109; none written. No RULING NEEDED stands without an F row since I-118 closed as no row.
- The three reads: the lane's review three Medium and three Low; the first reader of the notes three Medium and eight
  Low; the second five Medium and eight Low; no Critical and no High; all fixed.
- The gate on the candidate's final tree: FAIL, for the owner's two items (I-001, I-089), as on every tree since
  `2f33031`; tests 1507 passed, 203 skipped; tier2 200 passed, 1 failed; the web step's unit tests 407 passed in 56 files;
  the wheel imports cleanly as 0.2.0.
- Tagged, released, merged, pushed: nothing.

### Notes

- **The date and the file.** This section is dated 2026-12-01 by the host's clock (CST, UTC+8), the gate's run and the
  third correction being after midnight of that day; by UTC they are of 2026-11-30 after 16:00. The run's ask named
  `docs/changelogs/2026-12-01-release-candidate-0.2.0.md` and said to add a section to the candidate's changelog already
  on the branch, which is this file; so the section is here and no file of that name was opened. The tracker's history
  line carries the UTC time, as its lines before it do.
- **The gate's `commit:` line.** As in the first Check: the summary names the lane's head, which a document of this
  repository does not name; the line says where the tree is, and any reader can ask `git rev-parse 147c71e^{tree}`.
- **Line numbers** in this section are those of the tree this commit carries. In this file no line above this section
  moved (every change in place, 980 lines before it); the notes keep 160 lines and `CHANGELOG.md` 321, so no citation of
  theirs moves. The handoff, the board, the plan and the plans board moved lines (the handoff 564 to 581, the board 194
  to 201, the plan 557 to 581), and the register's earlier rows cite them as they were on their own trees.
- **I-120.** The ask closed I-117 and named no row for its second half; the records step opened one rather than leave
  two open findings on a closed row, and says so here, in the board's paragraph and in the history line.
- **I-119.** Closed into I-037's row, the smaller true record ("The board"). What is true without the workflow is said
  where a reader looks: the notes' prerequisite and "Where the gate has run", the changelog's bullet, I-037's row. The
  wording of what is recorded of that platform is the owner's to change (RN-03, RN2-4).
- **The scanner's targets.** `redact_scan.py` reads the review folder, the plan's folder, the first review's changelog,
  the handoff and the board, not this entry, the changelogs' index, the notes, `CHANGELOG.md` or the data files; the
  last subsection runs its patterns over those too.

### Checks run while writing these records

Run by the records step before this subsection was written, again after it was written and once more after its last
edit, on the tree this commit holds; the gates themselves were not run by it. Paths and line numbers are those of the
tree this commit carries.

- From the review checkout: `git log`, `git merge-base --is-ancestor` and `git patch-id --stable`, on `git diff-tree -p`
  of each, over the five commits `46fb6bd..147c71e` and their five sources in the lane, the latter read from this
  checkout's object store (no command was run in the lane)
  - each of the five exists on the review branch and is an ancestor of its head, in the order of the table under "The
    commits", and each carries the same patch as its source and one tree with it: the same patch id, five times;
    `git rev-parse <commit>^{tree}` gives `6506d69840e5d64bd398c395ba5eff793e6210d8` for the lane's head the gate names
    and for `147c71e`; `git diff --shortstat 53fdcf5 147c71e` is 15 files, +194 and −117
  - `git rev-parse --short origin/review/2026-11-21-three-layer-review` and its reflog: `24c7cee`, its last push at
    14:50 by the host's clock on 2026-11-30, none since; `git tag --list`: `v0.1.0` alone; `git config core.hooksPath` is
    unset; `main` is at `981a27c`, its `pyproject.toml` reads 0.1.0, and `git ls-tree --name-only main` has `gui/` and no
    `web/`
- The gate's step logs of the run on the final tree, read on the host that ran the gate, in the folder its summary names
  - `tests.log` (the dots, `face parity: 51 capabilities, 0 missing`, the warnings summary and its last line), `ruff.log`,
    `black.log`, `mypy.log`, `secrets-self-test.log`, `secrets-tracked.log`, `dependency-audit.log`, `wheel.log` (the
    build's list and its last lines), `web.log` (each command it runs and the lines that summarize it, with its install's
    line naming pnpm), `tier2.log` whole (the dots, the one failure and its last line) and the three setup logs;
    `secrets-history.log` was counted (25 lines), not read; `container-audit` left no log file; `tier2-am-platform.log`
    (the platform's own) was not read
- On the host that ran the gate, after it: `node --version` v25.6.0 and `pnpm --version` 10.29.2
- The tree at `147c71e`, read for every place this section cites, and the two documents the records step then changed
  (`docs/release_notes_v0.2.0.md` and `CHANGELOG.md`) again on the tree of the records commit: the notes whole;
  `CHANGELOG.md` (its 0.2.0 section); the README's, the mirror's and the two install guides' clauses and Node lines;
  `docs/DEPLOYMENT.md:43` and `:110-113`; `ENVIRONMENT.md:35`; `tests/test_version_is_one_thing.py` whole;
  `Dockerfile:18`, `:47` and `:54`; the goal's line 41 and the design README's F12 row; `.github/workflows/ci.yml`'s
  `on:` block and its README; `docs/changelogs/2026-11-27-final-whole-system-review.md:274`; the board, the handoff, the
  plan's section and status line, the tracker and its history, and the register's rows NEW-792, NEW-803, NEW-805,
  NEW-806, NEW-808 and NEW-809 as committed
- From the tooling folder: `python3 gen_new_findings.py`, each time after a data file changed (four times)
  - `843 findings 36 open 27 Critical/High` (exit 0) each time. `git diff` of the generated file against the committed
    one: the thirty-two new rows; the statuses of NEW-792, NEW-805, NEW-806, NEW-808 and NEW-809; NEW-803's status and
    NEW-806's evidence, carried from the committed register; and the count line, nothing else (38 insertions, 6
    deletions; 822 lines before, 854 after). Before any change, a dry copy of the generator, writing outside the
    repository, printed `811 findings 39 open 27 Critical/High` on the data as it stood and differed from the committed
    register in exactly the three cells no data file held (the two statuses and the one evidence named above), which this
    step wrote into the data. `status_override.json` was read and written back in its own format (indent of one, a final
    newline), six keys added; the two other data files in theirs.
- From the tooling folder: `python3 gen_register_plan.py <the review folder>`, after the plan file changed
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0);
    `01-findings-register.md`, `40-remediation-plan.md`, `41-fix-list.md` and `42-fix-list-part-2.md` came out byte for
    byte as committed (`git status` names none of them).
- From the tooling folder: `python3 redact_scan.py`, its whole output read
  - files 65 hits 766 (exit 0; run before this subsection was written, after it and after its last edit, its output
    byte for byte the same): 760 uuid (in the eight files of the live-proof bundle and one in design 40 line 178) and
    6 ip (one in `01-findings-register.md` line 328, and five in `43-new-findings.md`, in lines 33 and 133, the rows of
    NEW-025 and NEW-125: example addresses, as the earlier records found); no other pattern. The count is the one the
    first pass counted; the new rows added none.
- The scanner's eight patterns and its exemption for slugs and paths, over whole files it does not read: this entry,
  `docs/changelogs/README.md`, `docs/release_notes_v0.2.0.md`, `CHANGELOG.md` and the three data files: no hit in any.
- From the review checkout:
  `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py
  tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.43s before this subsection was written and in 0.52s after it (exit 0 all three times, the third
    after the block's last edit), the count of the earlier records steps.
- From the review checkout: `.venv/bin/python scripts/scan_secrets.py`, with every file of this step staged
  - No credential-shaped strings in tracked files. (exit 0 each of the three times).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history)
  - the tracker parses (version 2, 20 steps, the release candidate step the last); the step has `status`, `evidence`,
    `owner` and `blocked_on`; its other 19 steps and the file's other keys are as committed but `main.status`,
    `main.next_evidence` and `updated_at`. The history's 56th line has the keys of the 55th and its `rows`, `lane`,
    `evidence`, `blocked_owner`, `new_findings` and `root_causes_closed`, is ASCII, in order of time, and its `at` is the
    tracker's `updated_at`; its first 55 lines are as committed.
- The board and the register
  - 37 open rows of six cells and 83 closed rows of three, no id in both tables and none twice; the Open table in the
    order of its ids; of the register's 36 open rows, 34 name a row of the Open table in their Status and the other two
    (NEW-582 and NEW-690, whose issue rows are in agents_memory) are named by the Source cells of I-090 and I-091. Every
    `NEW` id a board row names is a row of the register. The board's count line matches its two tables.
- A script of the records step over the added lines of the ten files and of the data files: every hex token of seven to
  forty characters, every relative link, and every citation of a path and a line
  - 36 distinct tokens are commits on the review branch (`981a27c`, the tip of `main`, among them, the review branch
    holding `main`'s history), six are no object of this repository (agents_memory's `4a980994`, `4e6b8ccd`, `917fe882`,
    `a9c1f205` and `e6a06df8`, in sentences carried from the first Check, and the number of a hosted run, in the register's
    row NEW-806 as the first pass wrote it), one is a tree id; none is a commit of a lane's branch alone, and no
    lane hash is in any tracked text. 54 relative links on the added lines, each resolving to its file. 275 citations of
    a path and a line in 42 files, none unresolved, none out of bounds.
  - no worktree's name, no local path, no user's name, no address and no key's shape on the added lines.

### Corrected after an independent reader read these records

An independent reader read this section's records on 2026-12-01, after they were committed (`becd274`), against the tree
at `becd274`, and found five errors (RV-1 to RV-5); the scans found nothing. Each was read again in the tree before its
line was changed, by the commands the block at the end names. No coordinator data file was wrong, so no row of the
register changed and `gen_new_findings.py` did not run. The lines above keep their words except where this subsection
says a line was changed in place. No status, count or state of the register or of the board moved: RV-5 corrects a number
in two records (two findings said to be fixed as far as the owner's rule allows, where the register has three). The
errors of a records step get no `NEW` id.

**What the reader found, and what changed.** The line numbers are those of the tree at `becd274`, unless a line says
otherwise; this correction moves none above the sentence it rewrote.

- **RV-1. A sentence broken.** The records step rewrote the second line of the board's count paragraph to end at "...
  opened three rows and closed none." and dropped the "By the" that joined it to the third, which begins "records of wave
  N they were 34 and 79" (`docs/issues/README.md:50-51` on `becd274`); the figures, 37 and 83, were right. Changed in
  place: the two words are back.
- **RV-2. Rulings undated.** The first pass's "Rulings" section (`:415-417`) and its tally's Rulings bullet (`:600`) still
  said that one RULING NEEDED stands without an F row and is the owner's decision (I-118), where this section and the
  handoff say none stands since I-118 closed as no row. Changed in place: both carry a dated clause.
- **RV-3. Lines left undated.** This section says dated clauses stand where a line of the first pass had become untrue
  and names "The tally" among the places dated; but the tally's first bullet alone was, and these lines of the first pass
  still said, with no clause, that the three rows were open: the fixes table's RN-13 row (`:299`, NEW-809 open at
  I-117); the three bullets of "What the fixes left open" (`:318-330`, open at I-117, at I-118 and at I-119); under "New
  findings" the notes reader's thirteen (`:424`, RN-1 open at I-117), the row's six notes (`:427-429`, open at I-118 and
  at I-119) and the fixer's two remainders (`:432-433`, open at I-117); and the tally's rows bullet (`:595`, five open),
  its Board bullet (`:598-599`, 39 and 80) and its two reads bullet (`:602`, one High left open). Changed in place: each
  carries a dated clause now, no line moved above this section.
- **RV-4. A sentence that understated where an account stands.** Under "The board" this section said that the account
  of the hosted workflow's run, which the correction's author had read on GitHub, "is in no open record since this step:
  it stays in this file's history". The first correction made the sentence name two places, this entry's first pass at
  the section on the row's second commit and two rows of the table of fixes, and the register's NEW-805 and NEW-806; a
  second independent read found that still short (RV-6, in the next subsection). Changed in place by the first correction:
  the section on the row's second commit carries a dated clause, and the sweep's sentence names no run's number; by the
  second: the sentence under "The board" names every place by a script's markers, eleven of the first pass and nine rows
  of the register, and says that the register's rows keep what their authors raised of it and were not rewritten, whether
  they are to be being the owner's word, the rule being the owner's. What stands: the board, the handoff, the plan, the
  plans board, the tracker, the notes and `CHANGELOG.md` name neither the run nor its counts.
- **RV-5. Two where three.** The plan's second-pass paragraph
  (`docs/plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md:527-528`) and the tracker's `main.status`
  and the release candidate step's evidence said two findings were fixed as far as the owner's rule allows (RN-03,
  RN2-4), where this section and the register say three, RC-12 among them (NEW-815, NEW-820 and NEW-832). Changed in
  place: all three say three. The 56th line of the tracker's history keeps "two" in its evidence, the file being
  append-only; its 57th line says which three.

The handoff's condition 7, the plan's status line and the tracker's `main.status` say that these records have been read
once by an independent reader; the tracker's history has one line more, its 57th, `records-corrected`, and its 56th keeps
its text, the file being append-only. The board, the plan and the tracker have as many lines as on `becd274`; the handoff
has two more (its condition 7's clause runs over three lines where its sentence ran over one).

**Checks, run on the final text of this correction.** `gen_register_plan.py` ran after the plan changed and before this
block was written; the scan, pytest and the secrets scanner ran before this block was written and again after it; the
rest ran on the text as it stands:

- Each finding, read in the tree at `becd274` before its line was changed: `git show becd274:docs/issues/README.md`, its
  lines 50 and 51 (the first ending "closed none.", the second beginning "records of wave N"), and `git show
  147c71e:docs/issues/README.md`, its lines 44 and 45 (the first ending "closed none. By the", the second beginning
  "records of wave N"); this entry's lines 299, 318 to 330, 415 to 417, 424, 427 to 429, 432,
  433, 595, 598 to 600 and 602 (each read whole above); its lines 167 to 179 (the run's account, undated) and 292 to 297
  (dated); the register's rows NEW-805 and NEW-806 by a script (`gh run list` once in NEW-805's Evidence cell and `gh run view`
  twice in NEW-806's Evidence cell, the counts beside them read and not written here); the plan's lines 527 to 528 and the tracker's
  `main.status` and step evidence (each "two" or the two names beside "as far as the owner's rule allows").
- From the tooling folder: `python3 gen_register_plan.py <the review folder>`, after the plan file changed: the JSON line
  as before (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0), and its
  four files byte for byte as committed. `gen_new_findings.py` was not run: no data file changed, and the register is as
  committed (`git status` names it not).
- From the tooling folder: `python3 redact_scan.py`, its whole output read, before this block was written
  - files 65 hits 766 (exit 0; 760 uuid, 6 ip), before this block was written and again after it, byte for byte the
    output the second pass's runs read.
- From the review checkout:
  `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py
  tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.32s before this block was written and in 0.32s after it (exit 0 both times).
- From the review checkout: `.venv/bin/python scripts/scan_secrets.py`, with every file of this correction staged, before
  this block was written
  - No credential-shaped strings in tracked files. (exit 0 both times).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history): it parses (version 2, 20 steps,
  no step's status changed but the release candidate step's evidence, `main.status` and `updated_at`); the history's 57th
  line has the keys of the 56th and its `rows`, `lane`, `evidence`, `blocked_owner`, `new_findings` and
  `root_causes_closed`, the last three as the 56th's, is ASCII, in order of time, and its `at` is the tracker's
  `updated_at`; its first 56 lines are as committed.
- The board: 37 open rows of six cells and 83 closed rows of three, as on `becd274`; the register: 843 rows, 36 open,
  as on `becd274`.
- A script of the records step over the lines this correction added to the six files: every hex token of seven to forty
  characters, every relative link and every citation of a path and a line
  - 27 distinct tokens are commits on the review branch (`becd274` among them), two are agents_memory's (`a9c1f205`,
    `e6a06df8`, in a sentence of the handoff carried from its text); 8 relative links on the added lines, each resolving
    to its file; 16 citations of a path and a line in 11 files, none unresolved, none out of bounds. No lane hash, no
    worktree's name, no local path, no user's name, no address and no key's shape on the added lines; the number of the
    hosted run was named in no line of this section (`awk 'NR>=982'` over this file, piped to `grep -c`, printed 0); its
    counts were, in one check bullet, which the second correction took out (the next subsection).

### Corrected after a second independent read

A second independent reader read this section and its first correction on 2026-12-01, after they were committed
(`a884822`), against the tree at `a884822`, and found five errors (RV-6 to RV-10), four of them in the first correction's
own words; the scans found nothing. Each was read again in the tree before its line was changed, by the commands the
block at the end names. One coordinator data file was wrong: the statuses of NEW-805 and NEW-806 in `status_override.json`
said the hosted run's account had left the tree, false of the rows whose own cells keep it; both were rewritten, a third
status that the second pass had made untrue (NEW-807's) was dated, and `gen_new_findings.py` ran after the change. No
status, count or state moved. The errors of a records step get no `NEW` id.

**What the reader found, and what changed.** The line numbers are those of the tree at `a884822` unless a line says
otherwise.

- **RV-6. A list still short.** The sentence that the first correction wrote under "The board" in place of RV-4's
  (`:1272-1280`) said the account of the hosted workflow's run stood in "two places of the tree": the first pass's section
  on the row's second commit and two rows of the fixes table, and the register's NEW-805 and NEW-806. On the tree it also
  stood in the first pass at `:453-454` (the opened rows: the one run on Linux with Python 3.13, red), `:455-457` (the
  I-089 note: the workflow's scan of the API image) and `:488-490` (the third choice's bullet, under a clause that said
  the account had left it), and in the register (`docs/review/2026-11-21-three-layer-review/43-new-findings.md`) at `:803`
  (NEW-795), `:807` (NEW-799, the run's number and address), `:810` (NEW-802) and `:815` (NEW-807); and the second
  pass's own rows NEW-815, NEW-820 and NEW-832
  (`:823`, `:828`, `:840`) carry its counts as their authors raised them. Changed in place: the sentence names every place
  now, by a script's markers, eleven of the first pass and nine rows of the register, and says that none of those rows
  was rewritten and the first pass keeps its words, whether either is to be changed under the owner's rule being the
  owner's word. The RV-4 narrative above says the same.
- **RV-7. Statuses that said the account had left the tree.** The statuses of NEW-805 and NEW-806 in the register
  (`:813-814`) said the account "left the tree with the row and stays in the board's history", and NEW-806's that the
  owner's rule "keeps it out of the tree", while the same rows' cells hold the runs list, both commands that read the run
  and its counts; the first correction's narrative said of the two rows that their "Finding, Evidence and Fix cells keep
  it", and the history's 57th line repeated both. Changed: the two statuses in the data file say now that the rows' cells
  keep the record of what the row found, of its time, and that the account left the open rows of the board with its row,
  its text staying in the board's history, each with a dated clause naming the error; `43-new-findings.md` was generated
  again, three rows changing and the count line not. The narrative above no longer names the cells loosely. The 57th
  line of the tracker's history keeps its text, the file being append-only; its 58th says this. NEW-807's status was dated
  in the same regeneration: it said that I-089's row on the board carries a note the second pass had taken out of that
  row.
- **RV-8. Two bullets of "The board" left undated.** The first pass's "Opened, three rows" bullet (`:449-454`) ended
  "its second half and I-118 and I-119 stay as they are", and the I-089 note after it (`:455-457`) carried the workflow's
  account, with no clause of 2026-12-01, though the first correction said the lines that called the three rows open each
  carry one. Changed in place: both carry a clause. With them three clauses of the first correction's own, which were
  false, are made true: the third choice's bullet said "this bullet's account of the reference workflow left it" (`:490`),
  and two bullets of the fourth said that the workflow "is not reported in these records since the second pass" (`:497`)
  and that its sentence "is not reported since the second pass" (`:503`), while each bullet keeps its account above the
  clause. Each says now that the account in it is the first pass's, of its time, and that the owner's rule adds, fixes,
  waits on and reports nothing of GitHub Actions since.
- **RV-9. "What stays open" undated.** It still opened "the Open table holds 39 rows: 38 that wait, and I-032"
  (`:517-518`), where the board holds 37 (36 that wait) and the second pass's counterpart says so. Changed in place: a
  dated clause.
- **RV-10. A count of the run in this section.** The first correction's check bullet named a count of the hosted run's
  test job as it stands in NEW-806's Finding cell (`:1610`), where the sentence it replaced had named the run's number;
  and its own check tested the number alone. Changed in place: the bullet names the two commands alone, the counts "read
  and not written here"; and the first correction's own check says so. This correction's check runs the script's markers
  over the whole of the second pass's section from its heading: no number, address, ordinal or count of the run in it.

The handoff's condition 7, the plan's status line and the tracker's `main.status` say that these records have been read
twice by independent readers; the tracker's history has one line more, its 58th, `records-corrected`, and its 57th keeps
its text, the file being append-only. The handoff, the plan and the tracker have as many lines as on `a884822` (583, 581
and 194); this entry gains the lines of the rewritten sentence and this subsection.

**Checks, run on the final text of this correction.** `gen_new_findings.py` ran after the data file changed and
`gen_register_plan.py` after the plan file changed, both before this block was written; the scan, pytest and the secrets
scanner ran before this block was written and again after it; the rest ran on the text as it stands:

- Each finding, read in the tree at `a884822` before its line was changed: this entry's lines 449 to 457, 486 to 503,
  515 to 519 and 1272 to 1280 (each read whole above); the register's rows NEW-795, NEW-799, NEW-802, NEW-805, NEW-806,
  NEW-807, NEW-815, NEW-820 and NEW-832 by a script, each cell read for the markers named below;
  `git show a884822:docs/review/2026-11-21-three-layer-review/43-new-findings.md` for the two statuses as they stood.
- **The account's places, by a script** over this entry and the register, its markers being the run's number, address and
  ordinal, its counts, the eight runs, the scan of the API image, the two GitHub CLI commands that read it, the six
  failures, the red check and the phrase "the workflow's run":
  - in the first pass of this entry (the lines before the second pass's heading, `:982`): 170, 171, 173, 178, 247, 292,
    295, 324, 325, 326, 428, 453, 455, 489, 490, 496, 497, 500, 503, 524 and 542, which are the eleven places the sentence
    under "The board" names, each dated since;
  - in the register: the rows at `:803`, `:807`, `:810`, `:813`, `:814`, `:815`, `:823`, `:828` and `:840`, the nine it
    names;
  - in the second pass's section (from `:982`): the run's number, address, ordinal and counts in no line; the names of
    the other markers (the eight runs, the scan, the six failures, the red check) in this block alone, where they are
    named as what the script looks for, and in no line that says what the run did; the two command names in one line
    outside this block, the first correction's check bullet; and the phrase "the workflow's run" in the sentences that
    say where the account stands, in the RV-6 bullet above and in this block.
- From the tooling folder: `python3 gen_new_findings.py`, after `status_override.json` changed
  - `843 findings 36 open 27 Critical/High` (exit 0). `git diff` of the generated file against the committed one: the
    statuses of NEW-805, NEW-806 and NEW-807, nothing else, the count line as it was (3 insertions, 3 deletions).
- From the tooling folder: `python3 gen_register_plan.py <the review folder>`, after the plan file changed: the JSON line
  as before (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0), and its
  four files byte for byte as committed.
- From the tooling folder: `python3 redact_scan.py`, its whole output read, before this block was written
  - files 65 hits 766 (exit 0; 760 uuid, 6 ip), before this block was written and again after it, byte for byte the
    output the earlier runs read.
- From the review checkout:
  `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py tests/test_doc_mirrors.py
  tests/test_api_docs.py tests/test_file_sizes.py tests/test_tests_index.py`
  - 44 passed in 0.43s before this block was written and in 0.32s after it (exit 0 both times).
- From the review checkout: `.venv/bin/python scripts/scan_secrets.py`, with every file of this correction staged, before
  this block was written
  - No credential-shaped strings in tracked files. (exit 0 both times).
- The tracker (the review venv's `yaml` module on the tracker, `json` on its history): it parses (version 2, 20 steps,
  no step changed, `main.status` and `updated_at` alone of the file); the history's 58th line has the keys of the 57th and
  its `rows`, `lane`, `evidence`, `blocked_owner`, `new_findings` and `root_causes_closed`, the last three as the 57th's,
  is ASCII, in order of time, names no number and no count of the run, and its `at` is the tracker's `updated_at`; its
  first 57 lines are as committed.
- The board: 37 open rows of six cells and 83 closed rows of three, as on `a884822`, and unchanged by this correction; the
  register: 843 rows, 36 open, as on `a884822`.
- A script of the records step over the lines this correction added to the six files: every hex token of seven to
  forty characters, every relative link and every citation of a path and a line
  - no scanner pattern, no lane hash, no worktree's name, no local path, no user's name and no address on the added
    lines; the one hex token that is no object of this repository is the run's number, in the register's row NEW-806 as
    the first pass wrote it, which the diff shows whole because its status changed.

## The push, dated 2026-12-01

After the second pass's records and their two corrections were read, the review branch was pushed at 02:18 by the host's
clock on 2026-12-01, as a fast-forward from `24c7cee` to `c88fb37`: the candidate's nine commits, its records and their
corrections; the remote-tracking ref and a `git ls-remote` of the branch name `c88fb37` after it. Before the push the
coordinator read the range `24c7cee..c88fb37` with the repository's scanner against the remote's heads: 99 blobs, all text,
none skipped, no value flagged; the redaction scanner's patterns over the added lines found nothing; `scripts/scan_secrets.py`
was clean on the tree, and the document tests and the version test passed on it (68 passed). No hook is installed in the
checkout, so no gate ran at the push: the gate's result is the Check of the second pass, on the lane's tree, which is the
tree `147c71e` carries; the commits after it changed records only (the documents under `docs/` and `CHANGELOG.md`). The same commit dates this push in the three places of
the release notes that spoke of the branch's head on GitHub, in the handoff and in the tracker: the branch has carried the
candidate on GitHub since this push. The sentences above that say the candidate was not pushed are true of the moment they
were written. Pull request #3 is open, not merged, and nobody has been asked to review it; it holds everything to `c88fb37`,
and the commit that holds this line, which is pushed after it and names no hash of its own. Nothing is tagged, released or
merged.

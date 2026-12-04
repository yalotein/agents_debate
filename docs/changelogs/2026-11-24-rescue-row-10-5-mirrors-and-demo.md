# 2026-11-24 · Rescue row 10.5: Chinese mirrors (D4) and the demo videos

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-434 to NEW-462; the row's 9 open findings are named on the [board](../issues/README.md)).

Row 10.5 ran in its own worktree (`rescue/w105-docs`) in two asks, the mirrors and the videos,
and was cherry-picked onto the review branch (`ff86af5` to `f59c6a0`: 4 commits, each with the
same patch as its source). The row's review came next; its fixes were made on the lane and
cherry-picked the same way (`422e18a`, `f59c6a0`, the last commit that changed anything but
records). The row closes RC-26 and RC-53, the last two root causes that had an open plan row.
These records were written on 2026-11-24 (UTC). Their counts were made again on `f59c6a0` with
the mirror test's own reader, ffprobe and in-process runs; where they differ from the lanes'
reports, the notes at the end say so.

## What was done

- **Rule 4 (`ff86af5`, `422e18a`).** `CLAUDE.md:39` and `AGENTS.md:47-53`, each in its own file's
  words, and `CONTRIBUTING.md:59`: English is the source language of every document; the README,
  the install guide and the user guide also keep `README_zh.md`, `docs/installation_zh.md` and
  `docs/user_guide_zh.md` in step with their source, both sides changed together; and
  `tests/test_doc_mirrors.py` compares each pair. Since `422e18a` the rule also names the one
  older Chinese document, `docs/resource_citations_zh.md`: a short note of its own, not a mirror,
  that no pair holds and that the rule does not delete (NEW-458). This is decision D4's default;
  D4 itself is still the owner's to answer (I-038).
- **The three mirrors (`ff86af5`).** Each pair has the same headings outside code fences, at the
  same levels in the same order, and the same fenced code once comments are left out.
  - `README_zh.md` was brought back in step with `README.md`. Its nine second-level headings are
    all Chinese (`:23`, `:46`, `:53`, `:79`, `:176`, `:213`, `:222`, `:229`, `:238`). The facts
    that had drifted are back, by the lane's list: the citation-check paragraph, the deployment
    bullet, the repository map line, the command placeholders, 房主 for the host, the Codex
    sandbox sentence, and 空间, 回溯, 真人席位 where the mirror said 工作空间, 召回, 人类席位. Since
    `422e18a` Judge is 裁判 and provider is 提供方 (NEW-456). Counted for these records: 17
    headings, 5 fenced blocks and 40 links in each README; the 25 relative links of each differ
    only in the language switch, the two videos (each README leads with its own) and the
    resource-citations pair.
  - `docs/installation_zh.md` (64 lines): 7 headings, 2 fenced blocks and 10 links, against the
    same in `docs/installation.md`; the only retargeted link is `../README.md`, to
    `../README_zh.md`.
  - `docs/user_guide_zh.md` (306 lines): with the user guide below.
- **The user guide (`ff86af5`, `422e18a`).** `docs/user_guide.md` (565 lines, 36 headings), for
  the people who use the product: what agents_debate is; sign in by the mailed link and with the
  CLI; teams, members, invites and access keys; create a debate (the question and its decision
  brief, the roster with a table of `claude_code`, `connected`, `a2a` and `human`, the protocol,
  the review); follow a live room (room bar, stream, the ledger panel's tabs, people panel,
  catch-up card, permalinks, "Messages only", text size); take a human seat and answer a duty
  from the turn form; pause, resume and stop; the result (verdict, positions, claim map,
  evidence, concessions, open questions, blind spots, dissent) and the transcript; publish to
  memory and start a follow-up; the room's Memory tab; the Feishu Integrations page; then the
  CLI, the HTTP API and MCP in three short sections that link to `docs/api.md`. By the lane's
  report, every quoted label was looked up in `web/src/locales/en.json` and `en.access.json`,
  every screen was read in `web/src`, and every command shown had `--help` run, never a real
  debate.
- **The Chinese user guide (`ff86af5`, `422e18a`).** `docs/user_guide_zh.md`: the same 36
  headings, 5 fenced blocks identical to the English ones outside translated comments, and 10
  links, one retargeted (`installation.md` to `installation_zh.md`). Counted for these records:
  230 distinct quoted strings in its prose, 217 of them verbatim in `web/src/locales/zh.json`
  and `zh.access.json` and 13 interpolated, joined or a link's text (当前在场（n）, 房主：…, A1 受到
  B Lin 反驳 and the like); and none of 工作区, 工作空间, 召回, 人为干预, 代理人 or 主持人.
- **The guides say what runs (`422e18a`).** The review found the guide promising what the engine
  refuses (DOCS-1). A debate needs 2 to 6 debaters, not 2 to 8, and a brief of at most 10,000
  characters, not 20,000: the form and the service take 8 and 20,000, and a debate started past
  either is not run and ends as failed (`docs/user_guide.md:170-174`, `:184-186`;
  `docs/user_guide_zh.md:98`, `:104`). Five more places say what the app does: which page the
  invite mail opens, the message of a link that lost its token, where the publisher and the
  counts are, the Chinese for "Ask question", and the README's words for judge and provider
  (NEW-452 to NEW-456). The engine's cap and the brief's limit are open (I-061).
- **The mirror test (`ff86af5`, `422e18a`).** `tests/test_doc_mirrors.py` (186 lines; 56 until
  the review) has, for each of the three pairs, three tests: the same headings outside code
  fences at the same levels in the same order; the same fenced code line for line, once comments
  and a mermaid diagram's quoted labels are left out, because the mirrors translate those; and
  every relative link of the mirror resolving. The last two came with the review (DOCS-10,
  NEW-459): the test as first written let a translated command or a broken link through. Counted
  for these records with the test's reader: 17, 7 and 36 headings in the three pairs, 5, 2 and 5
  fenced blocks, 25, 8 and 6 relative links, none unresolved. `docs/README.md:10` lists the user
  guide, `:17-23` the three mirrors and `:25` the older Chinese document; `tests/README.md:11`
  names the test.
- **The demo videos (`f5f2f69`, recorded again in `f59c6a0`).** Two recordings of the web app,
  the same walk in two languages, each 1440×900 H.264 with no audio (ffprobe, run for these
  records):
  - `docs/assets/demo-video/demo.en.mp4`: the English interface with English captions, 128.64 s
    (2 min 09 s), 5,649,120 bytes (5.6 MB as the README rounds it).
  - `docs/assets/demo-video/demo.zh.mp4`: the Chinese interface with Chinese captions, 128.88 s
    (2 min 09 s), 4,891,379 bytes (4.9 MB).

  Seven steps, the sections of the user guide: arrive; set up a debate; follow it live; answer
  from the turn form; read the result; publish to memory; follow up, then stop (ruling F84). The
  agent's speeches and the judge's verdict are a script, served by the scripted CLI of
  `tests/runner/scripted.py`: no model wrote anything on screen, and both READMEs say so. The
  Chinese video keeps one English line, the reason of a recalled concession, which the server
  writes in English whatever the debate's language (NEW-460, open; the documents say so). The
  first recording was 128.32 s and 5,756,445 bytes in English and 131.32 s and 4,979,046 bytes
  in Chinese; both videos were recorded again after two captions were corrected (VIDEO-2,
  VIDEO-3). [The demo README](../assets/demo-video/README.md) says what each video shows, what
  they do not show, and that the debater is scripted.
- **Record them again.** From `<agents_debate checkout>`, one language at a time:

  ```
  AD_GATE_PG_PORT=55523 bash scripts/record_demo.sh en docs/assets/demo-video/demo.en.mp4
  AD_GATE_PG_PORT=55523 bash scripts/record_demo.sh zh docs/assets/demo-video/demo.zh.mp4
  ```

  With the agents_memory checkout elsewhere than the sibling folder `../agents_memory`, add
  `AD_GATE_AM_ROOT=<agents_memory checkout>`. `scripts/record_demo.sh` (32 lines) starts the
  gate's throwaway stack (`scripts/gate_tier2.sh`: a Postgres container and the agents_memory
  platform on loopback, removed on exit) and runs `scripts/record_demo.py` (192 lines) with
  `record_demo_walk.py` (353), `record_demo_take.py` (187), `record_demo_text.py` (324) and
  `record_demo_cut.py` (379). By the fixer's report, both final videos came from exactly these
  two commands, run with the committed script, one stack at a time, each exit 0. The command
  needs the `dev` extras, Playwright's Chromium, the built web app, `ffmpeg` and `ffprobe`, Apple
  Container or Docker, and an agents_memory checkout with its own `.venv`.
- **The recorder's tests and the indexes (`f5f2f69`).** `tests/test_record_demo.py` (491 lines)
  and `tests/test_record_demo_pass.py` (203 lines), 25 tests: the script played through the
  hub's ledger, every caption and every wait of the walk, the cut and its notes, the pointer,
  and the ffmpeg pass on small recordings. `README.md:17` and `README_zh.md:17` carry the
  walkthrough line, each README leading with its own video; `docs/assets/README.md` indexes the
  folder; `scripts/README.md` and `tests/README.md` list the recorder and its tests.

## Review and checks

- **The 10.5 review: 13 findings** (DOCS-1 to DOCS-10, VIDEO-1 to VIDEO-3): 1 High, 1 Medium and
  11 Low. The skeptic confirmed the High (DOCS-1); Medium and Low findings get no skeptic, so
  their verdict is NOT TESTED; none was refuted. By the two commits' messages, the fixer
  confirmed each before changing anything, in the code or the document, on a frame of the video,
  or by running it.
  - Fixed in `422e18a` (ten): DOCS-1's documents (2 to 6 debaters, 10,000 characters), a link
    that went one folder too high (DOCS-2), three sentences of the guide that did not match the
    app (DOCS-3 to DOCS-5), the Chinese for "Ask question" (DOCS-6), Judge and provider in
    `README_zh.md` (DOCS-7), two Chinese cells in English documents (DOCS-8), the fourth Chinese
    document named in rule 4 (DOCS-9), and the mirror test's reach (DOCS-10).
  - Fixed in `f59c6a0` (two): a Chinese caption that used a state word no screen shows, and a
    caption that promised what its shot does not show (VIDEO-2, VIDEO-3); both videos were
    recorded again.
  - DOCS-1, the High, is a finding about a document, and the document is what changed: it is
    closed with its fix (`NEW-450`). What it uncovered, the engine's cap and the brief's limit,
    is a row of its own on the board, I-061.
  - VIDEO-1 is made true in the documents and stays open as a Medium the row defers (`NEW-460`,
    I-067): the Chinese video keeps one English line until the hub writes the reason in the
    debate's language.
- **The gate on the merged tree**, run by the coordinator at `f59c6a0` (row 10.5 with its review
  fixes):

  ```
  commit: f59c6a0098f9561096e45dee9cdf44dfdd47b4cc dirty=no; tier: 2; tests: PASS 1009 passed, 146 skipped, 2 warnings in 184.61s; ruff: PASS; black: PASS 274 files; mypy: PASS 92 source files; web: PASS src/api/limits.json matches /openapi.json; secrets-self-test: PASS; secrets-tracked: PASS; secrets-history: FAIL (I-001, plan row 0.1); dependency-audit: PASS; container-audit: PASS; wheel: PASS 0.1.0; tier2: PASS 146 passed, 1009 deselected in 862.30s; result: FAIL
  ```

  Every step passes but `secrets-history`, which waits on I-001. The step logs of that run were
  read again for these records: `tests`, `tier2`, `ruff`, `black`, `mypy`, `web`,
  `secrets-self-test`, `secrets-tracked`, `dependency-audit` and `wheel` hold those lines;
  `secrets-history` was counted (25 lines), not read; `container-audit` was not read. `tests` is
  37 more than at `c984298` (972): the row's own tests, 12 of the mirror test and 25 of the
  recorder.
- **Checks run while writing these records** (on `f59c6a0`): `pytest -q` on
  `tests/test_doc_mirrors.py`, `tests/test_record_demo.py`, `tests/test_record_demo_pass.py`,
  `tests/test_tests_index.py` and `tests/test_file_sizes.py`, 44 passed, and 65 with
  `tests/test_api_docs.py`, `tests/test_readme_python_example.py`, `tests/test_codex_scope.py`
  and `tests/test_public_docs_privacy.py`; `tests/test_public_docs_privacy.py` on its own, 5
  passed; `scripts/scan_secrets.py`, clean; the redaction scan of the records, 7 hits, all the
  example addresses and the placeholder UUID that were already there, and the same patterns run by
  hand over the two changed files it does not cover (this changelog and the plans board), no hit;
  every relative link and anchor of the nine changed documents resolves; ffprobe on both videos;
  in process, the runner's `debate_config` for 6, 7 and 8 debaters and the ledger's duties in an
  opening (NEW-450, NEW-446). Not run by this step: the whole gate, the tier-2 tests, the
  recorder, `scan_secrets.py --history` and `--candidate`.

## Rulings

Rulings F83 and F84 are in the [design README](../plans/2026-11-21-three-layer-rescue/design/README.md).
Each takes the option smaller in code; F83 also corrects the design.

- **F83.** The guide is `docs/user_guide.md` with `docs/user_guide_zh.md`; the test is
  `tests/test_doc_mirrors.py`, with the reach the design asked for; `docs/resource_citations_zh.md`
  is kept and rule 4 names it. Design 40 section 9 corrected.
- **F84.** Each demo video runs the main debate to its verdict, publishes it and follows it up;
  the Stop is the last step, on the follow-up. A product choice the owner may flip.

## New findings

- **NEW-434 to NEW-462 (29):** 16 notes of the two lanes and the review's 13. Twenty are
  closed or ruled on the review branch; 9 are open, each named by its issue row: I-062 (NEW-436,
  NEW-437, the CLI's help text), I-063 (NEW-439), I-064 (NEW-443), I-065 (NEW-445), I-066
  (NEW-446), I-067 (NEW-460 and NEW-447, one defect) and I-051 (NEW-438, the roster's missing
  remote-agent button, the same gap as NEW-355, on the board since the join row).
- **The review's High is closed; its cause is on the board.** NEW-450 (DOCS-1) was a finding about
  the guide, and the guide is fixed (`422e18a`). What it uncovered is not closed: the form and the
  service still take 8 debaters and a brief of 20,000 characters where the engine runs 6 and
  10,000. That is I-061, a row of its own.
- **Closed as stated:** NEW-435. `README.md`'s "at most 6 agents" looked stale to the mirrors
  lane beside a service that takes 8. It is what runs (the runner raises for 7 and for 8); the
  mismatch is I-061's.
- **Counted while checking, inside NEW-437:** the server's Chinese catalogue names an agent 代理
  on 28 lines where the glossary says 智能体, and the web catalogue never does. Whether each is
  meant was not judged; the row is I-062.
- **The register now:** 462 new findings, 434 fixed, 28 open; 47 of 48 root causes closed (RC-01
  is the owner's).
- **Corrected after an independent reader read these records** (its findings REC-1 to REC-4):
  NEW-450 first read "open", which deferred a High although goal.md lets only a Medium or a Low
  be deferred; it now reads as fixed in the documents with its cause at I-061, as NEW-408 does
  with I-054, and the open count is 28 where these records state it. I-051's source cell now
  names NEW-438 as well as NEW-355. Design 40 section 9's state column says what the mirrors are
  today. In the tracker's history the correction is one appended line (`records-corrected`,
  2026-11-24T23:15:50Z); the row's own line is as first committed, so the history reads 29 open
  and then 28.

## Blocked on the owner

- **I-001:** rotate the leaked credentials; until then `secrets-history` fails and the gate's
  result is FAIL.
- **I-065** (new): whether the demo videos keep the sign-in page's own placeholder and the
  loopback sources, or the placeholder changes and both videos are recorded again.
- **D4** is the decision this row used; its default is in the tree (D1 to D6 are open, I-038).
- Unchanged: decisions I-044, I-053, I-054, I-056; a second machine (I-060); the live Feishu
  group check (row 10.1); the headless runner image run and a real Linux systemd start (row
  10.2); `codex login`.

## Notes from the lanes

- Counted again for these records, three of the lanes' figures differ: the guide has 36 headings
  (the title, 14 second-level and 21 third-level), not 38; each README holds 40 links by the
  mirror test's pattern, not 42; each guide holds 10, not 9. The pairs are in step under each
  count.
- `docs/user_guide.md` was 559 lines when the mirrors landed and is 565 after the review's
  fixes. `docs/resource_citations.md` is 198 lines today; the design counted 225.
- Not exercised by the lanes: the Ctrl-C cleanup of `scripts/record_demo.sh` (read from the trap
  at `scripts/gate_tier2.sh:42-43`, not triggered); the frames were inspected by sampling (one
  every 4 s, every caption band, the pair around each abrupt change, full frames at key points),
  not frame by frame; the Chinese captions were checked by eye, as no Chinese OCR language is
  installed. The records step opened no frame.
- The videos lane ran one read-only `git status` in the main checkout to confirm it untouched;
  nothing there was changed (its own note).
- `tests/test_record_demo.py` is 9 lines under the 500-line rule (NEW-449): the next test added
  there needs the file split.

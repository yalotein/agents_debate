# 2026-11-26 · Rescue wave K: the gaps the join row and row 10.5 left

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-463 to NEW-517; none open).

Wave K closed the 22 rows that the join row and row 10.5 had left on the
[board](../issues/README.md), in both repositories. It was built in its own lane (branch
`rescue/gaps`) on 2026-11-25 and 2026-11-26 and cherry-picked onto
`review/2026-11-21-three-layer-review` as `78f6ef3` to `6f3d33b` (46 commits, each the same patch
as its source), with one merge fix after them (`3da4be0`: the gate's sign-ins are paced under
agents_memory's limit for one address, so that no Check's session is refused). agents_memory's
three rows are on `rescue/2026-11-21-memory-hardening` (`a9c1f205` to `e6a06df8`). These records
were written on 2026-11-26 (UTC) on `3da4be0`. Every commit named here is the one its review
branch carries.

## What was done

- **K.M1 (agents_memory, `a9c1f205`; `52a58962`; the review fix `826e3b81`).** A still-open line
  that `recall_investigation` returns is its summary alone; why it is open is the `gap` code
  beside it in `items.still_open` (`no_provenance` or `weak_evidence`), never English glued onto
  the line. When items are asked for, the coded items pack first under `budget_chars`. The
  description is back within the schema test's 80 words (`52a58962`), and the narrator's prompt
  stays JSON when the coded items alone exceed the cap (`826e3b81`). Closes I-048 (a); NEW-394.
- **K.M2 (agents_memory, `1881c097`).** The two invite lists carry the emails their pages need:
  each of a team's invites carries the invitee's `email`, and each of the caller's own invites the
  inviter's `invited_by_email` beside `invited_by`. Neither route's identity check changes.
  Closes I-048 (b); NEW-400, NEW-427.
- **K.M3 (agents_memory, `fa280405`; the review fix `e6a06df8`).** A key's shape and its last
  use: migration 0025 adds nullable `key_prefix`, `key_last4` and `last_used_at`, written when a
  key is minted or rotated (the first two) and where a key is verified (the third: `mark_used`
  writes at most once every five minutes for one key, under a grant of that column alone), and
  `list_keys` and `GET /am/v1/keys` return them. A key minted before 0025 never shows a shape;
  only its last use is filled when it is next verified (`e6a06df8` corrects that sentence in five
  places and holds it with a test). Closes I-055; NEW-425, NEW-426.
- **K.1.1 (`78f6ef3`).** The dead MCP tool name `debate_export` leaves `UNTRUSTED_TOOLS` in
  `agents_debate/faces/mcp.py`. Closes I-043; NEW-365.
- **K.1.2 (`d211685`; review fixes `1ccb28a`, `b8a9cdc`).** The roster step seats a remote agent
  with its own button, which opens the drawer that handles an `a2a` seat. Closes I-051;
  NEW-355, NEW-438.
- **K.1.3 (`ff35df7`, `e9a769f`; `b8a9cdc`).** A dialog with no description is declared as one,
  so the dialog library's warning leaves the console, and the test guard fails on that line as on
  Vue's own; every dialog of the app says what it is for. Closes I-057; NEW-430.
- **K.1.4 (`283526c`).** The account menu opens the workspace settings. Closes I-058; NEW-432.
- **K.1.5 (`a8852bf`).** The runner's store check asks for the privilege to use the schema, not
  the schema's name, and names the cause in one line (`schema_denied`). Closes I-059; NEW-415.
- **K.1.6 (`f32957a`).** The Markdown exports write every tag-shaped text as text, on the server
  and on the web (ruling F85). Closes I-054.
- **K.1.7 (`67ba82a`).** A follow-up is the host's on every face: `debates.create` with
  `from_debate_id` refuses a member who is not a host of the parent, its creator or a workspace
  owner (ruling F86). Closes I-044; NEW-366.
- **K.1.8 (`1e57ff0`).** A follow-up's roster shows who will hold its human seats: the starter,
  unless they change who takes them (ruling F87). Closes I-056; NEW-424.
- **K.1.9 (`fdb2070`).** The late joiner's catch-up card stays pinned with the turn strip, on
  screen where the room opens (ruling F88). Closes I-053.
- **K.1.10 (`d202a95`; `14127e0`).** One source for the limits the form, the service and the
  engine share: `MAX_AGENTS = 8` and `MAX_BRIEF_CHARS = 20_000` in `agents_debate/core/config.py`,
  read by the service's request bounds and by the web form's, and `debates.start` refuses what the
  engine would refuse, with the field and the limit named, before anything is queued (ruling F89).
  Closes I-061; NEW-450, the High of row 10.5's review.
- **K.1.11 (`477f0e5`; `14127e0`).** The CLI's help text is right (`--seat` lists `a2a`; a flag
  that means something else under another command has a text of its own), and its Chinese keeps
  the glossary's words, with a test that holds the whole server catalogue to them (ruling F90).
  Closes I-062; NEW-436, NEW-437.
- **K.1.12 (`ff0799c`).** The Chinese app names the live feed 实时发言 and the transcript
  发言记录, where both said 记录 (ruling F91). Closes I-063; NEW-439.
- **K.1.13 (`4832036`).** The install guide and the user guide name their Chinese mirrors, and
  the mirrors name them, held by the mirror test. Closes I-064; NEW-443.
- **K.1.14 (`78cfa04`).** The turn form lists no duty of a blind opening that the hub drops: one
  rule on both sides, stored in `tests/golden/blind-opening.json` (ruling F92). Closes I-066;
  NEW-446.
- **K.1.15 (`1a65c0f`).** The reason of a concession is written in the debate's language, from
  the server catalogue's `publish.reason.*` (ruling F93). Closes I-067; NEW-460, NEW-447.
- **K.2 (`5fc2046`, `a37d8e5`).** "Accept changed card" needs a dialog and the facts:
  `AGENT_NOT_VERIFIED` carries both cards, typed in the registry, and a changed card is accepted
  only from a dialog that lists them. Closes I-041; NEW-364.
- **K.3 (`0b195b1`, `67b1abf`).** The other states of a shared link: a room link carries the
  state the sender saw (`?view=`, `?claim=`, `?source=`, `?question=`), and a report link opens
  the report on what it names. Closes I-050; NEW-386.
- **K.4 (`a6a1d8e`).** The follow-up dialog with its three checklists, its ticked items written
  into the brief, and a carry checkbox on each open question of the result. Closes I-040; NEW-398.
- **K.5 (`a007cd8`, `31813df`, `6044811`).** Each carried item holds its own state in the
  follow-up's result; the report's Lineage tab; the workspace memory page and the Memory
  destination. Ruling F70 is corrected. Closes I-039; NEW-363.
- **K.6 (`92af858`).** The room is a column on a desktop, its band the one that scrolls (ruling
  F94). Closes I-046; NEW-391.
- **K.7 (`a0cc5c6`, `31173ff`, `7edf73b`).** A recalled line's note comes as a code, worded in
  the reader's language on the Memory tab (the handshake names `with_items`); the Invites tab
  names a pending invite by its email and the accept page says who sent it; the keys page lists a
  key by its shape and says when it was last used. With K.M1 to K.M3 this closes I-048 and I-055
  and NEW-278, the join row's list of parts.
- **K.8 (`a34231a`).** Both demo videos were recorded again on this wave's build: by ffprobe, run
  for these records, `demo.en.mp4` is 136.52 s and 6,169,479 bytes and `demo.zh.mp4` 135.80 s and
  5,430,910 bytes, both 1440x900 H.264 without audio. The Chinese video's recalled concession now
  shows its reason in Chinese; one English word stays, the stance of a stored carried line, and
  the READMEs say so.
- **The rows' four small fixes.** `e9a769f` (the dialog test holds the first focus on Cancel),
  `b3b64dc` (the tests index names the three new tier-2 test files), `1ccb28a` (a comment
  wrapped), `14127e0` (mypy is clean on the two lines rows K.1.10 and K.1.11 added).
- **The records step, in this commit.** Four documents still cited the lane's commit ids, which
  resolve only on the lane's branch: `ENVIRONMENT.md`, `docs/agents_memory_integration.md` and
  the design README and design 35. Their 30 citations now name the commits the review branches
  carry for the same patches. The glossary of design 40 section 8 takes the two words of ruling
  F91 (live stream 实时发言, transcript 发言记录), which F91 had left to this step.

## Review and checks

- **The wave's review: 44 findings**, filed under five lenses: the web pages (15), the service
  (6), the truth of the documents and designs (13), memory (3) and the contract between the two
  repositories (7). By severity as the skeptic left them: 2 High, 11 Medium, 31 Low.
- **The skeptic's verdicts.** On the two Highs it confirmed both: recall at start lost the lines
  of a large publication (K:SVC-1, reproduced on both lanes' real code; K:CONTRACT-1, reproduced
  by running both lanes' real code, with two of the finding's numbers corrected as too high). It
  downgraded two Highs to Medium: the app bar at tablet width (K:WEB-1: broken as the finding
  said, not for the reason it gave) and the band's sliver under an editor with a duty (K:WEB-2:
  the facts hold, the severity does not). The other 37 Medium and Low findings get no skeptic, so
  their verdict is NOT TESTED. None was refuted. The three agents_memory findings (K:MEM-2,
  K:TRUTH-6, K:TRUTH-12) are not in the file of verdicts; none was read for them.
- **The first pass: nine commits, `e956b48` to `74b31ae`**, which with `826e3b81` in
  agents_memory closed 29 of the 40 live findings: recall's budget (K:SVC-1, K:CONTRACT-1 and
  K:CONTRACT-3 to K:CONTRACT-6, `e956b48`); the keys page's "never used" (K:WEB-5, K:CONTRACT-2,
  K:TRUTH-13, `6e5ddce`); a carried item found by its words and the Lineage tab (K:WEB-4,
  K:WEB-9, K:WEB-11, K:TRUTH-11, K:SVC-2, K:SVC-3, `03aed0a`); the app bar and the small button
  (K:WEB-1, K:WEB-14, `bb39b62`); a link copied from the stream and the guide's room paragraphs
  (K:WEB-12, K:TRUTH-8 to K:TRUTH-10, `a62e182`); the roster row and the dialogs (K:WEB-3,
  K:WEB-6, K:WEB-13, `b8a9cdc`); a listed verdict's confidence, the untrusted note's tool names
  and the API doc (K:SVC-5, K:SVC-6, K:TRUTH-7, `f148592`); the changed-card Check's captures
  (K:WEB-15, `7197c24`); and the narrator's prompt (K:MEM-2, `826e3b81`). On K:WEB-2 the band was
  given a floor twice (`a62e182`, `7197c24`), and it was not whole when the reader looked (below).
  `74b31ae` corrected the lineage Check's own steps and closes none.
- **The design records, `b5225ee`.** Rulings F85 to F96 and the design lines they override were
  committed; they close K:WEB-7, K:SVC-4, K:TRUTH-2, K:TRUTH-3, K:TRUTH-4, K:MEM-1, K:MEM-3 and
  the contract's text of K:CONTRACT-7.
- **The independent reader's re-check.** It read the nine fix commits and the design records
  commit on the lane's head, opened every file the findings name, and ran the tier-1 file that
  holds each fix one file at a time (`tests/test_recall.py` 12 passed,
  `tests/test_face_parity.py` 7 passed and 1 skipped, `tests/service/test_lineage.py` 4,
  `tests/protocol/test_result.py` 8, `tests/runner/test_scripted_cli.py` 4,
  `tests/test_locale_catalog.py` 11, `tests/test_file_sizes.py` 6, `tests/test_doc_mirrors.py`
  15, `tests/test_api_docs.py` 10, `tests/test_public_docs_privacy.py` 5), the single web test
  files under vitest (43 files, 308 passed, the whole suite once by accident), `check-api.mjs`
  (both generated files match), and in the agents_memory checkout
  `agents_memory/memory/test_recall_llm_bounds.py` (6 passed), with scratch probes on both
  repositories' real code. Of the 44 it found 29 closed, 8 closed by the design records, 3 still
  present and 4 moot; and it filed ten findings of its own.
  - **Still present.** K:WEB-2, by the way back from a ledger tab: the band's floor was taken off
    whenever the composer's place was hidden and written again only by a window resize. K:WEB-8:
    nothing was done for the workspace memory page's chips, search and Publish action. K:WEB-10:
    the Lineage tab and the guide still called both "carried", left open for a wording nobody
    wrote.
  - **Its own ten (ADFIX-1 to ADFIX-10):** the floor's return (Medium), a link copied after a
    window narrows into one column, three deleted assertions of the gap-note test, a budget test
    that held no value, a carried item not found when the speaker's name holds a colon, two
    separators standing together on the keys page, ruling F14's own row, two files a line under
    the size rule, design 33 section 7.9, and K:WEB-10's sentence.
  - **Moot:** K:TRUTH-1, K:TRUTH-5, K:TRUTH-6 and K:TRUTH-12, which are records this step
    writes; they take no row.
- **The second pass: four commits, `62bc80c` to `6f3d33b`.** `62bc80c` fixes the floor's return,
  the link after a window narrows, and moves the room's column rules into
  `web/src/pages/room/columnLayout.css` (ADFIX-1, ADFIX-2, ADFIX-8). `dc4fbcc` restores the
  gap-note test's three cases, asserts the budget's value, finds a carried item though its
  speaker's name holds a colon, and writes ruling F14's own row (ADFIX-3 to ADFIX-5, ADFIX-7).
  `5f5465b` builds the workspace memory page's chips, topic search and "Publish to memory",
  writes which of the two "carried" the Lineage tab lists, removes the keys page's double
  separator, moves K.7's three Checks into `tests/web/test_gap_fields_live.py`, and corrects
  design 33 section 7.9 (K:WEB-8, K:WEB-10, ADFIX-6, ADFIX-8 to ADFIX-10). `6f3d33b` puts the two
  split files in the size rule's SPLIT list (ADFIX-8). By the fixer's report on that pass: the web
  unit tests 317 passed in 43 files, and through the driver the gap pages, the gap fields and the
  lineage Check.
- **Not run by the review.** No tier-2 Check was run by the independent reader (the live and
  contract Checks were read, and the captures it opened were the fixer's); the first-pass counts
  in the lines above are the fixer's and the reader's, not this step's.
- **The wave's Check.** The live Checks of the wave on the tier-2 stack, seven files in
  `tests/web/`: `test_gap_pages_live.py`, `test_gap_fields_live.py`, `test_agent_card_live.py`,
  `test_shell_live.py`, `test_room_layout_live.py`, `test_room_editor_live.py` and
  `test_followup_lineage_live.py`. Every web test of the lane passed before the merge (the
  coordinator's script ran them).
- **The gate on the merged tree**, run by the coordinator at `3da4be0` (wave K with its merge
  fix):

  ```
  == gate_local summary ==
  commit: 3da4be03e45bf29daa894c7f6009ad2c8758aa69 dirty=no
  tier: 2
  tests: PASS 1068 passed, 171 skipped, 2 warnings in 179.61s (0:02:59)
  ruff: PASS All checks passed!
  black: PASS 291 files would be left unchanged.
  mypy: PASS Success: no issues found in 95 source files
  web: PASS src/api/limits.json matches /openapi.json
  secrets-self-test: PASS scan_secrets.py self-test passed
  secrets-tracked: PASS No credential-shaped strings in tracked files.
  secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1)
  dependency-audit: PASS agents-debate distribution marked as editable
  container-audit: PASS
  wheel: PASS wheel imports cleanly: 0.1.0
  tier2: PASS 171 passed, 1068 deselected in 1279.92s (0:21:19)
  result: FAIL
  ```

  Every step passes but `secrets-history`, which waits on I-001. (The summary's last line, the
  folder of the step logs on the coordinator's machine, is left out here.) The step logs of that
  run were read again for these records: `tests`, `tier2`, `ruff`, `black`, `mypy`, `web`,
  `secrets-self-test`, `secrets-tracked`, `dependency-audit` and `wheel` hold those lines, and
  `container-audit` shows no vulnerability in either image; `secrets-history` was counted (25
  lines), not read. The `tier2` log holds dots only, so which Check ran is not read from it. `tests`
  is 59 more than at `f59c6a0` (1009) and `tier2` 25 more (146).
- **agents_memory's gate.** The full gate on `e6a06df8` passed every step in the wave's first
  run (the coordinator's run; its step logs were not read by this step).
- **Checks run while writing these records** (on `3da4be0` with this commit's documents):
  `python3 gen_new_findings.py` printed `512 findings 2 open 18 Critical/High`, and
  `python3 gen_register_plan.py` wrote the register, the remediation plan and the two fix lists
  again, byte for byte as committed (47 of 48 root causes closed); ffprobe on both videos; the
  redaction scan of the records, 7 hits, all the example addresses and the placeholder UUID that
  were already there, and the same patterns run by hand over the files it does not list (this
  changelog, the two index files, `ENVIRONMENT.md`,
  `docs/agents_memory_integration.md`), no hit; in agents_debate
  `.venv/bin/python -m pytest -q tests/test_public_docs_privacy.py` (5 passed) and
  `.venv/bin/python scripts/scan_secrets.py` (clean); with `-p no:cacheprovider`, the eight test
  files that hold the documents this commit changes (`test_public_docs_privacy.py`,
  `test_doc_mirrors.py`, `test_api_docs.py`, `test_file_sizes.py`, `test_locale_catalog.py`,
  `test_tests_index.py`, `test_web_tokens.py`, `test_env_example.py`: 55 passed); in
  agents_memory `.venv/bin/python -m pytest -q tests/test_docs_truth.py
  tests/test_docs_cli_examples.py tests/test_repository_layout.py`. Not run by this step: the
  whole gate, the tier-2 tests, the web unit tests, the recorder, `scan_secrets.py --history` and
  `--candidate`.

## Rulings

Rulings F85 to F96 are rows of the
[design README](../plans/2026-11-21-three-layer-rescue/design/README.md), committed in `b5225ee`.
Section F's preamble says once that the owner may overrule any of them on the pull request.

- **F85.** Raw HTML in the Markdown exports beyond the image tags: every tag-shaped text is
  written as text, one pattern a side (I-054). The option not taken: list the fetching elements
  and the `style` attribute.
- **F86.** Who may start a follow-up: the host's on every face (I-044). The option not taken:
  leave the service open to any member and correct the three page designs.
- **F87.** Who holds a human seat in a follow-up: the starter, unless they change who takes it
  (I-056). The option not taken: the server keeps the parent's holder.
- **F88.** Where a late joiner's catch-up card sits: with the turn strip, sticky where the page
  scrolls and static in the column layout, and only a scroll the reader makes takes it away
  (I-053). Corrected in `b5225ee` to the room at its head, and again in `62bc80c`, for where
  the column rules are.
- **F89.** The limits the form, the service and the engine share: the engine runs what the design
  names, 8 debaters and a 20,000-character brief (I-061). The option not taken: bring the design,
  the service and the form down to 6 and 10,000.
- **F90.** How far the glossary rule reaches: the whole server catalogue, on both sides, for every
  glossary word the catalogue uses (I-062). The option not taken: a rule for the three words one
  reader listed.
- **F91.** Two things called 记录: the live stream is 实时发言 and the transcript 发言记录
  (I-063). The option not taken: keep 记录 for one of the two.
- **F92.** Who hides a question put in an opening: the browser follows the hub (I-066). The
  option not taken: the hub offers the question in the opening and keeps the answer.
- **F93.** The language of a concession's reason: the debate's language, from the server
  catalogue (I-067). The option not taken: the room as a second writer of the line.
- **F94.** The room's layout on a desktop, as built: two thresholds, the band the one that
  scrolls, the floors, and which scroll is the reader's (I-046). The option not taken: keep the
  window as the room's one scroller and make the room bar and the ledger's tab row sticky too.
- **F95.** Recall's one budget: `with_items` true, 1,000,000 asked, 4,000 kept in agents_debate,
  still-open lines first with their codes. The option not taken: F14's lists first, which leaves 28
  percent of 3,000 publications without some or all gap codes.
- **F96.** The phone's bottom tab bar: six tabs, Debates, Archive, Memory, Agents, Members and
  Access keys; design 30 line 200 corrected. The option not taken: a More tab, a surface no
  design specifies.
- **Three older rulings corrected:** F70 and design 35 B7 (the carried state and the Lineage tab
  are built, in row K.5), F75 (the dead name left the list in row K.1.1, and a test holds every
  name of the list to the tool list), and F84 (both videos were recorded again in row K.8 and end
  on the follow-up's Lineage tab). Ruling F14's own row says, since `dc4fbcc`, that the coded
  items pack first when they are asked for (F95).

## New findings

- **NEW-463 to NEW-517 (55), all fixed.** Forty are the review's: NEW-463 to NEW-477 the web
  findings (K:WEB-1 to K:WEB-15), NEW-478 to NEW-483 the service's (K:SVC-1 to K:SVC-6), NEW-484
  to NEW-492 the documents' and designs' (K:TRUTH-2, 3, 4, 7, 8, 9, 10, 11 and 13), NEW-493 to
  NEW-495 memory's (K:MEM-1 to K:MEM-3) and NEW-496 to NEW-502 the contract's (K:CONTRACT-1 to
  K:CONTRACT-7): 2 High (NEW-478 and NEW-496, both fixed in `e956b48`), 10 Medium and 28 Low.
  Ten are the independent reader's own, NEW-503 to NEW-512 (ADFIX-1 to ADFIX-10): 1 Medium and 9
  Low, all fixed in the second pass. Five are from the read again of the second pass, NEW-513 to
  NEW-517 (K2-1 to K2-5), all Low and all fixed in the third pass (`beaa451`; "Read again: the
  second pass" at the end of this file). The evidence of NEW-503 to NEW-512 is what the reader of
  the first re-check found, with its line numbers those of the tree it read (the first pass's
  fixes and the design records, before the second pass moved lines in the room, the keys page,
  the memory page and the Lineage tab); that of NEW-513 to NEW-517 is what the reader of the
  second pass found, with the line numbers of `b4275a3`, the head it read. The commit ids in them
  are the review branches'.
- **Twenty-seven older rows now read fixed:** NEW-278 (the join row's list of parts, closed by
  K.7 with K.M2 and K.M3), NEW-355, NEW-363, NEW-364, NEW-365, NEW-366, NEW-386, NEW-391,
  NEW-394, NEW-398, NEW-400, NEW-415, NEW-424, NEW-425, NEW-426, NEW-427, NEW-430, NEW-432,
  NEW-436, NEW-437, NEW-438, NEW-439, NEW-443, NEW-446, NEW-447, NEW-450 and NEW-460, each with
  the commit that closed it.
- **The register now:** 517 new findings, 515 fixed, 2 open (NEW-150 at I-060 and NEW-445 at
  I-065, both the owner's); 47 of 48 root causes closed (RC-01 is the owner's). Wave K closes no
  root cause: all 47 were closed before it.

## The board

- **Moved to Closed, 22 rows:** I-039, I-040, I-041, I-043, I-044, I-046, I-048, I-050, I-051,
  I-053, I-054, I-055, I-056, I-057, I-058, I-059, I-061, I-062, I-063, I-064, I-066 and I-067,
  each with the commit that closed it; the four that asked for a ruling (I-044, I-053, I-054,
  I-056) name it.
- **What stays open, and why.** The owner's: I-001 (rotation; until then `secrets-history` fails
  and the gate's result is FAIL), I-038 (D1 to D6), I-060 (a second machine) and I-065 (the demo
  videos' sign-in placeholder and loopback sources). The live checks that wait on the owner:
  I-028's Codex read canary (`codex login`), I-033's live Feishu group check and I-037's two
  checks of rows 10.1 and 10.2. Deferred with a written reason: I-027, I-014 and I-016. I-032
  stays in the Open table as it was, its status a closure.

## Corrected after an independent reader read these records

An independent reader read these records after they were committed (`c658679`) and found three
places wrong, all Low (KREC-1 to KREC-3). No data file changed, so nothing was regenerated.

- **KREC-1 and KREC-2: the platform's `with_items` argument.** Both handoffs and
  `ENVIRONMENT.md` credited `a9c1f205` with the argument, so a reader was told that an
  agents_memory before it lacks the argument and fails agents_debate's handshake. The platform
  has taken `with_items` since row 10.4 (`8ff43c44`, 2026-11-22): read in the agents_memory
  review checkout for this correction, `git grep -l with_items 8ff43c44^ -- extensions
  agents_memory` names no file and the same at `8ff43c44` names seven; `8ff43c44` is an ancestor
  of both `073737f0` (which brought `narrative`) and `a9c1f205`; and
  `git show a9c1f205 -- agents_memory/memory/tool_args.py` changes only the argument's
  description. This repository's own check (`contract_mismatch` in `agents_debate/memory.py`),
  run on the tool catalogue built from the source of each platform commit, passes for `073737f0`
  and for every commit through `a9c1f205`, and stops at `8ff43c44` and its parent, whose
  `recall_investigation` has no `narrative`. Before `a9c1f205` a still-open line came back as
  its summary with an English fragment on it (`recall_select.py` at `a9c1f205^`); since
  `a9c1f205` it is its summary alone,
  with the `gap` code beside it, which is what agents_debate reads
  (`agents_debate/service/recall.py:154-167`). So the pin `a9c1f205` is right, and its reason is
  that line, not the argument. `docs/HANDOFF.md` and `ENVIRONMENT.md` say so now, and so do
  agents_memory's handoff and the upgrade note of its rescue changelog. The board, the plan and
  the register's rows said only that the handshake names the argument, which is true, and are
  unchanged.
- **KREC-3: the handoff's Next bullet.** It said the board held no open row of the join row or
  of row 10.5, and that only the owner's four rows and the older deferred ones waited. I-065 is
  row 10.5's and open, and I-028, I-033 and I-037 wait on the owner's live checks. The bullet
  now says the board holds no open row of the join row or of row 10.5 but the owner's (I-065),
  and names all eleven rows of the Open table, as "The board" above does.
- **In the tracker's history** the correction is one appended line (`records-corrected`); the
  wave's own line is as first committed.
- **Checks run again for the correction** (on the tree of this commit): the redaction scan of
  the records, 7 hits, the same example addresses and placeholder UUID, and the same patterns by
  hand over the five files it does not list, no hit; `.venv/bin/python -m pytest -q
  tests/test_public_docs_privacy.py` (5 passed) and `.venv/bin/python scripts/scan_secrets.py`
  (clean); the eight test files that hold the changed documents (55 passed); in agents_memory
  the three test files of step H (58 passed).

## Notes

- The plan's generator reads rows whose id is a number and a number (`10.5`); the ids of wave K
  (`K.M1`, `K.1.1`, `K.2`) and of the join row are not matched, so the register's Status column
  and the remediation plan are as they were. The tracker's `progress.json` lists the 25 rows as
  done all the same, as it lists the join row's.
- The independent reader wrote the lane's commit ids; the register names the same patches by the
  ids the review branch carries.
- The rulings F85 to F93 carry the closing date 2026-11-25, the builder's, the date of the nine
  row commits on the review branch; the commit that carries the rulings (`b5225ee`) is dated
  2026-11-26.

## Read again: the second pass

An independent reader, who had seen none of the four commits of the second pass, read them at their
head (`b4275a3`: `62bc80c`, `dc4fbcc`, `5f5465b`, `6f3d33b`) and gave its verdict on their
thirteen items: "Twelve of the thirteen items hold at the head b4275a3; item 1's last step and item
13's test rule are the two that do not hold whole. Item 6 is marked PARTLY because the kept 4,000 is
held only to a window. Nothing worse than Low was found." Item 1 is the band's floor (K:WEB-2,
ADFIX-1), which it found holding by reading the code and could not see in a browser; item 13 is
the rules on the diffs, where one test function had been removed by name (K2-1); item 6 is ADFIX-4
(K2-2). It filed five findings, all Low, and each is fixed in the third pass, `beaa451`:

- **K2-1, `tests/protocol/test_result.py:203`: fixed in `beaa451`.** `dc4fbcc` wrote the
  carried-item test over the `def` line of `test_the_document_schema_equals_the_golden_file`, so
  the golden-schema check had no test of its own and ran only as the last four lines of another. A
  change to the Document schema that also failed the carried-item asserts never reached it, and
  the file reported 8 tests where one had been added. The carried-item test closes before those
  lines and they have their `def` again. The file reports 9 passed.
- **K2-2, `tests/test_recall.py:180`: fixed in `beaa451`.** The 4,000 that recall keeps
  (`LINE_CHARS`, which ruling F95 names) was held by no assert, only through what the budget test
  kept and a window. The reader wrote that `LINE_CHARS = 4100 (or 3,950)` passes the file.
  Measured for the fix, in a scratch process with the repository untouched: every value from
  3,914 to 4,079 passes (3,950 among them), and 4,100 does not, because there the tenth long line
  fits and the short one after it no longer does, so the test fails on its list of kept lines. The
  finding holds and its example was off. The test that states the call's arguments asserts
  `LINE_CHARS == 4000` now, beside the asked budget's value, and fails under each other value
  tried.
- **K2-3, design 33 section 7.9 (`:113`): fixed in `beaa451`.** The States line gave the
  workspace memory page's empty title as "No ended debates yet." where the bullet above it and the
  built page say "No debates yet". It says what the built page says.
- **K2-4, `web/src/pages/Memory.vue:104`: fixed in `beaa451`.** "Publish to memory" was offered
  on the row of a debate that failed, which has no result to publish: the report offers no such
  action and says that no report was written, and on the memory page the host got "The result is
  not written yet." every time. The list already says such a debate (the server writes a result
  only with a debate that completed or was stopped), so the fix needs no new server field and no
  request per row: the row has no action, and its Published cell says what the report says of it
  (`report.no_report`). The row stays under the chip Not published, which names every debate that
  has ended and is not in memory yet. Held by a unit step in `web/src/memoryPage.test.ts`, run red
  first against the page as it was committed, then green.
- **K2-5, this changelog (`:162`): fixed in `beaa451`.** The second-pass paragraph credited
  `dc4fbcc` with "(ADFIX-3 to ADFIX-7)", a range that includes ADFIX-6, which that commit does
  not carry (`5f5465b` does). It reads "(ADFIX-3 to ADFIX-5, ADFIX-7)". The line was written by
  `c658679`, the records step, not by a fix commit; the paragraph's other three ranges were
  checked against the four commits' messages and files, and are right.

What the reader ran, one file at a time, from the review checkout, at `b4275a3`:

- pytest: `tests/test_recall.py` 12 passed, `tests/protocol/test_result.py` 8,
  `tests/test_file_sizes.py` 6, `tests/test_locale_catalog.py` 11, `tests/test_doc_mirrors.py`
  15, `tests/test_public_docs_privacy.py` 5.
- vitest: `src/roomLayout.test.ts` 13 passed, `src/roomLinkNarrow.test.ts` 2,
  `src/reviewRoom.test.ts` 15, `src/j8Identity.test.ts` 8, `src/memoryPage.test.ts` 13,
  `src/lineageTab.test.ts` 10, `src/roomLink.test.ts` 18, `src/locales` 7.
- Read only: `git show`, `git diff` and `git grep` on the four commits, the room stylesheet
  another run had left in `web/dist`, and agents_memory's `recall.py` at `a9c1f205`.

What it could not check:

- Nothing in a browser: the floor's return, the link after a real resize, the keys page's
  rendered line, the memory page at 1440 and 390.
- No live Check: the new step of `tests/web/test_room_editor_live.py`, the memory page Check of
  `tests/web/test_gap_pages_live.py`, and the three Checks `5f5465b` moved.
- typecheck, lint, build and the whole web suite, so the counts the second pass's fixer gave for
  its own run (317 in 43 files; 87 passed, 1 skipped) are unverified by it.
- It ran no mutation, so each "runs red first" claim it judged by reading the old code, and it
  did not establish whether agents_memory can send a key with no created date.

One slip in form, to record as it happened: a single read-only `ls -d` of the agents_memory
checkout began before its `cd`, so it started in the main checkout's directory, where it read and
wrote nothing.

The third pass, `beaa451`, and its checks, run by the fixer on that commit and not by the reader:

- With `-p no:cacheprovider`: `tests/protocol/test_result.py` 9 passed, `tests/test_recall.py`
  12, `tests/test_file_sizes.py` 6, `tests/test_locale_catalog.py` 11,
  `tests/test_public_docs_privacy.py` `tests/test_doc_mirrors.py` `tests/test_api_docs.py` 30,
  `tests/test_tests_index.py` `tests/test_web_tokens.py` 3; ruff and black over
  `agents_debate/` and `tests/` clean; `pnpm -C web exec vitest run src/memoryPage.test.ts` 14
  passed (13 before the fix), `pnpm -C web typecheck` clean, `pnpm -C web test:locales` 7 passed,
  and eslint on the two web files clean.
- Not run, as another automated run held the machine: the gates, the tier-2 and live Checks, a
  browser and a build. The memory page's live Check is unchanged and was not run: its three
  debates all have their report, and none of its steps touches what the fix changes.

The records of this step: rows NEW-513 to NEW-517 in the register, with the reader's evidence and
the line numbers of `b4275a3`; `python3 gen_new_findings.py` printed `517 findings 2 open 18
Critical/High`, and `python3 gen_register_plan.py` wrote the register, the remediation plan and
the two fix lists again, byte for byte as committed (47 of 48 root causes closed). The redaction
scan of the records, 7 hits, the same example addresses and the placeholder UUID that were
already there, none in a line this step wrote, and the same patterns by hand over the five changed
files it does not list (this changelog, the web README, `docs/agents_memory_integration.md` and
the guide and its mirror), no hit; `.venv/bin/python -m pytest -q
tests/test_public_docs_privacy.py` (5 passed) and `.venv/bin/python scripts/scan_secrets.py`
(clean). The handoff's count of new findings reads 517; the tracker's history has one line more,
and its `updated_at` moved with it. The board is unchanged, as no row stays open.

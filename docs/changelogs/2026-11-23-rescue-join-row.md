# 2026-11-23 · Rescue join row (J.1 to J.9) and its Check

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-342 to NEW-433; the join row's 25 open findings closed, all but NEW-278).

The join row ran in its own worktree (`rescue/join`) from 2026-11-22 to 2026-11-23 and was
cherry-picked onto the review branch (`415081e` to `b15397d`: 17 commits, no conflict, nothing
lost). An independent review, a second reader of the review's fixes and a merge check followed.
The review's fixes were made on the lane and cherry-picked the same way (`05c2722` to `b75ef7a`:
6 more, 23 in all), and the two merge fixes are the review branch's own (`8b342f7`, `c984298`).
These records were written on 2026-11-24.

## What was done

- **J.1 backend leftovers (`415081e`).** `agents.remove` refuses with the debates while the agent
  holds a seat in a debate that has not ended (NEW-259); `debates.update` keeps a human seat's
  holder (NEW-252); `debates.list` returns the round and the seats by kind (NEW-253); the read-only
  identity lookups are cached for 30 s (NEW-254); a turn that is only offered reports `offered`
  (NEW-256); `system.doctor` reports the runners, memory and the remote-agent protocol (NEW-260).
- **J.2 CLI and docs (`c4d972d`).** `result show --format json|md` (NEW-210); `debates export
  --format md|json` as a client-side composition of four reads (NEW-211, ruling F75); both READMEs
  list agents_memory as a required prerequisite (NEW-242); `run.sh` is deleted (NEW-265); the live
  E03 probe sends only allowed keys (NEW-266); the bridge's write after the deadline closes
  quietly (NEW-293).
- **J.3 names in the room (`cbd758d`).** "Here now" and a human seat's holder show the sender
  name (NEW-277, F40); the setup lobby's seat lines name a human seat's holder the same way (the
  lobby's own presence list is J.8's, `0530fb3`).
- **J.4 result screen and ledger panel (`7fa957c`).** The `debate-result/1` screen, the room's
  ledger panel with the claim states including `agreed` (NEW-245, F62).
- **J.5 a human seat answers its duties (`c0be978`).** The turn form builds the footer from
  fields (NEW-224, F53; it also finishes NEW-222); a reply to a seat that never spoke is refused
  against the ledger and the brief names who has not spoken (NEW-173).
- **J.6 memory in the web app (`8427f8c`).** The publish dialog, a follow-up from a result, the
  room's Memory tab.
- **J.7 web remainders (`74fc950`).** Invites sent to me and their landing (NEW-249, F59); the
  Workbench link (NEW-250, F60); the theme script as a file (NEW-251, F61); interventions
  preselected for every member (NEW-243, F63); the settings loading state (NEW-264); the room
  switch race (NEW-276); the report follows `result.ready` (NEW-279); the A2A parts of the Agents
  page (register an A2A agent, the pinned card's status, accepting a changed card).
- **J.8 room and identity remainders (`0530fb3`).** The late joiner's catch-up card, the
  restored-after-disconnect line, the 390 overflow menu, last seen, "Messages only", permalinks,
  the live stop dialog, the sign-in dialog over the room, the lobby's presence list, and, on the
  accept-invite page, the workspace, the role and the expiry before Accept. On the invites and
  keys pages (Wave 6's) it draws the invitee's email, a key's masked value and its last use only
  when agents_memory sends them. NEW-278 stays open for those three fields (I-048, I-055).
- **J.9 the Feishu Integrations page (`479f1b3`).** Bind, list and unbind senders, the readiness
  badge and the set-up steps (NEW-282); readiness by ruling F76, the bindings an owner's to read
  by F77.
- **The Check.** `tests/web/test_join_live.py` in two browsers on a scripted debater CLI
  (`b15397d`), with captures of every new page in English and Chinese, light and dark, 1440 and
  390 wide. Six defects it found are fixed in commits of their own (`666f9f7`, `c4c28cb`,
  `2195f46`, `ff596eb`, `25a0dc8`, `ba6b771`) and a regression of the last in `d385c7f`
  (NEW-418 to NEW-423).

## Review and checks

- **Join-lane review: 83 findings**, none refuted and none Critical or High once the skeptic had
  looked: it downgraded to Medium the three the reviewers had called High (the captures ROOM-1,
  ROOM-2, ROOM-3: a convenience card, a clipped footer and a composer over a tab, each with a
  workaround), and the other 80 are Low or Medium, which get no skeptic. Fixed on the review
  branch: the web half in `05c2722`, the backend and the documents in `13c6818`; what stayed open
  got an issue row (`c54ea23`, I-039 to I-053).
- **A second reader of those fixes: 7 findings** (FIXES-1 to FIXES-7), each fixed in `63b517e`
  with a test its commit says was red without it (NEW-407 to NEW-413). The second closes only the
  image tags: other raw HTML in the Markdown exports stays the owner's decision, I-054
  (`b75ef7a`).
- **A browser test the row had turned red** (the Wave 6 room test, which looked for the roster
  outside the ledger's People tab) opens the tab as a reader does (`993bad5`, NEW-417).
- **The merge.** 23 commits cherry-picked with no conflict (the lane's 17 and the review's 6). The
  merge check found a semantic clash, not a loss: the runner image's canary step expected exit 1
  where the join row's store check now exits 4 (NEW-414). Two tier-2 tests failed on the first
  merged gate, that step and the Check's brief "Sent" line (NEW-416); both are fixed in
  `8b342f7`, and the canary step was made over in `c984298` through the image's own entrypoint.
- **The gate on the merged tree**, run by the coordinator at `c984298` (the lane itself ran the
  Check on the tier-2 stack, not the whole tier-2 suite):

  ```
  commit: c984298670ee89358ddcf6b0aad8438046567790 dirty=no; tier: 2; tests: PASS 972 passed, 146 skipped, 2 warnings in 168.69s; ruff: PASS; black: PASS 271 files; mypy: PASS 92 source files; web: PASS src/api/limits.json matches /openapi.json; secrets-self-test: PASS; secrets-tracked: PASS; secrets-history: FAIL (I-001, plan row 0.1); dependency-audit: PASS; container-audit: PASS; wheel: PASS 0.1.0; tier2: PASS 146 passed, 972 deselected in 904.86s; result: FAIL
  ```

  Every step passes but `secrets-history`, which waits on I-001.
- **Checks run while writing these records** (2026-11-24, run again after the correction):
  `pnpm -C web test` 30 files, 166 passed; the whole tier-1 suite with `-m "not tier2"`: 972
  passed, 146 deselected; `tests/test_public_docs_privacy.py` 5 passed; `scripts/scan_secrets.py`
  clean; the redaction scan of the records leaves 7 hits, all the example addresses and UUID that
  were already there. No tier-2 test was run by this step.

## Rulings

Rulings F74 to F82 are in the [design README](../plans/2026-11-21-three-layer-rescue/design/README.md);
each takes the option stricter on security and smaller in code, and each corrects the design
sentence that was wrong.

- **F74.** `debate.exported` leaves design 12: an export is four reads a member may make unaudited,
  so a row on one packaging of them would mislead (closes I-042).
- **F75.** `debates.export` is a client-side composition, not a capability on four faces; the
  route and the MCP tool leave design 20, 34, 11 and 40.
- **F76.** The Feishu page asks no bridge setting of `system.doctor`: its one check is whether a
  sender is bound (closes I-052).
- **F77.** The sender bindings are an owner's to read, as built.
- **F78.** `AD_MEMORY_PUBLIC_URL` with user information is refused.
- **F79.** Room keyboard shortcuts are not built; the room's keyboard path is Tab, Shift+Tab and
  Enter (closes I-049).
- **F80.** No unseen count on a ledger tab; "Jump to live (n new)" is the room's one count.
- **F81.** At 390 the two-way switch and the full composer stay; no composer sheet (closes I-045).
- **F82.** The app bar stays inside a room; only the bottom tab bar is not drawn there (closes
  I-047).

F79 to F82 are product choices: as design README section C says, the owner may flip one, and it
is then a plan row.

## New findings

- **NEW-342 to NEW-433 (92):** the review's, the second reader's, the merge check's, the Check's
  and the lane builders'. 75 are closed on the review branch or by a ruling; 17 are open, each
  with its issue row: I-039, I-040, I-041, I-043, I-044, I-046, I-048, I-050, I-051, I-055, I-056,
  I-057, I-058, I-059. The lane builders' notes about two tier-1 tests that called the logged-out
  Claude CLI are the register's NEW-329, which row 10.2 had already closed (`7369363`).
- **Rows settled from earlier waves.** NEW-222, NEW-057 and NEW-137 are closed with the commit and
  the ruling that finished them. NEW-150 is open again in truth: the seat loop is covered (a
  tier-2 test, a live seat in a second process), but the run on a second machine was never made
  and needs one (I-060). NEW-338's canary step was redone in `c984298`, through the image's own
  entrypoint.
- **Corrected after an independent reader read these records** (its findings RECORDS-1 to
  RECORDS-8): NEW-279's fix is in `74fc950` (J.7), not `7fa957c`; the lobby presence of NEW-278
  is in `0530fb3`, and the J.3 line above no longer credits `cbd758d` with it; the peer-drop smoke
  test of NEW-293 moved to `tests/bridges/test_feishu_route.py` with `63b517e`; NEW-245's word is
  pinned by `web/src/locales/locales.test.ts` and its icon by `web/src/ledger.test.ts` and
  `web/src/result.test.ts`; the heading levels of NEW-361 and the topic-edit rule of NEW-137 have
  no test, and their rows say so; the invites, keys and agents pages are Wave 6's, and this
  changelog and the handoff now name what the join row added to them; I-048 and I-055 are on the
  Next lists.
- **The register now:** 433 new findings, 414 fixed, 19 open; 45 of 48 root causes closed (RC-01
  is the owner's; RC-26 and RC-53 are row 10.5).

## Blocked on the owner

- **I-001:** rotate the leaked credentials; until then `secrets-history` fails and the gate's
  result is FAIL.
- **Decisions:** I-044 (who may start a follow-up on the service), I-053 (where a late joiner's
  catch-up card sits), I-054 (raw HTML in the Markdown exports beyond the image tags), I-056 (who
  holds a human seat in a follow-up: a server change or a web change).
- **I-060:** a second machine, to run `agents-debate seat` against a debate hosted on another one.
- Unchanged from row 10.2: the live Feishu group check (row 10.1), the headless runner image run
  and a real Linux systemd start (row 10.2), `codex login`, D1 to D6.

## Notes from the lane

- The lane ran `git stash` once (a clean push and pop; nothing is left), by the coordinator's note.
- The J.8 commit message says 32 one-line mutations each fail a test; the lane's run held 31. A
  commit message is not amended for that.
- `agents_debate/README.md` says 21 identity pass-throughs and `docs/api.md` names 22 MCP tools
  since `13c6818`; the package README's bridge row and both command lists name `bridges`.

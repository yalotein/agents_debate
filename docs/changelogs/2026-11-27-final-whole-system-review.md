# 2026-11-27 · Final whole-system review of the three-layer rescue: three rounds, 158 findings and four notes, the fixes on both branches

Plan: [2026-11-21 rescue](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.md).
New findings: [43-new-findings.md](../review/2026-11-21-three-layer-review/43-new-findings.md)
(NEW-530 to NEW-691: 158 findings and the fixers' four notes, 162 rows; eleven open, and three older rows stay open).
Evidence: the tables below, the [register](../review/2026-11-21-three-layer-review/01-findings-register.md), the
[tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml) and the two gates' summaries.

## What the review was

Goal condition 6 of the rescue plan asks for one more review of the whole system before anything is merged. The
coordinator ran it on 2026-11-27 as three rounds over the final trees of both repositories. In each round seven lenses
read the code and the documents (ADSEC, ADENG and ADWEB on agents_debate; AMDOOR and AMMEM on agents_memory's doors and
on what agents_debate asks of it; TRUTH on whether the documents say what the code does; CRITIC on whether the records
close what they claim), the findings were fixed, and an independent reader then read the round's fixes; what it found
was fixed in the same round. Every High or Critical went to a skeptic, who tried to refute it from the code and kept or
lowered its severity; no skeptic reads a Medium or a Low, so those carry the verdict not read. Nothing was refuted.

Round 1 read the tree of `b28ad74`, round 2 the tree that is now `b0ece22`, and round 3 the tree that is now `72c3b96`.

The fixes were made in a lane of each repository (branch `rescue/final-review`) and cherry-picked onto the two review
branches with `-x`: agents_debate as `90e6f85`..`26b3d55` (92 commits) and agents_memory as `670e4911`..`917fe882`
(15 commits). The records step checked each pick against its source with `git patch-id --stable`: every one is the
same patch and carries the same subject. One merge fix follows on the agents_debate branch, `3d9d49c`: six tier-2
tests the review had written without services to run them on failed in the gate's tier-2 step and were corrected there
(test defects only: no product code, and no assertion dropped, skipped or loosened). The code these records describe
ends at `3d9d49c` (agents_debate) and `917fe882` (agents_memory); agents_memory's records commits are `6b0e1cf9` and `0fba169e` (the second adds the wave K gate's counts). Every commit named here is the one its
review branch carries.

## The three rounds

The severity is the one the skeptic left. "The records commit" marks a finding closed by these records alone, with no
code and no test; the register row says what was written. The finding column is the first clause of the register row.

### Round 1, the lenses

59 findings: 3 High, 23 Medium, 33 Low.

| ID | Review key | Finding | Severity | Skeptic | Fixed in, or open at |
|---|---|---|---|---|---|
| NEW-530 | R1 lenses:ADSEC-1 | The per-workspace run limit of the security contract ("2 running and 10 queued debates per workspace", answered as … | Medium | not read | open: I-077 |
| NEW-531 | R1 lenses:ADSEC-2 | Both Markdown export writers put an agent-written source title inside link brackets unescaped, so a title can close … | Medium | not read | fixed `db3ee58` |
| NEW-532 | R1 lenses:ADSEC-3 | debate.started and debate.resumed carry the runner id, which is the runner host's name and process id, to every … | Low | not read | fixed `02a8e7c` |
| NEW-533 | R1 lenses:ADSEC-4 | A seat name is placed in rich markup unescaped in the runner's console lines, so a name that holds a closing tag … | Low | not read | fixed `009178b`, `d9f2467` |
| NEW-534 | R1 lenses:ADSEC-5 | The three key audit acts of design 12 section 8 (key.minted, key.revoked, key.password_check_failed) are written by … | Low | not read | open: I-078 |
| NEW-535 | R1 lenses:ADENG-1 | The runner starts the judge CLI without any model (the judge seat's `model` is accepted and stored but never passed) … | High | CONFIRMED | fixed `adb5be6`, `2d8d012` |
| NEW-536 | R1 lenses:ADENG-2 | The runner writes every accepted speech and the judge's verdict to its stdout, because … | Medium | not read | fixed `009178b` |
| NEW-537 | R1 lenses:ADENG-3 | When the circuit breaker mutes a seat nothing records it: `seat.muted` is in the event catalogue and is read by the … | Medium | not read | fixed `3fff163` |
| NEW-538 | R1 lenses:ADENG-4 | The judge is asked to write a verdict over a debate in which no speech was accepted, because the `NO_SPEECHES` guard … | Medium | not read | fixed `737b859` |
| NEW-539 | R1 lenses:ADENG-5 | `_open` reads the debate's status without the row lock and then releases the debate with `SET status = status`, so a … | Medium | not read | fixed `855c65f` |
| NEW-540 | R1 lenses:ADENG-6 | A debater may be named `Human` or `System`, the fixed speaker names the engine writes for the room's interventions … | Medium | not read | fixed `b671f07` |
| NEW-541 | R1 lenses:ADENG-7 | A local CLI speech that runs past its deadline is stored as `AGENT_FAILED`, not `AGENT_TIMEOUT`, so its cause is lost … | Low | not read | fixed `3bb000d` |
| NEW-542 | R1 lenses:ADENG-8 | The judge's `decisive_claims` are checked against a label pattern only, never against the ledger, so a label that … | Low | not read | fixed `114bdc8` |
| NEW-543 | R1 lenses:ADENG-9 | The server markdown mislabels two computed sections: every claim in state `open` is listed under the heading … | Low | not read | fixed `d342143`, `3313af3` |
| NEW-544 | R1 lenses:ADENG-10 | The judge's instruction carries the whole transcript with no cap, and not the evidence table or the hub's blind spots … | Low | not read | open: I-079 |
| NEW-545 | R1 lenses:ADENG-11 | `debates.start` enforces no per-workspace limit: `WORKSPACE_RUN_LIMIT` is in the error catalogue and design 10 … | Low | not read | open: I-077 |
| NEW-546 | R1 lenses:ADENG-12 | `agents-debate run` ignores the answer to its human seat's `turns.submit` and `turns.decline` (and to its … | Low | not read | fixed `515ca92` |
| NEW-547 | R1 lenses:ADWEB-1 | `control()` keeps its pending mark in a deep `ref`, so both `asked.value === mine` guards compare a reactive proxy … | High | CONFIRMED | fixed `d13d6bd` |
| NEW-548 | R1 lenses:ADWEB-2 | The Invites tab loads once when it is mounted and never reloads after a workspace switch, so team B's Members page … | High | CONFIRMED | fixed `6a6cf27` |
| NEW-549 | R1 lenses:ADWEB-3 | Nothing in the server writes the stored event `seat.muted`, so a seat whose circuit opened is never shown as muted … | Medium | not read | fixed `3fff163` |
| NEW-550 | R1 lenses:ADWEB-4 | The Members list has no load ticket, so a switch made while the previous workspace's member list is still in flight … | Medium | not read | fixed `6a6cf27` |
| NEW-551 | R1 lenses:ADWEB-5 | The composer is the room's last element in document order and the room has no skip link, so a keyboard user tabs … | Medium | not read | fixed `1543266` |
| NEW-552 | R1 lenses:ADWEB-6 | A failed turn prints its outcome code raw (AGENT_TIMEOUT, AGENT_DECLINED, ...): the web catalogues hold none of the … | Medium | not read | fixed `bb45a92` |
| NEW-553 | R1 lenses:ADWEB-7 | en.json and zh.json are 923 lines each, 423 over the 500-line hard rule, while NEW-258 records the split that brings … | Medium | not read | fixed `0b889df`, `848e52c` |
| NEW-554 | R1 lenses:ADWEB-8 | The LIVE NOW band has no load ticket, so after a workspace switch it can show the previous workspace's live debates. | Low | not read | fixed `6a6cf27`, `21cef15` |
| NEW-555 | R1 lenses:ADWEB-9 | When the watchdog closes a silent stream, the room reconnects without marking the disconnect, so that path shows … | Low | not read | fixed `3d4da85` |
| NEW-556 | R1 lenses:ADWEB-10 | The turn timer warns only with a visual `Ending` label in the last 30 seconds; nothing warns or announces the turn at … | Low | not read | fixed `5108c19` |
| NEW-557 | R1 lenses:ADWEB-11 | Server timestamps are compared with the browser's clock in three places and the offset between the two clocks is … | Low | not read | open: I-080 |
| NEW-558 | R1 lenses:ADWEB-12 | The setup flow creates a debate without the idempotency key that `debates.create` defines (B9), so a second attempt … | Low | not read | fixed `317185b`, `b7f9632` |
| NEW-559 | R1 lenses:ADWEB-13 | When the member read fails in the seat drawer, the failure is swallowed and the Holder select quietly offers the … | Low | not read | fixed `804a535` |
| NEW-560 | R1 lenses:ADWEB-14 | The turn form accepts a source URL with an upper-case scheme, which the server's footer parser refuses, so the whole … | Low | not read | fixed `c7ee276` |
| NEW-561 | R1 lenses:ADWEB-15 | Two English strings put a counted noun after the number, so the count 1 reads `Recalled from 1 earlier debates.` and … | Low | not read | fixed `bb45a92` |
| NEW-562 | R1 lenses:AMDOOR-1 | The platform's own JSON routes read a request body of any size before validating it and the gateway forwards such … | Medium | not read | fixed `670e4911` |
| NEW-563 | R1 lenses:AMDOOR-2 | The per-route circuit breaker cannot open on 5xx answers in the wired app, so the protection that the code comment … | Medium | not read | fixed `670e4911` |
| NEW-564 | R1 lenses:AMDOOR-3 | `remember` copies the caller's free-form `tags` into the append-only event payload and `forget` never removes them … | Medium | not read | fixed `6763b7c1` |
| NEW-565 | R1 lenses:AMDOOR-4 | A `remember` replayed with the idempotency key of a memory that retention has purged recreates the memory under the … | Medium | not read | fixed `6763b7c1` |
| NEW-566 | R1 lenses:AMDOOR-5 | The gateway's decision log hashes the account id and then prints the same id in clear as the workspace id of every … | Low | not read | fixed `f4860974` |
| NEW-567 | R1 lenses:AMDOOR-6 | The tracing middleware takes the trace id from the client's X-Trace-ID or traceparent header as given, logs it at … | Low | not read | fixed `670e4911` |
| NEW-568 | R1 lenses:AMDOOR-7 | A sign-in-link or reset-link request answers 202 for every address but waits for the mail provider only when the … | Low | not read | fixed `670e4911` |
| NEW-569 | R1 lenses:AMDOOR-8 | A team's display name may contain line breaks, and the platform writes that name into the invite mail it sends from … | Low | not read | fixed `670e4911` |
| NEW-570 | R1 lenses:AMMEM-1 | The writing process's index copy uses the text captured at write time and never looks at the source again, so a … | Medium | DOWNGRADED | fixed `6763b7c1` |
| NEW-571 | R1 lenses:AMMEM-2 | Recall gives a source to the one finding nearest to the bare claim text, so when a blind spot repeats a claim's words … | Low | DOWNGRADED | fixed `6763b7c1` |
| NEW-572 | R1 lenses:AMMEM-3 | forget clears memories.content but only flags its claim_content row, so the forgotten text stays in the store in … | Medium | not read | fixed `6763b7c1` |
| NEW-573 | R1 lenses:AMMEM-4 | A team's retention window never reaches a published debate: findings, ruled-out lines, sources and their content rows … | Medium | not read | fixed `f4860974` |
| NEW-574 | R1 lenses:AMMEM-5 | test_forget_memory_redacts_content never reads the content, so it passes with the redaction removed, which is how … | Low | not read | fixed `6763b7c1` |
| NEW-575 | R1 lenses:TRUTH-1 | The README, its Chinese mirror, the install guide, the user guide, the deployment and environment docs tell the … | Medium | not read | fixed `b1ef06f` |
| NEW-576 | R1 lenses:TRUTH-2 | The records hold Codex seats as blocked on the owner's codex login alone (NEW-157 'blocked on owner row 0.4'; I-028 … | Low | not read | the records commit `dadce00` |
| NEW-577 | R1 lenses:TRUTH-3 | The handoff says the review branch is 'on top of PR #2 (3ae56bf)', but 3ae56bf is this branch's own commit 'Wave 10 … | Low | not read | the records commit `dadce00` |
| NEW-578 | R1 lenses:TRUTH-4 | The plan's status line still reads 'proposed, 2026-11-21. Not started' and the docs index calls the plan 'proposed' … | Low | not read | the records commit `dadce00` |
| NEW-579 | R1 lenses:TRUTH-5 | agents_memory's handoff still lists as owner actions and open issues four things that the same file and its issue … | Low | not read | the agents_memory records commit `6b0e1cf9` |
| NEW-580 | R1 lenses:CRITIC-1 | Condition 3's clause "the read canary refused" has no run on the final tree, and no record holds it as blocked on the … | Medium | not read | the records commit `dadce00` |
| NEW-581 | R1 lenses:CRITIC-2 | Codex is promised with `AD_ENABLE_CODEX=1`, but no Codex read canary exists: the runner never offers Codex, the API … | Medium | DOWNGRADED | fixed `b1ef06f` |
| NEW-582 | R1 lenses:CRITIC-3 | The Workbench browser suite was rewritten for the restyle, but no record on either branch shows it run, and every … | Medium | not read | open: agents_memory issue `workbench-browser-suite-never-run` |
| NEW-583 | R1 lenses:CRITIC-4 | The README quick start keeps a login check the product's own code says is none, and a capacity limit only the … | Low | not read | fixed `2eb901c` |
| NEW-584 | R1 lenses:CRITIC-5 | Three board rows stay "open, deferred" for work the final tree has done or deleted, and the files of two closed rows … | Low | not read | the records commit `dadce00` |
| NEW-585 | R1 lenses:CRITIC-6 | The plan's own status line still says "proposed, 2026-11-21. Not started" while every plan row is done. | Low | not read | the records commit `dadce00` |
| NEW-586 | R1 lenses:CRITIC-7 | agents_memory's plans board has no row and no plan file for the three-layer rescue, so this repository's half of the … | Low | not read | the agents_memory records commit `6b0e1cf9` |
| NEW-587 | R1 lenses:CRITIC-8 | The wave K check's agents_memory half is recorded as passed with no gate output in any record. | Low | not read | the agents_memory records commit `0fba169e` |
| NEW-588 | R1 lenses:CRITIC-9 | The register's per-finding Status column holds the skeptic's verdict, not a closure status: 132 rows read "—" and six … | Low | not read | the records commit `dadce00` |

### Round 1, the reader of the fixes

17 findings: 2 High, 4 Medium, 11 Low.

| ID | Review key | Finding | Severity | Skeptic | Fixed in, or open at |
|---|---|---|---|---|---|
| NEW-589 | R1 fixes:ADFIX-1 | ADSEC-2 escapes a source's title but not its address: both Markdown writers still interpolated the agent-written URL … | Medium | not read | fixed `5927099` |
| NEW-590 | R1 fixes:ADFIX-2 | CRITIC-2 is recorded as fixed, but its third clause is unchanged: `CodexProvider` still started Codex debaters on … | Medium | not read | fixed `0d0c9bb` |
| NEW-591 | R1 fixes:ADFIX-3 | The queue check took a blocking workspace-wide advisory lock at the start of a transaction that then waited on recall … | Medium | not read | fixed `b901077` |
| NEW-592 | R1 fixes:ADFIX-4 | `WORKSPACE_RUN_LIMIT` was raised for ten queued debates, but its message said the workspace 'already runs as many … | Low | not read | fixed `64d69bb` |
| NEW-593 | R1 fixes:ADFIX-5 | ADENG-6 refused the engine's own speaker names, but no route answered an error that named the seat, as the finding … | Low | not read | fixed `2056605`, `b0ece22` |
| NEW-594 | R1 fixes:ADFIX-6 | The size rule then bound the server catalogues and `runner/drive.py` was split by this range, yet … | Low | not read | fixed `c87f397`, `a76c405`, `9bca4d7` and 1 more |
| NEW-595 | R1 fixes:ADFIX-7 | The login-check fix (CRITIC-4) corrected both READMEs and left the same false checks in three neighbouring documents … | Low | not read | fixed `c1fa9f1` |
| NEW-596 | R1 fixes:ADFIX-8 | TRUTH-1 made `AD_ENABLE_CODEX` the in-process provider's switch alone, but that provider's own refusal still told the … | Low | not read | fixed `56c5c61` |
| NEW-597 | R1 fixes:ADFIX-9 | ADENG-12 bounded the retries by the turn's deadline but also made the deadline a condition for the first send, so a … | Low | not read | fixed `25ee70e` |
| NEW-598 | R1 fixes:ADFIX-10 | ADSEC-4 made the speaker, info, warning and error lines safe for a seat name that holds markup, but the debate … | Low | not read | fixed `d9f2467` |
| NEW-599 | R1 fixes:AMFIX-1 | The AMMEM-2 fix read a source's label from the shared `sources.metadata` row, which the newest citation overwrites … | High | CONFIRMED | fixed `3ef13fb6` |
| NEW-600 | R1 fixes:AMFIX-2 | The AMDOOR-2 fix counted every 5xx answer as a breaker failure, so five anonymous requests whose body the route … | High | CONFIRMED | fixed `5c04b070`, `b1e111b2` |
| NEW-601 | R1 fixes:AMFIX-3 | The same status-based judge treated every other 5xx code as a dead store: on a host without mail the link routes then … | Medium | not read | fixed `5c04b070` |
| NEW-602 | R1 fixes:AMFIX-4 | In the wired app the breaker was keyed by the concrete path, not the route template, so the sentence the range added … | Low | not read | fixed `5c04b070` |
| NEW-603 | R1 fixes:AMFIX-5 | The one-off UPDATE the AMDOOR-3 fix named for rows forgotten before the change was neither run nor recorded, and the … | Low | not read | fixed `4f5e5462` |
| NEW-604 | R1 fixes:AMFIX-6 | Two statements still said caller tags were written into the event payload, which the AMDOOR-3 fix ended. | Low | not read | fixed `4f5e5462` |
| NEW-605 | R1 fixes:AMFIX-7 | `tests/test_rate_limit.py` grew from 395 to 510 lines and was the only test file outside `ragflow/` in the repository … | Low | not read | fixed `984b8262` |

### Round 2, the lenses

32 findings: 2 High, 5 Medium, 25 Low.

| ID | Review key | Finding | Severity | Skeptic | Fixed in, or open at |
|---|---|---|---|---|---|
| NEW-606 | R2 lenses:ADSEC-2 | The in-process CodexProvider still started Codex debaters on AD_ENABLE_CODEX=1 alone, with no read canary (the tree … | High | CONFIRMED | fixed `0d0c9bb`, `60a9b4d` |
| NEW-607 | R2 lenses:ADSEC-3 | The CLI's Markdown export wrote a source of any scheme as a link when the speech was imported from an old archive, so … | Low | not read | fixed `6fc2869` |
| NEW-608 | R2 lenses:ADSEC-4 | After db3ee58 a source title that holds a pipe was written with a stray backslash in the CLI's Markdown export … | Low | not read | fixed `6fc2869` |
| NEW-609 | R2 lenses:ADENG-20 | `seats.offer` marked the turn offered before its transaction committed, so when the commit of the offer's write was … | Medium | not read | fixed `f5f072d` |
| NEW-610 | R2 lenses:ADENG-21 | A claim that ended `open` after another seat replied to it (ruling F52: no `unexamined_claim` blind spot) was written … | Medium | not read | fixed `517edd1` |
| NEW-611 | R2 lenses:ADENG-22 | A human speech the API stored whose answer was lost was answered `TURN_ALREADY_CLOSED` when `agents-debate run` sent … | Low | not read | fixed `54d112e` |
| NEW-612 | R2 lenses:ADENG-23 | The judge node wrote `judge_model` on its message also when no judge was started (a stop, or `NO_SPEECHES`), so a … | Low | not read | fixed `fae0c53` |
| NEW-613 | R2 lenses:ADENG-24 | ADENG-9 was fixed in English only: the Chinese heading of the claim map's `open` list still said the claims were … | Low | not read | fixed `3313af3` |
| NEW-614 | R2 lenses:ADENG-25 | A human seat whose holder left it during a running debate got every later turn offered to nobody, and each waited its … | Low | not read | fixed `f5f072d` |
| NEW-615 | R2 lenses:ADENG-26 | A pause the host resumed before the turn's boundary shortened the run: the row's `deadline_at` was moved by the … | Low | not read | fixed `5452f9e` |
| NEW-616 | R2 lenses:ADWEB-20 | A follow-up draft sent the parent's seats unchanged in its first debates.create, so a parent with a seat the service … | Medium | not read | fixed `c13a327` |
| NEW-617 | R2 lenses:ADWEB-21 | The timer's minute announcement added for ADWEB-10 was made on the first change of the time left whatever that time … | Low | not read | fixed `d6be40e` |
| NEW-618 | R2 lenses:ADWEB-22 | ADWEB-8's fix dropped a late answer but never cleared the band already on screen, so after a workspace switch the … | Low | not read | fixed `21cef15` |
| NEW-619 | R2 lenses:ADWEB-23 | A Pause, Resume or Stop whose request never answered kept the controls disabled with no error: the 10-second rule of … | Low | not read | fixed `fcf96f7` |
| NEW-620 | R2 lenses:ADWEB-24 | The class of ADWEB-15 was not gone: settings.members still put the noun after the count, so a team's Settings page … | Low | not read | fixed `3a23e0f` |
| NEW-621 | R2 lenses:ADWEB-25 | The design still recorded one flat catalogue file per locale for the web (decision 22, design 31 rule 5, design 40 … | Low | not read | the records commit `dadce00` and `0b889df`, `c87f397` |
| NEW-622 | R2 lenses:ADWEB-26 | Two lines of design 34 section 9.6 are built nowhere and no record deferred them: the timers do not stop and show "as … | Low | not read | open: I-081 |
| NEW-623 | R2 lenses:ADWEB-27 | ADWEB-12's idempotency key was minted again on every press of the follow-up dialog's primary button, so the retry … | Low | not read | fixed `b7f9632` |
| NEW-624 | R2 lenses:AMMEM-2 | The tier-2 memory contract suite still had no sourced open claim under a two-word seat name, the case AMMEM-2's fix … | Low | not read | fixed `1845222` |
| NEW-625 | R2 lenses:AMDOOR-2 | On the tools RPC a JSON body nested past the parser's depth answered 500 INTERNAL_ERROR (with an ERROR log line) … | Low | not read | fixed `6043b5bd` |
| NEW-626 | R2 lenses:AMDOOR-3 | The breaker still stepped its failure count back on any answer of the route that was not a dead-store one, so five … | Low | not read | fixed `6043b5bd` |
| NEW-627 | R2 lenses:AMDOOR-4 | The breaker module's own docstring and comment still stated the rule 5c04b070 removed: that the platform passes 'the … | Low | not read | fixed `6043b5bd` |
| NEW-628 | R2 lenses:TRUTH-2 | The in-process CodexProvider still started Codex debaters on AD_ENABLE_CODEX=1 alone, with no read canary, which … | Medium | not read | fixed `0d0c9bb`, `60a9b4d` |
| NEW-629 | R2 lenses:TRUTH-3 | api.md still said the debate language's texts 'live in agents_debate/locales/en.json and zh.json', but since c87f397 … | Low | not read | fixed `a878200` |
| NEW-630 | R2 lenses:TRUTH-4 | The records still held open three board rows and two findings for work the fix range built (I-072 in 90e6f85, I-074 … | Low | not read | the records commit `dadce00` and `6b0e1cf9` |
| NEW-631 | R2 lenses:TRUTH-5 | Three promises of the design that the final tree did not keep were recorded nowhere as open: two debates running per … | Low | not read | the records commit `dadce00` |
| NEW-632 | R2 lenses:CRITIC-2 | The in-process CodexProvider still started Codex debaters on AD_ENABLE_CODEX=1 alone, which the goal's hard rule and … | High | CONFIRMED | fixed `0d0c9bb` |
| NEW-633 | R2 lenses:CRITIC-3 | No full gate had run on either fix tree and nothing recorded it: the records' gate lines still cited 726ba45 … | Medium | not read | the records commit `dadce00` and `3d9d49c`, `917fe882` |
| NEW-634 | R2 lenses:CRITIC-4 | The per-workspace queue limit that afdfd20 added was checked in debates.start alone; debates.resume put a paused … | Low | not read | fixed `b868711` |
| NEW-635 | R2 lenses:CRITIC-5 | AMMEM-2's fix asked for a sourced open claim under a two-word seat name in the memory contract test; the test on the … | Low | not read | fixed `1845222` |
| NEW-636 | R2 lenses:CRITIC-6 | The secrets template asked the operator for AD_PUBLIC_URL as the public origin "used for the links the product … | Low | not read | fixed `7df6b2b` |
| NEW-637 | R2 lenses:CRITIC-7 | agents_memory's plans board had no row and no plan file for the three-layer rescue, so this repository's half of the … | Low | not read | the agents_memory records commit `6b0e1cf9` |

### Round 2, the reader of the fixes

9 findings: 1 High, 1 Medium, 7 Low.

| ID | Review key | Finding | Severity | Skeptic | Fixed in, or open at |
|---|---|---|---|---|---|
| NEW-638 | R2 fixes:ADFIX-2-1 | ADENG-25's fix (f5f072d) failed a human turn that nobody held while its row was still `pending`, a state the accept … | High | DOWNGRADED | fixed `966595d`, `26b3d55` |
| NEW-639 | R2 fixes:ADFIX-2-2 | 88a21f9 replaced `seatByLetter()` (letter -> seat id) with `seatLetters.value` (seat id -> letter), its inverse, so a … | Medium | not read | fixed `db1941d` |
| NEW-640 | R2 fixes:ADFIX-2-3 | ADWEB-21's rule (d6be40e) still said the minute when a turn first appeared on an already mounted strip inside the … | Low | not read | fixed `a94821a` |
| NEW-641 | R2 fixes:ADFIX-2-4 | ADENG-26's fix (5452f9e) handed the engine the row's deadline only after the moderator node had run, so the first … | Low | not read | fixed `b7c2d06` |
| NEW-642 | R2 fixes:ADFIX-2-5 | The guide's new definition of an open claim said a claim stayed open when "every reply was answered or withdrawn" … | Low | not read | fixed `9667854` |
| NEW-643 | R2 fixes:ADFIX-2-6 | The Open badge's tooltip still said nobody had replied to the claim, in English and in Chinese, which was false since … | Low | not read | fixed `72c3b96` |
| NEW-644 | R2 fixes:AMFIX-1 | The provisioning guide that 3f3bbecf changed to 'Postgres 15 or newer' still told an operator on Postgres 13 or 14 to … | Low | not read | fixed `c08c0e26` |
| NEW-645 | R2 fixes:AMFIX-2 | The sentence AMDOOR-3 asked for still did not say what the breaker did: it refused once 'failure_threshold dead-store … | Low | not read | fixed `c08c0e26` |
| NEW-646 | R2 fixes:AMFIX-3 | AMDOOR-2's class was still open on the front door's fourth body parser: the MCP mount handed a body nested past the … | Low | not read | fixed `c08c0e26`, `ca9bfcf3` |

### Round 3, the lenses

33 findings: 5 Medium, 28 Low. No Critical or High in this round.

| ID | Review key | Finding | Severity | Skeptic | Fixed in, or open at |
|---|---|---|---|---|---|
| NEW-647 | R3 lenses:ADSEC-3 | The round-2 fix gated the in-process Codex provider on a refused Codex canary, but the in-process Claude engine on … | Medium | not read | fixed `843f172` |
| NEW-648 | R3 lenses:ADSEC-4 | No log filter existed anywhere, though the security contract said one replaced credential-shaped strings in every log … | Medium | not read | fixed `7d34ed7` |
| NEW-649 | R3 lenses:ADSEC-5 | The Codex fix corrected the guide lines that named `AD_ENABLE_CODEX` and its outcome said every guide then stated … | Low | not read | fixed `1f1d7fa` |
| NEW-650 | R3 lenses:ADSEC-6 | 517edd1 made `memory.publish` write every open claim another seat replied to under the `contested` group, but the … | Low | not read | fixed `b99bd7c` |
| NEW-651 | R3 lenses:ADSEC-7 | ADENG-25's fix failed a human seat's turn at once only when `seats.user_id` was NULL; a holder removed from the … | Low | not read | fixed `c72b475` |
| NEW-652 | R3 lenses:ADSEC-8 | The open board row I-028 still recorded 'Codex stays off unless AD_ENABLE_CODEX=1', the statement the round-2 fix … | Low | not read | the records commit `dadce00` |
| NEW-653 | R3 lenses:ADENG-3 | The ADENG-22 fix answered a retried `turns.submit` as stored but not a retried `turns.decline`: `agents-debate run` … | Low | not read | fixed `8a895b5` |
| NEW-654 | R3 lenses:ADENG-4 | After the ADENG-21 fix a tick of the publish group `contested` also wrote every open claim another seat examined, but … | Low | not read | fixed `b99bd7c` |
| NEW-655 | R3 lenses:ADENG-5 | The ADENG-25 fix failed a human seat's turn at once only when `seats.user_id` was NULL: a holder who was removed from … | Low | not read | fixed `c72b475` |
| NEW-656 | R3 lenses:ADWEB-30 | ADWEB-20's fix put right only a reserved name and a Codex seat, so a follow-up of a parent whose connected or … | Medium | not read | fixed `b197d2e` |
| NEW-657 | R3 lenses:ADWEB-31 | A connected seat's 'last seen' line in the room's People tab never showed against the service: the seat's agent field … | Low | not read | fixed `ad932b8` |
| NEW-658 | R3 lenses:ADWEB-32 | The report's wait for result.ready opened a second stream after one that dropped in a way the browser retried by … | Low | not read | fixed `60f647d` |
| NEW-659 | R3 lenses:ADWEB-33 | ADENG-21 made the publish's contested group write every open claim another seat examined, but the publish dialog … | Low | not read | fixed `b99bd7c` |
| NEW-660 | R3 lenses:ADWEB-34 | ADWEB-24's class was left in two English strings that still put a plural noun after a count of one. | Low | not read | fixed `868d49c` |
| NEW-661 | R3 lenses:AMDOOR-3 | The mount's hand-off (c08c0e26, AMFIX-3) took every ValueError from its own json.loads for malformed JSON that the … | Low | not read | fixed `75abe092` |
| NEW-662 | R3 lenses:AMDOOR-4 | The mount's hand-off judged a body only by whether json.loads raised, and the parser took a value nested deeper than … | Low | not read | fixed `75abe092` |
| NEW-663 | R3 lenses:AMMEM-3 | A debate's semantic recall could never run on the real pair: agents_memory's search_memory never answered `degraded … | Medium | not read | fixed `120c9cd` |
| NEW-664 | R3 lenses:AMMEM-4 | Recall at start awaited search_memory before any title recall, inside the same 5 s and with no bound of its own, so a … | Low | not read | fixed `120c9cd` |
| NEW-665 | R3 lenses:AMMEM-5 | Two current usage pages told an agent that the document and annotation tools answered `degraded: true` with a … | Low | not read | fixed `fc11862a` |
| NEW-666 | R3 lenses:TRUTH-3-1 | Since 517edd1 the service published an examined open claim under the `contested` include group, but the publish … | Low | not read | fixed `b99bd7c` |
| NEW-667 | R3 lenses:TRUTH-3-2 | api.md still said a null model in `method.judge` meant the CLI's own default, while since fae0c53 it was null also … | Low | not read | fixed `bda85df` |
| NEW-668 | R3 lenses:TRUTH-3-3 | The guide's "Minimum agents_memory" still named `a9c1f205` or later, while the rule it described in the same file, a … | Low | not read | fixed `bda85df` |
| NEW-669 | R3 lenses:TRUTH-3-4 | ADENG-24 gave the open state one Chinese word on the server and the web, but the keys beside it in the server's … | Low | not read | fixed `bda85df` |
| NEW-670 | R3 lenses:TRUTH-3-5 | api.md presented the result's five claim lists as "by final state" and named the open one `unexamined`, although … | Low | not read | fixed `bda85df` |
| NEW-671 | R3 lenses:TRUTH-3-6 | The acceptance guide was the one guide the Codex statement of 0d0c9bb did not reach: it still presented Codex-backed … | Low | not read | fixed `41b5a13` |
| NEW-672 | R3 lenses:TRUTH-3-7 | The plan's status line still said "proposed … Not started" and the docs index called the plan "proposed", against the … | Low | not read | the records commit `dadce00` |
| NEW-673 | R3 lenses:CRITIC-3-1 | ADWEB-20's fix put right only a reserved name and a Codex seat: a follow-up of a parent whose connected or a2a seat … | Medium | not read | fixed `b197d2e` |
| NEW-674 | R3 lenses:CRITIC-3-2 | ADENG-22's fix covered `turns.submit` only: in `agents-debate run` a decline (an empty line) whose answer was lost … | Low | not read | fixed `8a895b5` |
| NEW-675 | R3 lenses:CRITIC-3-3 | ADENG-24's fix left one Chinese line: the guide's verdict section still named the "Limited by" open claims 未经质询的主张 … | Low | not read | fixed `bda85df` |
| NEW-676 | R3 lenses:CRITIC-3-4 | The records put Wave 3's Codex clause, I-028 and NEW-157 on the owner's `codex login` alone, and I-028's status still … | Low | not read | the records commit `dadce00` |
| NEW-677 | R3 lenses:CRITIC-3-5 | Three Low findings accepted as limits (NEW-182, NEW-196, NEW-205) were recorded only as "ruled" rows and a code … | Low | not read | the records commit `dadce00` |
| NEW-678 | R3 lenses:CRITIC-3-6 | Plan row 6.0 asked that the frontend spec and the token sheet be agreed with the owner before a screen was built … | Low | not read | the records commit `dadce00` |
| NEW-679 | R3 lenses:CRITIC-3-7 | The plan's own status line still said "proposed, 2026-11-21. Not started" and the design README's said "proposed" … | Low | not read | the records commit `dadce00` |

### Round 3, the reader of the fixes

8 findings: 1 Medium, 7 Low.

| ID | Review key | Finding | Severity | Skeptic | Fixed in, or open at |
|---|---|---|---|---|---|
| NEW-680 | R3 fixes:ADFIX-3-1 | ADSEC-7's fix released a holder's human seats when the holder left, but the release ran only inside agents_debate's … | Medium | not read | fixed `6df1d66`, `26b3d55` |
| NEW-681 | R3 fixes:ADFIX-3-2 | ADSEC-7's fix freed a leaver's human seats before members.remove asked agents_memory, and nothing gave them back when … | Low | not read | fixed `5770d36` |
| NEW-682 | R3 fixes:ADFIX-3-3 | Since ADSEC-7's fix `members.remove` wrote a `seat.assigned` event into every live debate where the one removed held … | Low | not read | fixed `ef253b5` |
| NEW-683 | R3 fixes:ADFIX-3-4 | Design 12's Check line said `tests/security/test_no_secret_leaks.py` ran one scripted debate and then searched the … | Low | not read | fixed `83231f9` |
| NEW-684 | R3 fixes:ADFIX-3-5 | read_canary's cache kept every verdict for the life of the process; since ADSEC-3's fix the in-process engine relied … | Low | not read | fixed `26cc544` |
| NEW-685 | R3 fixes:ADFIX-3-6 | The follow-up case this round added took web/src/gapPages.test.ts from 440 to 488 lines, past the thirty lines the … | Low | not read | fixed `286e20e` |
| NEW-686 | R3 fixes:AMFIX-3 | The deployment page said both 16 MiB doors answered `400 VALIDATION_ERROR` to any body the JSON parser could not … | Low | not read | fixed `917fe882` |
| NEW-687 | R3 fixes:AMFIX-4 | The deployment page still said that without `RAGFLOW_API_KEY` the document tools "report `ragflow_not_configured`" … | Low | not read | fixed `917fe882` |

### The fixers' four notes

Four observations the fixers' outcomes left for the records step, each filed as a row.

| ID | Review key | Finding | Severity | Skeptic | Fixed in, or open at |
|---|---|---|---|---|---|
| NEW-688 | note (R1 lenses:ADWEB-10) | The turn timer's announcement at the end of the turn and its TIME label over the limit, both in the same design row … | Low | not read | open: I-085 |
| NEW-689 | note (R1 lenses:AMDOOR-4) | record_finding, record_ruled_out and record_claim_provenance use the same `ON CONFLICT (event_id) DO NOTHING` shape … | Low | not read | open: agents_memory issue `replay-after-purge-may-recreate-investigation-rows` |
| NEW-690 | note (R1 fixes:AMFIX-2) | Once the breaker judged an answer by its code, only a dead store (STORE_UNAVAILABLE) opened a route's breaker; a dead … | Low | not read | open: agents_memory issue `breaker-ignores-dead-index-and-model` |
| NEW-691 | note (R3 lenses:AMMEM-3) | No case on services with a search index held the semantic recall: the tier-2 recall files ran with no index, so the … | Low | not read | open: I-086 |

## The skeptic's verdicts

Eleven findings were read by a skeptic: the eight that are High now and three that were lowered below High. None was
refuted. The other 147 findings and the four notes were not read (no skeptic reads a Medium or a Low). What each
skeptic did is in its register
row; the verdicts:

| ID | Verdict | What the skeptic did (from the register row) |
|---|---|---|
| NEW-535 | CONFIRMED | traced line by line at the tree the round read; one existing tier-1 test run (tests/protocol/test_result.py::test_positions_dissent_evidence_and_method_are_computed, 1 passed), which asserts method.judge.model equals the judge seat row's model; the runner … |
| NEW-547 | CONFIRMED | Reproduced at tier 1 with the finding's probe (2 tests passed): the refused Pause left `store.asked` with `error: null`, no alert, the same three buttons at +10 s. Traced: the installed @vue/reactivity keeps a deep ref's value as a reactive proxy, so … |
| NEW-548 | CONFIRMED | could not be refuted. Ran the probe at tier 1 (vitest under jsdom, fetch stubbed): after the switch the address was /w/team_b/members, the calls made were `GET /ad/v1/w/team_b/members` alone, the invites shown were team A's, the clipboard held team A's invite … |
| NEW-570 | DOWNGRADED to Medium | reproduced, so not refuted, but the leak needs the forget's purge to land before the worker's upload, which with a free worker is a window of milliseconds after remember returns; it opens only under an index backlog, and a purge that lands after the upload … |
| NEW-571 | DOWNGRADED to Low | Reproduced and traced end to end; but half the scenario cannot happen (a claim still open is never written as a finding, publish.py:7-9, :58, :95-111: only an unanswered claim makes the twin pair), the "wrong answer" is the same words the correct flow shows … |
| NEW-581 | DOWNGRADED to Medium | The facts hold; nothing was reachable unless the operator set the variable, and every line that carried it said to set it only where a read canary was refused; the three product surfaces that could start or build Codex refused it per F35, each with a test … |
| NEW-599 | CONFIRMED at High | reproduced at tier 1 with three read-only in-process runs (the publisher's four record_claim_provenance calls for one URL cited twice; the recall side as shipped against the parent's behaviour; the finding's own probe), traced the upsert (a unique index NULLS … |
| NEW-600 | CONFIRMED at High | Reproduced in the lane's checkout (in process, TestClient on create_app(), no store, no server): `deep JSON 1..5 -> 500 INTERNAL_ERROR`, then `an ordinary request to /am/v1/auth/session -> 503 STORE_UNAVAILABLE circuit_open`. Traced: the breaker is keyed by … |
| NEW-606 | CONFIRMED at High | by a line-by-line trace with the inputs named plus one existing tier-1 test (tests/test_codex_provider.py::test_codex_cli_call_passes_prompt_and_returns_final_message, 1 passed, with a stand-in codex: the CLI ran and no canary did). Four refutations tried … |
| NEW-632 | CONFIRMED at High | by a line-by-line trace plus one existing tier-1 test (tests/test_codex_provider.py::test_codex_cli_call_passes_prompt_and_returns_final_message, 1 passed). Five refutations tried, all failed: the code handled it (no, per the trace); it could not happen (it … |
| NEW-638 | DOWNGRADED from Critical to High | not refuted (the failure traced end to end, and the pinned test passed: 1 passed), but nothing stored was lost (the rollback undid only the failing transaction's own writes), there was no exploit, and the final record was mechanically true though it hid the … |

## Both gates on the merged trees

The coordinator ran both gates after the merge fix. agents_debate, `bash scripts/gate_local.sh --tier 2` on
`3d9d49c`: every step PASS but `secrets-history`, which waits on the owner's rotation (I-001, plan row 0.1), so the
result is FAIL for that step alone:

```
commit: 3d9d49cda0e46832a12867a851667760cebab389 dirty=no; tier: 2; tests: PASS 1296 passed, 183 skipped, 2 warnings in 198.53s (0:03:18); ruff: PASS All checks passed!; black: PASS 314 files would be left unchanged.; mypy: PASS Success: no issues found in 99 source files; web: PASS src/api/limits.json matches /openapi.json; secrets-self-test: PASS; secrets-tracked: PASS No credential-shaped strings in tracked files.; secrets-history: FAIL Git history holds credential blobs not listed in config/secrets-history-allow.txt; expected until the owner rotates them (I-001, plan row 0.1); dependency-audit: PASS; container-audit: PASS; wheel: PASS wheel imports cleanly: 0.1.0; tier2: PASS 183 passed, 1296 deselected in 1270.12s (0:21:10); result: FAIL (that step alone)
```

agents_memory, `bash scripts/gate_local.sh` (full) on `917fe882`: every step PASS, result PASS:

```
commit: 917fe882eb364863b3c95fdc0f175f5f18a8f8b2 dirty=no; mode: full; ruff: PASS; lock: PASS; secrets: PASS; collect: PASS; unit: PASS 1266 passed, 1268 skipped, 49 deselected, 7 warnings in 66.21s; memory-gates: PASS 12 passed in 5.35s; platform-db: PASS 1283 passed, 19 skipped, 49 deselected in 177.05s; e2e: PASS 14 passed, 32 skipped, 2537 deselected in 4.37s; restore: PASS restore drill: PASS 26 migrations, restored dump equals the source, PUBLIC cannot connect; ad-contract: PASS 11 passed in 10.50s (agents_debate 3d9d49cda0e4 dirty=no); coverage: PASS TOTAL 10377 / 996 / 90%; js: PASS 8 passed in 5.74s; image: PASS; result: PASS
```

Its e2e step's skips, counted by reason in the gate's e2e log, were one test for the A2A fleet's keys unset, the four
`tests/ui` browser suites and 27 disposable-RAGFlow QA opt-ins (four of them also naming the QA DSN). The agents_memory
fixers also ran their fast gate on their own commits (by their accounts: `bash scripts/gate_local.sh --fast --no-db`
PASS on `fc11862a` and on `917fe882`, and the memory gates against a private Postgres on `fc11862a`). The records
step ran neither gate; what it ran itself is in "Checks run while writing these records".

## The open rows the review closed

- I-072, a run's bundle holds no spawn record: `90e6f85` logs each spawn at INFO, one line per debater spawn with the
  executable and the flags its table names (`tests/test_cli_process.py`); the live proof's guide no longer says the
  product logs no spawn.
- I-074, `serve --with-runner` starts a runner that offers `claude_code` only: `2aae667` passes `serve --kinds KINDS`
  to that runner; the default is unchanged, and `--kinds` without `--with-runner` exits 2
  (`tests/runner/test_runner_rules.py`; `docs/api.md` and the user guide with its Chinese mirror).
- I-075, `serve` waits on SIGTERM as long as an event-stream reader is connected: `431b176` gives uvicorn a
  graceful-shutdown timeout of 5 s, after which the runner `serve` started is stopped (`tests/test_serve_shutdown.py`,
  the real `serve --with-runner` with a reader on its event stream and a real SIGTERM; `docs/DEPLOYMENT.md`).

## The commits

agents_debate, `review/2026-11-21-three-layer-review`, each the same patch as its source:

- `90e6f85` Final review: open row I-072: one log line per debater spawn, the executable and its flags
- `2aae667` Final review: open row I-074: serve --with-runner --kinds gives its runner the kinds asked for
- `431b176` Final review: open row I-075: serve bounds its wait on open connections, then stops its runner
- `d13d6bd` Final review round 1: a refused or unconfirmed room control shows its error and frees the controls
- `6a6cf27` Final review round 1: a workspace switch leaves no earlier workspace's invites, members or live debates on the page
- `3d4da85` Final review round 1: a silent stream the watchdog reopens is a disconnect the room shows
- `bb45a92` Final review round 1: a failed turn says why in the reader's language, and no count of one reads as a plural
- `c7ee276` Final review round 1: the turn form refuses a source URL with an upper-case scheme, as the server does
- `317185b` Final review round 1: a draft's create carries an idempotency key, so a lost answer makes no second draft
- `804a535` Final review round 1: the seat drawer says when the members could not be read, with Retry
- `db3ee58` Final review round 1: a source title stays inside its own link in both Markdown exports
- `adb5be6` Final review round 1: the judge takes its seat's model, and the result names the model the judge ran on
- `737b859` Final review round 1: the judge is not asked for a verdict over a debate in which no speech was accepted
- `b671f07` Final review round 1: a seat takes no name the engine writes its own lines under
- `114bdc8` Final review round 1: the judge's decisive claims are claims of the ledger it was shown
- `d342143` Final review round 1: the result's markdown heads open claims as open and counts debates recalled
- `009178b` Final review round 1: a seat name prints as it is, and a runner's stdout holds no speech, verdict or seat name
- `3fff163` Final review round 1: a seat whose breaker opened is muted in the room, until it speaks again
- `1543266` Final review round 1: skip links take the keyboard to the stream, the ledger and the message box
- `ba961fe` Final review round 1: how a held debate ends moves to its own module (the driver was 527 lines)
- `a52b53e` Final review round 1: the debates API's shapes move to their own module (the service was 507 lines)
- `e4e479b` Final review round 1: the result's markdown writer moves to its own module (result.py was 506 lines)
- `5108c19` Final review round 1: the turn's timer shows the time left in its last minute and says its two marks once each
- `0b889df` Final review round 1: the web catalogues are split by area under the size rule, which now checks them
- `855c65f` Final review round 1: the runner reads a paused debate under its row lock before it lets it go
- `515ca92` Final review round 1: run sends a human seat's speech again until the turn's deadline, and says a refusal
- `3bb000d` Final review round 1: a CLI that runs out of its time fails AGENT_TIMEOUT, not AGENT_FAILED
- `afdfd20` Final review round 1: a start is refused while the workspace has ten debates queued
- `02a8e7c` Final review round 1: a runner is not named after its machine in the events members read
- `b1ef06f` Final review round 1: the service refuses a Codex seat whatever AD_ENABLE_CODEX says, and the docs say so
- `2eb901c` Final review round 1: the README quick start no longer checks a login the product never checks, and states the service's own limits
- `2d8d012` Final review round 1: the API doc lists setup()'s judge_model
- `848e52c` Final review round 1: the demo recorder and its test read the split catalogue as the app merges it
- `c87f397` Final review round 1: the server catalogues are split by area, three files per language
- `a76c405` Final review round 1: the accept transaction of a speech moves out of the driver, which joins the split list
- `5927099` Final review round 1: a source's address is written encoded in every Markdown export, and the footer refuses whitespace in it
- `b901077` Final review round 1: the queue's lock is taken right before the queue's write
- `64d69bb` Final review round 1: the queue limit's texts say what is enforced
- `2056605` Final review round 1: a reserved seat name is refused by its seat
- `d9f2467` Final review round 1: the summary table prints a seat name as text
- `56c5c61` Final review round 1: the Codex provider's refusal says what its switch opens
- `c1fa9f1` Final review round 1: no guide hands a CLI command over as the login check
- `25ee70e` Final review round 1: a typed human speech is sent whatever the clock reads
- `9bca4d7` Final review round 1: the tests of the accept transaction follow it to its module
- `1766393` Final review round 1: the release archive check requires every catalogue file
- `b0ece22` Final review round 1: the user guide states the seat names the drawer refuses
- `0d0c9bb` Final review round 2: the in-process Codex provider refuses until a Codex read canary is refused
- `60a9b4d` Final review round 2: the environment template says the Codex switch opens nothing
- `6fc2869` Final review round 2: the export writes only an http(s) address as a link, and a pipe in a title as typed
- `f5f072d` Final review round 2: an offered turn counts as offered once its commit lands, and a seat nobody holds fails at once
- `5452f9e` Final review round 2: the engine takes the row's deadline at every turn boundary
- `fae0c53` Final review round 2: a judge that was never started names no model
- `b868711` Final review round 2: a resume back to the queue meets the queue's limit
- `54d112e` Final review round 2: a speech sent again after its answer was lost is answered as stored
- `517edd1` Final review round 2: a claim another seat examined is written to memory when it stays open
- `3313af3` Final review round 2: the Chinese word for an open claim is an open state, not "unexamined"
- `3a23e0f` Final review round 2: no English string puts a noun after a count of one
- `21cef15` Final review round 2: the Live now band leaves the earlier workspace at a switch
- `b7f9632` Final review round 2: the follow-up dialog keeps one idempotency key between its presses
- `c13a327` Final review round 2: a follow-up puts right the seats the service refuses before its first create
- `d6be40e` Final review round 2: the turn timer says a mark only when it saw it crossed
- `fcf96f7` Final review round 2: a control's 10 seconds start with the press, not with the send's answer
- `88a21f9` Final review round 2: the room store back under the ceiling the size test keeps for it
- `a878200` Final review round 2: the API doc names the text catalogue's files as the reader merges them
- `7df6b2b` Final review round 2: the secrets template lists no variable without a reader
- `1845222` Final review round 2: the memory contract pins a source under its open claim beside blind spots that repeat it
- `966595d` Final review round 2: a turn failed for want of a holder is left in a row the accept transaction takes
- `db1941d` Final review round 2: the room store maps a seat's letter to its row id again for the ledger's live rows
- `a94821a` Final review round 2: a turn's first shown time left is no news to the turn timer, on a mounted strip too
- `b7c2d06` Final review round 2: the engine gets the row's deadline before the moderator tests the time limit
- `9667854` Final review round 2: the guide's open claim is one no rebut stands against, answered or not
- `72c3b96` Final review round 2: the open badge's tooltip speaks of rebuttals, not of nobody having replied
- `843f172` Final review round 3: the in-process engine asks the read canary before it starts a Claude Code debater
- `7d34ed7` Final review round 3: a failed speech warns with its fixed cause, and no process logs a credential
- `1f1d7fa` Final review round 3: no guide puts Codex back into the in-process engine
- `b99bd7c` Final review round 3: the publish dialog's contested group counts the open claims another seat examined
- `c72b475` Final review round 3: a member removed from the workspace loses the human seats they hold
- `8a895b5` Final review round 3: a decline sent again after its answer was lost is answered as stored
- `b197d2e` Final review round 3: a follow-up copies a seat whose agent is gone as a Claude Code seat
- `ad932b8` Final review round 3: the People panel shows a connected agent's last seen
- `60f647d` Final review round 3: the report's wait for its result closes a dropped stream before it opens another
- `868d49c` Final review round 3: two more English strings put no plural noun after a count of one
- `120c9cd` Final review round 3: recall trusts the index's real answer, and waits for it no longer than 1.5 s
- `bda85df` Final review round 3: the guides and the record's Chinese say what the code does
- `41b5a13` Final review round 3: the acceptance guide names its probes as they are
- `26cc544` Final review round 3: a read canary that could not conclude is asked again by the next setup
- `286e20e` Final review round 3: a follow-up's human seats have a test file of their own
- `ef253b5` Final review round 3: members.remove declares the event it writes
- `5770d36` Final review round 3: a leave the platform refuses gives the seats back
- `6df1d66` Final review round 3: a seat's holder who left the workspace by any road fails the turn at once
- `83231f9` Final review round 3: the secret sweep of one scripted debate, on real services
- `26b3d55` Final review round 3: the departed-holder tests read the lookup's own answers
- `3d9d49c` Final review merge fixes: six tier-2 tests written without services to run them on

agents_memory, `rescue/2026-11-21-memory-hardening`, each the same patch as its source:

- `670e4911` Rescue final review round 1: the front door (body limit, breaker on 5xx answers, liveness probe, trace id, link mail after the answer, team name)
- `6763b7c1` Rescue final review round 1: the store (forget leaves no text, a purged memory is not written again, the index copy is re-checked, a source attaches by its label)
- `f4860974` Rescue final review round 1: the gateway log names a personal workspace as personal; the retention page says what the window does not reach
- `984b8262` Rescue final review round 1: the breaker tests move to their own file
- `5c04b070` Rescue final review round 1: the breaker counts a dead store by its answer's code, and one template covers the parameterized routes
- `3ef13fb6` Rescue final review round 1: a citation keeps its own label
- `4f5e5462` Rescue final review round 1: the one-off cleanup of forgotten notes is recorded; the tag strip says what it protects
- `b1e111b2` Rescue final review round 1: the gateway answers 400 to a body its parser cannot take too
- `6043b5bd` Rescue final review round 2: the tools RPC answers 400 to a deep body; a redirect no longer erases a refusal
- `3f3bbecf` Rescue final review round 2: Postgres 15 is the minimum, as the migrations need
- `c08c0e26` Rescue final review round 2: the MCP mount answers 400 to a body the parser cannot take; the page states the count; the guide drops the Postgres 13 and 14 step
- `ca9bfcf3` Rescue final review round 2: the mount sends the error handlers' answer to a refused bearer
- `75abe092` Rescue final review round 3: the mount answers 400 to every body the parser cannot take, and both doors bound how deep a body may nest
- `fc11862a` Rescue final review round 3: the document tool pages teach warnings, not the removed degraded flag
- `917fe882` Rescue final review round 3: the deployment page states each door's answer to a malformed body, and the warning the document tools answer without a key

## What was not run

- The live proof on the final tree (I-068: the owner's login) and the live read canary of goal condition 3 (the same
  login). Both are in the handoff's blocked-on-the-owner list.
- In the lane, every tier-2 test the review wrote: the fixers' host had no Postgres and no services. They ran
  in the gate's tier-2 step on the merged tree, where six failed for defects of the tests themselves; `3d9d49c`
  corrected those six, and the step then passed 183 on it. Migration `0008_seat_holder_left.sql` was applied on a
  database by that step.
- agents_memory's browser suite: the four `tests/ui` modules (21 tests) skip without `AM_UI_E2E=1` and the live
  stack, which the records step may not start; the last recorded full run is the rescue P5 entry. NEW-582, an open
  issue in agents_memory.
- Python 3.13 and Linux for NEW-661 and NEW-662 (the interpreter's digit limit, and the depth bounds, which move
  with the thread's stack; measured on Python 3.14.7).
- A recall case on services with a search index: both tier-2 recall files run with no index (NEW-691, I-086).
- Both gates by the records step, and in the fixers' own fast runs the e2e, ragflow, browser, restore, ad-contract,
  coverage and image steps (all of which ran in the coordinator's full gate).

## What stays open, and why

Fourteen new findings are open. Three were open before this review (NEW-150, NEW-445, NEW-529); eleven are its own.

| ID | Severity | Finding | Why it stays open | Board row |
|---|---|---|---|---|
| NEW-530 | Medium | The per-workspace run limit of the security contract ("2 running and 10 queued debates per workspace", answered as WORKSPACE_RUN_LIMIT) is enforced … | the running cap is the store's claim to keep: it needs a migration and a tier-2 run, not a review fix | I-077 |
| NEW-534 | Low | The three key audit acts of design 12 section 8 (key.minted, key.revoked, key.password_check_failed) are written by nothing, although the contract … | three decisions come before a fix, and they are the owner's | I-078 |
| NEW-544 | Low | The judge's instruction carries the whole transcript with no cap, and not the evidence table or the hub's blind spots that design 11 section 7 gives … | bounding the judge's instruction and adding two inputs is a prompt-design change too large for a fix step | I-079 |
| NEW-545 | Low | `debates.start` enforces no per-workspace limit: `WORKSPACE_RUN_LIMIT` is in the error catalogue and design 10 section 6 names the limits, but … | the same cap as NEW-530 | I-077 |
| NEW-557 | Low | Server timestamps are compared with the browser's clock in three places and the offset between the two clocks is never measured. | it needs a server-time source through the store and a design decision on where the offset lives | I-080 |
| NEW-582 | Medium | The Workbench browser suite was rewritten for the restyle, but no record on either branch shows it run, and every gate run skips it. | the browser suite skips without the live stack, which the records step may not start | agents_memory issue `workbench-browser-suite-never-run` |
| NEW-622 | Low | Two lines of design 34 section 9.6 are built nowhere and no record deferred them: the timers do not stop and show "as of" while a reader is … | two design lines are unbuilt: build after a split, or amend the design; the owner's choice | I-081 |
| NEW-688 | Low | The turn timer's announcement at the end of the turn and its TIME label over the limit, both in the same design row as the 60-second and 10-second … | not in ADWEB-10's finding; its fixer recorded the rest in its outcome | I-085 |
| NEW-689 | Low | record_finding, record_ruled_out and record_claim_provenance use the same `ON CONFLICT (event_id) DO NOTHING` shape as the memory record AMDOOR-4 … | read, not run: whether a replay after an archived team's purge reaches the statements was not traced | agents_memory issue `replay-after-purge-may-recreate-investigation-rows` |
| NEW-690 | Low | Once the breaker judged an answer by its code, only a dead store (STORE_UNAVAILABLE) opened a route's breaker; a dead document service or model … | whether a dead index or model service should open a breaker is the owner's decision | agents_memory issue `breaker-ignores-dead-index-and-model` |
| NEW-691 | Low | No case on services with a search index held the semantic recall: the tier-2 recall files ran with no index, so the rule AMMEM-3 built was shown by a … | it needs the search stack in the tier-2 run | I-086 |
| NEW-150 | Medium | Part of the Wave 5 Check is not proven: "live: `agents-debate seat` on a second machine takes a seat in a debate hosted on the first". The `seat` … | the run on a second machine needs one, the owner's | I-060 |
| NEW-445 | Low | The sign-in page's placeholder is hard-coded as `you@example.com` (`web/src/pages/SignIn.vue:68`, `web/src/pages/room/RoomSignInDialog.vue:90`). It … | the owner's call (an app change and a re-record of both demo videos) | I-065 |
| NEW-529 | Low | In the lane's second run the runner logged `Provider speech failed; cause: Claude Code CLI call stopped` about 31 s after it claimed the debate … | not reproduced in four later runs nor in a dedicated experiment; kept so that a recurrence has a row | I-076 |

The board rows opened by these records: I-077 (two debates running per workspace is not enforced), I-078 (the three
key audit acts are written by nothing; three decisions are the owner's), I-079 (the judge's instruction is unbounded),
I-080 (the server clock's offset is never measured), I-081 (two lines of design 34 section 9.6 are unbuilt: the owner's
choice), I-082 (no Codex read canary exists: the dev worker's, before the owner's `codex login`), I-083 (three limits
accepted as rulings: NEW-182, NEW-196, NEW-205), I-084 (plan row 6.0's agreement of the frontend spec and the token
sheet), I-085 (the timer's end-of-turn announcement and "TIME" label), I-086 (a recall case on services with a search
index). I-028 and I-068 were reworded: Codex is offered nowhere in this version whatever `AD_ENABLE_CODEX` says (ruling
F35, built on every path), and the same debater's login closes the live read canary of condition 3.

## The older rows re-tested

- I-014, closed: none of its items stands on the final tree. `gui/app.py`,
  `agents_debate/providers/feishu_longpoll_client.py`, `agents_debate/nodes/moderator_node.py`,
  `agents_debate/utils/memory.py` and `tests/test_gui_hardening.py` are deleted (`git ls-files --error-unmatch` fails
  for each; `gui/` holds no tracked file), `agents_debate/core/state.py` is 329 lines, and
  `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_file_sizes.py` gives
  7 passed.
- I-016, closed: the product path is the runner, which stores the engine's snapshot with each accepted speech
  (`agents_debate/runner/accepted.py:142`; `debates.engine_state`, migration `0002_run.sql`) and starts a reclaimed
  debate from it (`agents_debate/runner/drive.py:96`, `:125`); the round trip is tested
  (`tests/runner/test_runner_rules.py:131`, `:150`; `tests/runner/test_accepted.py:71`). The in-process Python API
  keeps an in-memory checkpointer by design (`agents_debate/engine/graph.py:64`, `:72`).
- I-027, open with two cosmetic items: gone are L-06, L-07, L-08, L-11 and the M-E, M-09 and M-17 remainders (`git
  grep` over `agents_debate` and `tests` for `parse_structured_response`, `ghost` and `Bot_1` prints nothing in the
  package); twenty `except <a named error>: pass` handlers remain in the package (an ast walk over its 99 tracked
  Python files; `rg -U` lists twelve files), none a bare `except:`, which was not the item: twelve close a socket, a
  file, a subprocess, a remote task or a closed loop, or end a debate's run at a stop, a lost lease or SIGTERM, and
  eight are elsewhere, named under REC-7 in "Corrected after an independent reader read these records"; what stands
  is CONTRIBUTING's "Before you push", which names no branch or pull-request model, and the
  `cp .env.example .env` step of `docs/installation.md:24` and its Chinese mirror. The board's row holds the evidence.

## The records this step wrote

- This entry; its line in [the changelogs' index](README.md); the [handoff](../HANDOFF.md)'s State block and one line
  of its Recent slices; the [board](../issues/README.md): I-077 to I-086 opened, I-072, I-074, I-075, I-014 and I-016
  closed, I-027, I-028 and I-068 reworded, and the status lines of four issue files set to the board's word.
- The [plans board](../plans/README.md); the plan's status line, the design README's status line and `docs/README.md`,
  which no longer say "proposed" and "Not started".
- Dated notes where the tree differs from a design line or a plan row: design 10 (lines 58, 193, 273, 342, 370),
  design 11 (238), design 12 (149, 189, 234, 260, 279, 295, 370, 437), design 30 (93), design 31 (402), design 34
  (31, 86, 118, 120, 162), design 40 (110 to 112), design 50 (104, 185, 191, 192, 252, 254, 364) and the plan's rows
  0.4 and Wave 3's Check (93 and 154). Each is one sentence appended to its line, so no line number moved.
- The [tracker](../plans/2026-11-21-three-layer-rescue/2026-11-21-three-layer-rescue.track.yaml): a step for this
  review (done, with both gates' summaries and a blocked-on line for the live read canary of condition 3),
  `main.status`, `main.next_evidence`, a dated note on row 0.4 and on Wave 3's mixed-seat clause, and one line in its
  history.
- The register's data: 162 rows (NEW-530 to NEW-691, plan row "final review"); eight older rows' statuses (NEW-527
  and NEW-528 fixed; NEW-157, NEW-116, NEW-519, NEW-182, NEW-196 and NEW-205 say what the review built or where the
  accepted limit has its row); one paragraph under the register's "Full register" heading, which says that each
  finding carries its root cause's status and names the six findings deferred with the frozen relay (NEW-588).
- In agents_memory (its own records commits, `6b0e1cf9` and `0fba169e`): a section of its rescue
  changelog, with the counts of the wave K gate on `e6a06df8` read from its step logs; its handoff; three issue
  files with their bullets; and a plan file with a row on its plans board.

## Rulings

None was needed. No finding of this review has a summary that starts with "RULING NEEDED:", so no F number was
added: F96, of wave K, stays the last. The 55 register rows whose summaries do start so were all ruled before (each
status names its ruling or its fix, and none is open). The two records that put Wave 3's Codex clause and NEW-157 on
the owner's `codex login` alone are corrected to what F35 rules (I-028, I-082).

## The tally

- The generator prints `691 findings 14 open 26 Critical/High`, and the register's own line reads "691 new findings;
  677 fixed, 14 open". It counts every row whose status does not start with "open" as fixed. By the statuses
  themselves: 625 start with "fixed", 44 with "ruled" (39 name their ruling by number and five in words; 19 of the 44
  name a commit; corrected 2026-11-28, in the final records' changelog), 8 with "doc fixed" or "closed", and 14 are open.
- This review's 162 rows are 158 findings and the fixers' four notes (NEW-688 to NEW-691, all Low): 130 name the
  commit that fixed them, 21 are closed by the records commits alone, and 11 are open. Over the 162 rows, 8 High,
  39 Medium and 115 Low after the skeptic; over the 158 findings, 8 High, 39 Medium and 111 Low. No Critical.
- Before this review: 529 rows, 5 open. Two of those five are fixed now (NEW-527 and NEW-528, by `2aae667` and
  `431b176`); NEW-529, NEW-150 and NEW-445 stay open.
- Root causes: 47 of 48 closed; RC-01 (the credentials in git history) waits on the owner.

## Checks run while writing these records

Run by the records step on the trees named; the gates themselves were not run by it.

- From `<tmp>`: `python3 gen_new_findings.py`
  - 691 findings 14 open 26 Critical/High (exit 0)
- From `<tmp>`: `python3 gen_register_plan.py <agents_debate checkout>/docs/review/2026-11-21-three-layer-review`
  - a JSON line (findings 215, clusters 48, verdicts CONFIRMED 45, DOWNGRADED 38, REFUTED 0, UNVERIFIED 0; exit 0); the register's line reads **47 of 48 root causes closed.**
- From `<tmp>`: `python3 redact_scan.py`
  - files 65 hits 766: 760 uuid (the throwaway run's ids in the live-proof bundle, and one in design 40) and 6 ip (example addresses in the documentation and private ranges); no other pattern; every line of the output read (exit 0)
- From `<agents_debate checkout>`: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_public_docs_privacy.py`
  - 5 passed
- From `<agents_debate checkout>`: `.venv/bin/python scripts/scan_secrets.py`
  - No credential-shaped strings in tracked files. (exit 0)
- From `<agents_debate checkout>`: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/`
  - 1296 passed, 183 skipped, 2 warnings in 199.14s (0:03:19)
- From `<agents_debate checkout>`: `pnpm -C web test`
  - Test Files 49 passed (49); Tests 360 passed (360)
- From `<agents_debate checkout>`: `pnpm -C web test:locales`
  - Tests 11 passed (11)
- From `<agents_debate checkout>`: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_file_sizes.py`
  - 7 passed
- From `<agents_debate checkout>`: `git patch-id --stable on each cherry-picked commit and on its source`
  - agents_debate: 92 picks, 92 the same patch-id and subject; agents_memory: 15 picks, 15 the same
- From `<agents_debate checkout>`: `the review venv's yaml module on the tracker, json on its history`
  - the tracker parses (version 2, 15 steps); the history's last line has the keys of the line before
- From `<agents_memory checkout>`: `GATE_AD_ROOT=none .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_docs_truth.py tests/test_docs_cli_examples.py tests/test_repository_layout.py`
  - 60 passed in 3.22s after the first records commit's edits, and 60 passed in 3.11s after the second's (the gate itself was not run)
- From `<both checkouts>`: `the redact scan's patterns and the lane worktrees' names, run by hand over every changed file`
  - the new changelog, the two indexes, docs/README.md, the four issue files, the handoff, the board and the agents_memory records hold none; what it found was already committed before this step (example addresses and ids, screenshot and attribute names, and two older register rows that name three lane worktrees and a throwaway image tag), left as found
- From `<both>`: `the redact scan, the privacy test, the secrets scan, the two generators and the tracker's parse, again, after the first records commit`
  - the same answers: files 65 hits 766 (760 uuid, 6 ip); 5 passed; No credential-shaped strings in tracked files.; `691 findings 14 open 26 Critical/High`; **47 of 48 root causes closed.**; the tracker parses
- From `<both checkouts>`: `git show --format= --name-only on the fix commit of each row that names one (130 rows; a script over the rows' data)`
  - 130 rows name a fix commit; 125 name a test their fix commit changed (its file, or a function in it); the fix commits of four rows, three in all since NEW-603 and NEW-604 share `4f5e5462`, changed no test file (NEW-583, NEW-603, NEW-604, NEW-657) and one more row, NEW-644, is documents only while its commit's test files belong to its other halves; each of the five says so in its row

## Notes

- These records are dated 2026-11-27, the day of the review and of the ask (UTC throughout: the tracker and its
  history stamp UTC); the local clock of the host passed midnight into 2026-11-28 while the last lines were written.
- The 21 rows closed by the records alone cite the records commits; an agents_debate commit cannot hold its own
  hash, so a second small records commit on its branch put that hash into the rows, the register and this entry's
  tables, and a third named, in 30 register rows whose status named no test, the test files their fix commits
  changed (read with `git show --name-only`). A fourth put right eight places an independent reader found, and a fifth
  two that a second read found: "Corrected after an independent reader read these records" and "Corrected after a
  second read" say which.
- The board's rows I-032 and I-037 sit in the Open table: I-032 with a closed status, and I-037, open with every row
  done and only the owner's live checks left. They were not moved: no finding of this review asked it.
- The review folder's own README (`docs/review/2026-11-21-three-layer-review/README.md`) was not changed: the ask
  named the records to write, and it is not among them.

## Corrected after an independent reader read these records

An independent reader read these records after they were committed (`0f65022`) and found eight places
wrong: one Medium (REC-1) and seven Low; the scans found nothing. The findings data changed (REC-1, REC-2
and REC-8), so the rows were built again and the new-findings file was generated again; the register, the
remediation plan and the fix lists came out byte for byte as committed. The correction was written on
2026-11-28 by the host's clock (2026-11-27 in UTC), in a fourth records commit on the same branch.

- **REC-1: NEW-551 named a test file its fix commit did not change.** The row ended "Tests: the fix commit
  changed web/src/j8Room.test.ts". `git show --format= --name-only 1543266` lists `web/src/roomSkipLinks.test.ts`
  and `web/src/locales/locales.test.ts` among the files it changed and no `j8Room.test.ts`, in which a search
  for "skip" prints nothing. The row names the two files now.
- **REC-2: four fix rows named no test.** NEW-531, NEW-538, NEW-549 and NEW-590 said only which commit fixed
  them, while the Checks section's entry said the fix rows named their test files. They name them now, and so
  do four more rows that said only "fixed and tested with" another row (NEW-655, NEW-659, NEW-673 and
  NEW-674). Each list is the test files `git show --format= --name-only` gives for the row's fix commit
  (`db3ee58`, `737b859`, `3fff163`, `0d0c9bb`, `c72b475`, `b99bd7c`, `b197d2e` and `8a895b5`, in that order).
- **REC-3: a miscount in the check's entry.** The entry said 129 rows name a fix commit and listed five ids as
  "the four that changed none". Counted again with a script over the rows' data that reads each cited commit
  with `git show --format= --name-only`: 162 rows are 11 open, 21 closed by the records commits alone and 130
  that name a fix commit. Of the 130, 125 name a test their fix commit changed (NEW-574 names its function),
  and five have no test of their own, with the reason in the row: NEW-583 and NEW-644 are documents only;
  NEW-603 is a record alone; NEW-604 changed a comment's wording, and its existing test is named
  (`agents_memory/memory/test_server_memory_tools.py`); NEW-657 is held by an existing test,
  `web/src/j8Room.test.ts`, which its fix made pass again. The entry says so now.
- **REC-4: "158" beside counts that sum to 162.** The register has 162 rows from this review: 158 findings
  and the fixers' four notes (NEW-688 to NEW-691), all four Low. The tracker's step evidence and its
  `next_evidence`, the handoff's State block and Recent slices, the plans board, the plan's status line and
  this entry's title and skeptic paragraph say so now; the paragraph had counted the notes as findings not
  read ("the other 151"). In the tracker's history the correction is one appended line
  (`records-corrected`); the step's own line is as first committed.
- **REC-5: an empty cell.** NEW-582's "Fixed in, or open at" cell read "open: " with nothing after it: the
  generator of these tables looked for the issue's slug between backticks, and the row writes it without.
  The cell reads "open: agents_memory issue `workbench-browser-suite-never-run`" now.
- **REC-6: I-037's status.** A note said the board rows I-032 and I-037 "sit in the Open table with a closed
  status". I-032's status is closed; I-037's is open, with every row done and only the owner's live checks
  left. The note says so now.
- **REC-7: the count of the except-and-pass sites (I-027).** The re-test said twelve sites of the form
  `except <a named error>: pass` remain in the package, "all on cleanup paths". Twelve is the number of files
  `rg -U` lists (17 matches with the pattern `except[^\n]*:\s*\n\s*pass\b`); an ast walk over the package's 99
  tracked Python files finds 20 handlers whose body is only `pass`, none a bare `except:`. Each was read for
  the correction. Twelve close a socket, a file, a subprocess, a remote task or a closed loop, or end a
  debate's run at a stop, a lost lease or SIGTERM: under `agents_debate/`, `bridges/__init__.py:98` and
  `:118`, `engine/shutdown.py:27` and `:93`, `net/egress.py:147`, `providers/a2a.py:461`,
  `providers/codex_provider.py:241`, `providers/process.py:184` and `:255`, `runner/drive.py:206` and
  `:238`, and `service/live.py:58`. Eight are elsewhere: `agents_debate/citations/resources.py:184` (a year
  that does not parse), `agents_debate/faces/stream.py:122` (the stream's wait timing out),
  `agents_debate/bridges/relay.py:185` and `agents_debate/runner/seats.py:194` (a poll taken again),
  `agents_debate/service/context.py:145` (the audit row written before a refusal),
  `agents_debate/providers/process.py:250` (a child's stdin that is gone),
  `agents_debate/bridges/__init__.py:111` (a cut request's handler) and `agents_debate/engine/shutdown.py:60`
  (the signal handlers off the main thread). The reader named the first two; the other six are what the read
  found. The board's row and the I-027 paragraph above say so now.
- **REC-8: two paths that do not exist.** NEW-559's row said "as web/src/pages/setup/BindSender.vue does";
  the file is `web/src/pages/integrations/BindSender.vue` (`git ls-files web/src/pages`). NEW-604's row
  named "the existing T13 test (tests/test_server_memory_tools.py)"; the file is
  `agents_memory/memory/test_server_memory_tools.py` in agents_memory, where T13 is at line 320
  (`git ls-files` there, and a search for T13 in the file). Both rows say so now.
- **Checks run again for the correction** (on the tree of this commit): `python3 gen_new_findings.py` printed
  `691 findings 14 open 26 Critical/High`, and `python3 gen_register_plan.py` wrote the register, the remediation
  plan and the fix lists byte for byte as committed (47 of 48 root causes closed); a second run of both left
  every file byte for byte. The redaction scan of the records printed `files 65 hits 766`, 760 uuid and 6 ip,
  the same lines as before the correction (every line read). The same patterns by hand over the nine files the
  correction changed in agents_debate: no hit on a line it changed; what it found is on older lines (four
  register rows, NEW-233, NEW-330, NEW-332 and NEW-416, that name lane worktrees; one older line of the
  tracker's history; and the example addresses). agents_memory did not change, and its hand scan is empty. In
  agents_debate, `.venv/bin/python -m pytest -q tests/test_public_docs_privacy.py` (5 passed) and
  `.venv/bin/python scripts/scan_secrets.py` (clean); in agents_memory, the three doc test files of the
  records step (60 passed). Every commit-shaped token in the changed files is on a review branch but one, a
  turn's id on an older row. The tracker parses with the review venv's yaml module (version 2, 15 entries;
  only the final-review step's status and evidence, `main.next_evidence` and `updated_at` differ from the
  commit before), and the history's last line has the keys of the line before.

## Corrected after a second read

An independent reader read these records again, after `fdb0b4d`, and found two places, both Low (REVERIFY-1 and
REVERIFY-2); the scans found nothing. No data file of the findings changed, so the new-findings file was not
generated again. This entry was written again, with the paragraph under the gates, the check's entry and three
pointers between its sections corrected, and one sentence of the handoff's State block with them. The correction
was written on 2026-11-28 by the host's clock (2026-11-27 in UTC), in a fifth records commit on the same branch.

- **REVERIFY-1: a skip the gate never printed (the handoff's State block, and the paragraph under the two gates
  above).** Both said the agents_memory gate's e2e step skipped "one test needing psycopg2". Read again for the
  correction: the gate's own e2e log (the folder it names for its run, `gate_local.917fe882eb36`, in the
  temporary directory of the host that ran it) holds 32 lines marked SKIPPED. By their reason: 23 read "requires explicit
  disposable RAGFlow QA opt-in", 4 "requires explicit disposable RAGFlow QA DSN and opt-in", 4 "browser suite: set
  AM_UI_E2E=1 with the live stack up" (the four `tests/ui` modules) and 1 "A2A fleet keys unset or still CHANGEME
  placeholders" (`tests/test_real_a2a.py:72`). Twenty-three, four, four and one are the 32 of the summary line, and a
  search of the log for "psycopg" prints nothing. The records step cannot say where the words came from: none of
  its notes lists such a skip, and the reader's count of the summary the records were given has none. Both sentences
  read now: one test for the A2A fleet's keys unset, the four browser suites, and 27 disposable-RAGFlow QA
  opt-ins, four of them also naming the QA DSN.
- **REVERIFY-2: "four fix commits" in the check's entry (the one rewritten for REC-3 above).** The entry said four fix
  commits changed no test file, naming NEW-583, NEW-603, NEW-604 and NEW-657: NEW-603 and NEW-604 are both fixed by
  `4f5e5462`, so they are four rows and three commits. Read again: `git show --format= --name-only` on `2eb901c` lists
  README.md, README_zh.md and docs/api.md; on `4f5e5462` (agents_memory) agents_memory/memory/server_auth.py, two
  architecture pages, an issue file and docs/issues/README.md; on `ad932b8` web/src/pages/room/People.vue and
  web/src/testSupport/roomKit.ts. No test file among them. The entry says "the fix commits of four rows, three in
  all" now. The REC-3 bullet above counts rows and stands.
- **Found by the records step while applying REVERIFY-1: three pointers between sections that the corrections had left
  stale (no id from the reader).** The paragraph under the gates ended "what it ran itself is in the last section but
  one", written when the checks were the section before the last: the first correction added a section after the
  notes, so the pointer no longer reached them. The I-027 paragraph said the eight handlers are "named under REC-7 in
  the last section", and the notes said of the first correction "the last section says which": both were true until
  this section followed it. The three name their sections now ("Checks run while writing these records", and
  "Corrected after an independent reader read these records").
- **Checks run again for this correction** (on the tree of this commit): `python3 gen_new_findings.py` printed
  `691 findings 14 open 26 Critical/High`, and `python3 gen_register_plan.py` ran clean; neither changed a file of
  the review folder. The redaction scan of the records printed `files 65 hits 766`, 760 uuid and 6 ip, the same
  lines as before (every line read). The same patterns by hand over the four files this correction changed: no hit
  on a line it changed (one older line of the tracker's history names lane worktrees). In agents_debate,
  `.venv/bin/python -m pytest -q tests/test_public_docs_privacy.py` (5 passed) and
  `.venv/bin/python scripts/scan_secrets.py` (clean); in agents_memory, which did not change, the three doc test
  files of the records step (60 passed). Every commit-shaped token in the changed files is on a review branch.
  The recount of the fix rows prints the four rows and their three commits (`2eb901c`, `4f5e5462`, `ad932b8`).
  The tracker parses with the review venv's yaml module (version 2, 15 entries; only `updated_at` differs from
  the commit before), and the history's last line has the keys of the line before.


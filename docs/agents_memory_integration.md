# agents_memory Integration Guide

agents_debate (AD) uses [agents_memory](https://github.com/yalotein/agents_memory) (AM) for
accounts, teams and keys, and for memory shared across debates. AD reaches memory only through
AM's HTTP front door, `POST {AD_PLATFORM_URL}/am/v1/tools/{name}`, with the caller's own
credential (an `ams_` session or an `sk_am_` key). AD holds no memory database login, installs
no agents_memory package and imports none of its code. AM resolves who is calling, checks live
team membership, applies its limits and keeps its own audit trail.

Design: [12-security-and-memory-contract.md](plans/2026-11-21-three-layer-rescue/design/12-security-and-memory-contract.md), section 9.

## What exists today

- **The front door client**, `agents_debate/memory.py`. `MEMORY_CONTRACT` names the seven AM
  tools AD calls and every argument it may send: `list_investigations`, `search_memory`,
  `recall_investigation`, `start_investigation`, `record_finding`, `record_ruled_out`,
  `record_claim_provenance`. `GET /ad/v1/meta` lists them as `memory_tools`.
- **The version handshake.** Before its first call the client reads AM's tool catalogue
  (`GET /am/v1/tools`, with the caller's credential) and checks that every tool and argument
  exists, that `record_finding.status` allows `open` and `decided`, and that
  `record_claim_provenance.stance` allows `support` and `contradict`. The answer is cached for
  10 minutes. `agents-debate doctor` repeats it, past the cache, and shows a `memory` line.
- **Minimum agents_memory.** The commit that sends a still-open line as its summary alone, with
  why it is open as the `gap` code of its item (agents_memory `a9c1f205`) or later; and, for a
  source to reach the claim finding of its label (the table below), a platform that carries
  migration 0026 and matches by label first (`a04f545b`, which includes `2fa9f5fc`) or later. An
  older one matches a source to a claim by its text alone.
  `recall_investigation` must take `with_items`: against an agents_memory without the argument
  the handshake fails closed with `MEMORY_CONTRACT_MISMATCH` (`recall_investigation`,
  `with_items`, `missing_argument`) for every memory call: publish, recall at start and doctor's
  `memory` line. One that takes it but still glues its English note onto a still-open line sends
  no code that matches that line, so the debaters and the Memory tab get the line as it comes.
  Deploy agents_memory first, then agents_debate.
- **The workspace.** A team workspace (`team_<hex>`) is sent as `workspace_id`; a personal
  workspace sends none, so AM acts in the caller's own.

- **The identity fields agents_memory sends** (I-048 b, I-055). The identity capabilities pass
  AM's answers on as they came (`agents_debate/service/identity.py`), so these reach every face
  unchanged. `invites.list` (`GET /am/v1/teams/{team_id}/invites`) sends each invite's `email`, the
  invitee's address, and `invites.mine` (`GET /am/v1/invites`) sends `invited_by_email`, the
  inviter's, beside `invited_by`: both are read from the account row and are null when it has no
  address, and only an owner reads a team's list, as before. `keys.list` (`GET /am/v1/keys`) sends
  each key's `key_prefix` (its first characters: `sk_am_` and four of the secret, 10 at most),
  `key_last4` and `last_used_at` (ISO-8601): written when a key is minted or rotated, and stamped
  where a key is verified, at most once every five minutes for one key, so the request path sends
  no write for a key it has just tried. The three are null for a key minted before agents_memory
  kept them, and the last is until the key is used; neither part can rebuild a key. The web app
  names a pending invite by the email, says on the accept page who sent it, and lists each key by
  its masked value and when it was last used; when a field is null or absent it draws what it drew
  before (the account id, the role alone, no masked key, nothing of a last use). "never used" is
  said only of a key that has a shape and no date: a key minted before agents_memory kept shapes
  may have served for months before the upgrade, and an older agents_memory sends no date at all.

- **Recall at start** (`agents_debate/service/recall.py`). `debates start` asks AM, with the
  starting host's own credential and within 5 s in total, what earlier debates of the
  workspace settled or left open:
  1. Title match, the default: `list_investigations`; investigations with no finding and the
     debate's own id are dropped; one is kept when its title shares at least two tokens with
     the topic (Latin words of three letters or more that are not stop words, plus the
     overlapping character pairs of each Chinese run, without question pairs such as 是否 and
     应该); newest first, three at most.
  2. Semantic search replaces the title match only when `search_memory` answers with a
     `results` list and no warning (AM's guard drops `degraded`: a search with no index, RAGFlow
     down or the workspace's dataset not ready comes back with a `warnings` entry) and a hit in
     namespace `investigation` that step 1's rules keep. The search is waited for 1.5 s at most;
     past that its answer is not read and the title match stands on its own. The gate's platform
     has no index, so its tier-2 recall files show the title match; the step on a real index is
     `tests/service/test_recall_index_live.py`, opt-in on the owner's search stack
     (`AD_SEARCH_INDEX_LIVE=1`; `tests/README.md`; I-086).
  3. `recall_investigation` (`budget_chars` 1,000,000, enough for the whole investigation, as
     AM's Workbench asks; `narrative` false, so AM's model never words the three recalls inside
     the 5 s; and `with_items` true) for each; only its `decided` and `still_open` lines are
     used, each still-open line with the `gap` code of its item.

  Each line starts with a trust label in the debate's language, then the earlier debate's
  title and date, then the line as AM gave it, so the label publish writes (seat, stance, final
  state) stays. `agreed earlier` is only an agreed claim or a verdict on the decided axis;
  `conceded earlier` is a ruled-out claim; `not settled` is any other labelled line; a line with
  no label was written by another tool in the workspace and is `unlabelled`. Why a line is still
  open is a code, never words on the line: AM sends the line as its summary alone and
  `items.still_open` beside it, and the event's `gaps` holds `no_provenance` (no source recorded
  yet) or `weak_evidence` (only uncertain or contradicting sources) for that line, `null` for
  the others. AM packs the coded items first and these two lists last, under the one
  `budget_chars`: a budget too small for the whole investigation drops the lines before the
  items agents_debate never reads (under 8,000 a published debate of 16 or more items gave its
  follow-up few lines or none). So the budget asked holds any investigation, and agents_debate
  keeps the lines itself to 4,000 characters an investigation (design 12 section 9.8), counted
  as AM counts a line: the still-open lines first, then the decided lines; a line that does not
  fit is dropped whole and a shorter one after it is kept. An empty axis comes back from AM as
  an English placeholder sentence ("Nothing settled yet."); it is no finding and is not shown.
  The lines are untrusted text: the runner puts them inside the fence of the opening instruction
  only, under the header "Unverified claims from earlier debates", and ends a line with a gap
  with its code's sentence in the debate's language (`(no provenance recorded yet)` or `(only
  uncertain/contradicting evidence)` in English, `（尚未记录来源）` or `（仅有不确定或相反的来源）`
  in Chinese), as it words the header and the labels; the rest of the prompt frame is English.
  The web app's Memory tab never prints that sentence: it words the code in the reader's
  language. An `a2a` seat gets the lines only when the
  debate's `config.memory.share_with_remote` is `true` (default `false`); starting such a
  debate with an `a2a` seat writes one `memory.share_with_remote_enabled` audit row. The
  `memory.recalled` event, written before `debate.queued`, stores `status` (`ok`, `none` or
  `failed` with `reason`), `method` (`title` or `semantic`), `investigations`, the `lines` as AM
  gave them, `gaps` and `shared_with_remote`; the result's `memory.recalled` lists the
  investigations and `memory.shared_with_remote` repeats the flag. A failure (AM down, a
  contract mismatch, a refusal) starts the debate without recall. A debate never recalls
  itself.

- **Publish** (`agents_debate/service/publish.py`; capability `memory.publish`). A host of an
  ended debate publishes it with their own credential: `agents-debate memory publish ID`, the
  MCP tool `debate_publish_memory`, or `POST .../debates/{id}/memory-publication`.
  `agents-debate run` publishes at the end unless `--no-publish`. Nothing publishes on its own:
  no process holds a stored memory credential, and the runner never gets one (it reads recalled
  lines from the `memory.recalled` event). The record (Debate Record v1) is one investigation
  per debate (id = debate id, title = topic) and one call per item of the result document, in
  the claim ledger's final state:

  | Result item | Tool | Status or stance | Summary |
  |---|---|---|---|
  | agreed claim | `record_finding` | `decided` | `[A1 agreed] Lin (support): <claim>` |
  | contested or unanswered claim | `record_finding` | `open` | `[A2 contested] ...`, `[B4 unanswered] ...` |
  | open claim another seat examined (replied to, with no standing rebut) | `record_finding` | `open` | `[C1 open] Hana (neutral): <claim>`; written with the `contested` group |
  | conceded claim | `record_ruled_out` | | `[B1] Omar (oppose): <claim>`, reason `conceded by Omar in round 3 after Lin: <rebuttal>` |
  | unanswered question | `record_finding` | `open` | `[Q1 unanswered question] Omar: <question>` |
  | blind spot | `record_finding` | `open` | `[blind spot: unexamined_claim] <text>` |
  | source of a written claim | `record_claim_provenance` | `support` or `contradict` | the bare claim text, the URL and title |
  | verdict, only when the judge's synthesis is `decided` | `record_finding` | `decided` | `[verdict, judge seat] <recommendation>` |

  `detail` (and a source's `source_metadata`) holds `schema: "debate/1"`, the debate id, the
  label, the seat's name and stance, the round, the final state and who replied how. AM gives
  each source to the claim finding of its label, read from the finding's `detail` and from the
  source's `source_metadata`: a blind spot repeats the words, or the whole text, of the claim it
  names, so on the texts alone the source could go to it
  (`tests/contract/test_memory_front_door.py`, its step 11). A claim
  still open that no other seat ever replied to is not written (its `unexamined_claim` blind
  spot is); nor are whole speeches, a template
  verdict, recalled lines or sources of a conceded claim. `include` picks the groups (`agreed`,
  `contested`, `unanswered`, `conceded`, `open_questions`, `blind_spots`, `evidence`, `verdict`;
  all by default). **Text a person wrote stays out of shared memory unless the host adds
  `human_text`:** a `human` seat's claims and questions, the room's questions and flags, the
  blind spots that repeat them, a rebuttal of theirs quoted in a concession (the person is
  named, not quoted), sources only they cited, and, in a debate with a human seat, the verdict and the
  judge's own blind spots, which may quote them.

  The reason of a concession is written in the debate's language when the debate is published (the
  server catalogue's `publish.reason.*`). In English: `conceded by Omar in round 3 after Lin:
  <rebuttal>`. In Chinese: `Omar 在第 3 轮因 Lin 的反驳让步：<rebuttal>`. Without a cause the line
  ends after the round (`conceded by Omar in round 3`, `Omar 在第 3 轮让步`). The room shows a
  recalled line's reason as it was stored.

  Each call carries a fixed idempotency key (`ad:<debate id>:claim:A1`, ...), and the result is
  written once when the debate ends, so a retry sends the same content and AM stores nothing
  twice. The first host to publish owns it; another host gets `CONFLICT` naming the publisher
  until it is done. The first attempt also fixes `include` (`human_text` adds to the groups
  named and is a `VALIDATION_ERROR` alone); a retry naming other groups gets `CONFLICT` with
  `details.include`. A failed attempt saves how many calls AM acknowledged and the next one
  resumes after them, so AM's per-credential limit (50 requests a minute by default) only slows
  a long record down: `RATE_LIMITED` comes back with `retry_after`, `done` and `calls`, and
  `agents-debate run` waits it out up to five times. When every call is done the `memory.published` event and an audit row are
  written and the result's `memory.published` shows the publication (who, when, what was
  included, counts); later calls return it and write nothing.

- **Follow-ups** (rulings B7, B8). `debates create --from-debate-id ID` (`from_debate_id`)
  records an ended debate of the workspace as the new debate's parent. Only a host of that debate,
  its creator or a workspace owner, may start one (ruling F86): any other member is refused with
  `HOST_REQUIRED` on every face, as for `memory.publish`. Its start recalls the
  parent first, whatever its title, as one of the three investigations, so a follow-up sees what
  its parent published (named by the parent's own topic and end date; a parent that was never
  published is skipped and the other matches stand). The parent's open claims and questions are
  the `memory.recalled` event's `carried` items, and the result document repeats them as
  `carried[]`: exactly the open claims and questions its publication wrote, rebuilt from its
  stored result and `include`, since AM's `still_open` leaves out an open finding with a
  supporting source and reads what it fetches; none when the parent was not published. Each carried item also holds `own_state`: how the follow-up's own claim or
  question of the same words ended (a ledger state, or `not_examined` when the follow-up's ledger
  holds none) and `own_label`, the label this debate gave it. Labels are the hub's, per debate,
  so an item is matched by its words, never by its label: the follow-up's item of the carried
  label is another statement. Both are computed when the result is built; a result stored without
  them has them read from the ledger on each read. What
  to carry into the new brief is the client's choice. In the web app the
  host's follow-up dialog lists the parent's open questions, open and attacked claims and
  unanswered attacks, and writes the ticked ones into the new debate's brief, each under its
  heading, quoted on one line and without the parent's label (the hub counts labels per debate);
  the follow-up is made with `from_debate_id`, so its start
  still recalls the parent through memory. A follow-up's report shows one line for the debate it
  continues and each carried item's state in the parent, and its result document holds each
  carried item's own state; the publish dialog is built. The report's Lineage tab shows the line
  of debates (each row of `debates.list` says its verdict, its claims by final state and the
  labels it carried) and, for a follow-up, each carried item with its state in the parent and in
  the follow-up, with a link to where it was settled. The workspace memory page
  (`/w/:ws/memory`) lists every debate of the workspace from `debates.list`, read whole: each
  row says how many earlier investigations were recalled into the debate (`recalled`) and what
  was published from it (`published`), or that it is not in memory yet, with a link to its
  Memory tab. Its chips (All, Published, Not published: the ended debates that are not in
  memory yet) count every debate and list what the chosen one names, its topic search narrows
  the rows, and the host of a debate publishes one that is waiting and has a result from its
  row, through the report's publish dialog and `memory.publish` (design 33 section 7.9). A
  debate that failed has no result, so its row has no action and says that no report was
  written, as its report does; the list says it by the debate's status, and no result is read
  per row.

## Errors

| Situation | Code |
|---|---|
| AM does not answer, or answers without its error envelope | `MEMORY_UNAVAILABLE` |
| AM's catalogue lacks a tool, an argument or an allowed value AD needs | `MEMORY_CONTRACT_MISMATCH`, with `details.tool`, `details.argument` and `details.reason` |
| AM refuses the call (not a member, a conflicting idempotency key, ...) | AM's own code, status and both texts, passed on unchanged (`WORKSPACE_NOT_AVAILABLE`, `CONFLICT`, ...) |

## Setup

Nothing beyond the debate API's own setting: `AD_PLATFORM_URL` names the AM platform (see
[usage/secrets.md](usage/secrets.md)). A person signs in through AD (`agents-debate auth login`)
or sets `AGENTS_MEMORY_API_KEY` for the CLI; that credential is the one memory sees.

Check it:

```bash
agents-debate doctor      # the "memory" line is ok when the handshake passes
```

Both repos pin this contract with one test on real services,
[`tests/contract/test_memory_front_door.py`](../tests/contract/test_memory_front_door.py): the
handshake, a publish read back by another member (also in the Workbench), a repeat that writes
nothing, a second host and a non-member refused, each still-open line's `gap` code beside the
line, recall of a related Chinese topic by title, and a personal workspace. This repo's `scripts/gate_local.sh --tier 2` runs it; agents_memory's
`scripts/gate_local.sh` runs it too (step `ad-contract`, through `scripts/gate_contract.sh`).

## What was removed

The direct database path (`agents_debate/utils/memory.py`, `AGENTS_MEMORY_DSN`, the `memory`
extra, `MemoryConfig` and `DebateConfig.memory`) is gone. It held a database login that could
name any personal workspace, wrote speech fragments as findings during the debate, and needed
agents_memory's Python package importable in AD's environment. The Streamlit GUI, with its
memory recall panel and memory scope binding, was removed in plan row 6.5.

## Rows written by the removed direct path

The removed direct path wrote under tenant `agents_debate`, user `debate_system` (and, from the removed Streamlit GUI, tenant `agents_debate`, user `web_<hmac>`). agents_debate never reads or writes them again. They stay in agents_memory's database untouched and unseen. The owner decides once, over the owner database connection, and records the decision in the issue register:

- **Move** them into the new personal scopes, once, as the database owner. This updates every `agents_memory` table that has both `tenant` and `user_id` (checked against a throwaway agents_memory 0.3 database):

  ```sql
  BEGIN;
  DO $$ DECLARE t text; BEGIN
    FOR t IN SELECT c.table_name FROM information_schema.columns c
             JOIN information_schema.tables tb ON tb.table_schema = c.table_schema
              AND tb.table_name = c.table_name AND tb.table_type = 'BASE TABLE'
             WHERE c.table_schema = 'agents_memory' AND c.column_name = 'user_id'
               AND EXISTS (SELECT 1 FROM information_schema.columns c2
                           WHERE c2.table_schema = 'agents_memory'
                             AND c2.table_name = c.table_name AND c2.column_name = 'tenant')
    LOOP
      -- CLI rows: (agents_debate, debate_system) -> (agents_debate, agents_debate)
      EXECUTE format('UPDATE agents_memory.%I SET user_id = tenant
                      WHERE tenant = ''agents_debate'' AND user_id = ''debate_system''', t);
      -- old GUI rows: (agents_debate, web_<hmac>) -> (web_<hmac>, web_<hmac>)
      EXECUTE format('UPDATE agents_memory.%I SET tenant = user_id
                      WHERE tenant = ''agents_debate'' AND user_id LIKE ''web\_%%''', t);
    END LOOP;
  END $$;
  COMMIT;
  ```

- or **drop** them: leave them where they are (nothing reads them), or delete them with agents_memory's own retention tools.

Until the owner decides, they are left alone.

## Where the data goes

AM keeps it in its own Postgres schema `agents_memory` (append-only `investigation_events` plus
projections). Read it through the agents_memory Workbench, its MCP server or the `am` CLI.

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
  10 minutes. `agents-debate doctor` repeats it and shows a `memory` line.
- **The workspace.** A team workspace (`team_<hex>`) is sent as `workspace_id`; a personal
  workspace sends none, so AM acts in the caller's own.

- **Recall at start** (`agents_debate/service/recall.py`). `debates start` asks AM, with the
  starting host's own credential and within 5 s in total, what earlier debates of the
  workspace settled or left open:
  1. Title match, the default: `list_investigations`; investigations with no finding and the
     debate's own id are dropped; one is kept when its title shares at least two tokens with
     the topic (Latin words of three letters or more that are not stop words, plus the
     overlapping character pairs of each Chinese run, without question pairs such as 是否 and
     应该); newest first, three at most.
  2. Semantic search replaces the title match only when `search_memory` answers
     `degraded: false` with a hit in namespace `investigation` that step 1's rules keep.
  3. `recall_investigation` (`budget_chars` 4,000) for each; only its `decided` and
     `still_open` lines are used.

  Each line starts with a trust label in the debate's language, then the earlier debate's
  title and date, then the line as AM gave it, so the label publish writes (seat, stance, final
  state) stays. `agreed earlier` is only an agreed claim or a verdict on the decided axis;
  `conceded earlier` is a ruled-out claim; `not settled` is any other labelled line; a line with
  no label was written by another tool in the workspace and is `unlabelled`. The lines are
  untrusted text: the runner puts them inside the fence of the opening instruction only, under
  the header "Unverified claims from earlier debates". An `a2a` seat gets them only when the
  debate's `config.memory.share_with_remote` is `true` (default `false`); starting such a
  debate with an `a2a` seat writes one `memory.share_with_remote_enabled` audit row. The
  `memory.recalled` event, written before `debate.queued`, stores `status` (`ok`, `none` or
  `failed` with `reason`), `method` (`title` or `semantic`), `investigations`, the exact
  `lines` shown and `shared_with_remote`; the result's `memory.recalled` lists the
  investigations and `memory.shared_with_remote` repeats the flag. A failure (AM down, a
  contract mismatch, a refusal) starts the debate without recall. A debate never recalls
  itself.

Not yet wired: publishing a finished debate (one investigation per debate, written by a host
with the host's own credential); until then the result's `memory.published` stays `null`. A
follow-up debate (`from_debate_id`, ruling B7) and the web screens for both come later. No
process holds a stored memory credential, and the runner never gets one: it reads the lines
from the `memory.recalled` event.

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

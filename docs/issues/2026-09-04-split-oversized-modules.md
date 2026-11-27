# 2026-09-04 · Modules exceed the 500-line rule (five as of 2026-10-04)

Status: closed 2026-11-27 · Priority: P3 · Owner: unassigned
Source: [review M-05](../review/2026-09-04-multi-role-repo-review/01-findings-register.md#medium)
· Plan: [M6](../plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review.md)

## Problem

Updated 2026-10-05 (re-review M-F): three more files passed the limit while
this was deferred. The full list, worst first:

| File | Lines | Mixed responsibilities |
|---|---:|---|
| `gui/app.py` | ~1520 | two inline i18n dictionaries, session bootstrap, a threaded runner, five page functions, message rendering, CSS and JS injection |
| `agents_debate/core/state.py` | ~582 | two state systems plus all citation parsing and formatting |
| `agents_debate/providers/feishu_longpoll_client.py` | ~581 | HTTP transport + pagination, dedup, message classification, interrupt routing — split first: pure logic, testable |
| `agents_debate/nodes/moderator_node.py` | ~569 | routing, stage/round accounting, termination checks, flow-LLM structured calls |
| `agents_debate/utils/memory.py` | ~510 | client factory, repo wiring, record/recall API |

The project rule is 500 lines per file.

## Why this was deferred rather than done in M6

There is no test that exercises the Streamlit UI. Splitting a 1500-line
Streamlit module without one means a silent regression (a lost
`st.session_state` key, a page that no longer registers) would ship
unnoticed, and the surrounding milestones had just made the product work.
Refactoring for its own sake is not worth that risk today; the other M6 items
changed behaviour that was measurably wrong.

## Target structure

```
gui/
  app.py            entry point: page registration and the sidebar only
  i18n.py           the two LANGUAGES dicts and get_text()
  runtime.py        DebateRunner, the cache_resource store, start/stop/sync
  pages/
    home.py  configure.py  live.py  result.py  feishu.py
  components.py     render_message, render_speaker_indicator, chrome injection
```

`core/state.py` splits by moving the citation helpers (roughly its second
half: `extract_resources_from_text`, `parse_resource_block`,
`format_resource_citation`, `validate_url`, `validate_doi`) into
`agents_debate/utils/resources.py`, re-exported from `core.state` for one
release so imports keep working.

## Do this first

Add a smoke test that imports `gui.app` with Streamlit in headless mode and
asserts the five pages register, then split with that test green. Without it
the split is unverifiable.

## Done when

No file exceeds 500 lines, the smoke test passes, and a manual pass through
Home, Configure, Live, Result and Feishu shows no change.

## Related

- [Docker issue](2026-09-04-docker-image-cannot-run-debates.md)
- [Durable checkpoint issue](2026-09-04-durable-checkpoint-store.md)
- [[apps/agents_debate/docs/changelogs/2026-09-04-hardening-m5-m6|harden-and-fix M5-M6 changelog]]
- [[apps/agents_debate/docs/plans/2026-09-04-harden-and-fix-from-review/2026-09-04-harden-and-fix-from-review|harden-and-fix-from-review plan]]

## Closed

The [board](README.md) moved I-014 to Closed on 2026-11-27, when the final review's records re-tested it item by item: every file it named is deleted or under the 500-line rule on the final tree, and `tests/test_file_sizes.py` fails on any own source file over 500 lines.

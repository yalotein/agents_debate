# 2026-10-12 · Docs cross-links and orphan READMEs wired into the indexes

## What changed

Part of the parent repository's docs unification pass (agents_home plan
`2026-10-12-docs-marksman-unification`; follows
[2026-10-12-v0.1-recall-claims](2026-10-12-v0.1-recall-claims.md) from the
same day). The parent's new docs gate listed this repository's
informational gaps; this change closes them:

- Root `README.md` gains a repository-map line linking the previously
  unindexed READMEs: `FEISHU_PERMISSIONS.md`, `LONGPOLL_STATUS.md`,
  `agents_debate/`, `gui/`, `scripts/`, `tests/`, `.claude/`, `.github/`.
- 40 record documents (changelogs, issues, learning, plans) append a
  `Related:` line with Marksman wiki-links (`[[apps/agents_debate/...|label]]`,
  parent-root-relative) to their sibling records — the same convention the
  parent repository now uses.

## Why

No document should be an orphan (zero inbound links), and cross-record
navigation should work from any Marksman-capable editor.

## Evidence

Parent gate `python3 scripts/check_doc_links.py --marksman` reports 0
broken links, 0 missing READMEs, 0 orphan documents for this repository.

# Reviews

Code and repository reviews, one dated folder per review. Each folder has a
`README.md` index plus one file per aspect. Single-file reports predate this layout.

| Date | Review | Scope | Verdict |
|---|---|---|---|
| 2026-11-21 | [Three-layer review](2026-11-21-three-layer-review/README.md) | agents_debate PR #2 @ `f6d2a8d` and agents_memory `main` @ `5677bdf`, against the purpose statement; 17 roles, a skeptic per role, three critics, both services run locally | 4.85 / 10 (critic-adjusted 4.5); 48 root causes: 3 Critical, 22 High; the memory layer is sound, the discussion layer yields a transcript and not a vetted result, the information exchange layer does not exist |
| 2026-10-04 | [Multi-role re-review](2026-10-04-multi-role-repo-review/README.md) | Whole tree on `main` @ `2fa5079`; same 10-seat schema, re-checks the 2026-09-04 fixes, adversarial verification, reproduction | 5.85 / 10 (critic-adjusted 5.45); 2 Critical, 16 High; September code fixes hold, the perimeter broke (CI red since 2026-09-26, no tag, private repo, floor mismatch) |
| 2026-09-04 | [Multi-role repository review](2026-09-04-multi-role-repo-review/README.md) | Whole tree on `final-version` @ `995ce76`; 5 roles × 5 dimension specialists, adversarial verification, reproduction | 4.4 / 10; 8 Critical, 26 High; live GUI path is real, everything around it needs ~2 days |
| 2026-09-01 | [Code quality report](code_quality_report_20260901.md) | ruff + black pass over `agents_debate/` and `gui/` | 6 NameError bugs fixed; style findings deferred |

## Conventions

- Folder name: `YYYY-MM-DD-<short-kebab-name>/`
- `README.md` inside the folder is the index: bottom line, score table, methodology, reading order.
- Numbered aspect files: `00-` summary, `01-` register, `1x-` role reviews, `2x-` dimension reviews, `3x-` meta, `4x-` plans.
- Every finding cites `file:line`. Claims that failed verification are listed, not deleted.
- Secrets found during review are redacted in the report and named by location only.

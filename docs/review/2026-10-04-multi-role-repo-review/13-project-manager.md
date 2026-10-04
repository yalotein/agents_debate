# 13 · Project Manager

**Score: 5.5** (September: 3.5) · Findings PM-01…PM-10 · Skeptic verdicts: PM-01 CONFIRMED (Critical); PM-02 CONFIRMED (Critical); PM-03, PM-05, PM-06 CONFIRMED (High).

## Strong execution against weak release operations

The last time this seat reviewed the repository (2026-09-04) it scored 3.5 and demanded five things: push to main, tag v0.1.0, one license, ownership metadata, and CI. One month later the picture is genuinely different at the engineering layer and genuinely unfinished at the release layer. The team built the machine that ships software — tests, CI with a wheel-import job, a secret scanner, a unified MPL-2.0, Yalotein authorship — and then did not press the button the machine exists to press: there is still no tag, no GitHub release, and a README whose first instruction cannot be executed by its intended reader. This review therefore grades strong execution against weak release operations.

## What actually shipped

Verify against `git log --oneline -15` and the working tree. M1 through M6 of the hardening plan are closed with commits (`597a07b` through `5cb3ac3`), and the log after that shows a coherent 3.13 enablement wave — psycopg2 pinned for 3.13, the install guide's floor raised, an `environment.yml` added. The `fix/harden-from-review-2026-09-04` branch landed and `main` was pushed on 2026-09-26 and is now the default branch with the full 207-file tree. pytest is green locally (62 passed, 1 skipped). The license is MPL-2.0 in LICENSE, README, README_zh, pyproject and CONTRIBUTING, with authors and URLs at Yalotein. CI exists at `.github/workflows/ci.yml` in three jobs — test, wheel, secrets — and the wheel job is the best kind: a comment records *why* ("A built wheel once shipped five top-level modules and could not be imported", ci.yml:44-46) and the job then builds, installs into a throwaway venv, and imports four subpackages plus the public config objects.

But CI on main is **red right now** — the last five runs failed (2026-09-26 onward), the wheel job at pip's Requires-Python refusal and the lint step at 418 ruff errors (reproduced by the lead). Nobody recorded that anywhere in the docs.

## The three findings that decide the score

First, the release record. CHANGELOG's `## [0.1.0] - 2026-09-01` (CHANGELOG.md:7) — labeled "First tagged release" — and the release notes' `**Tag**: v0.1.0` (release_notes_v0.1.0.md:4) both assert a tag that does not exist anywhere — not locally, not on the remote (verified: `git tag -l` empty, `gh repo view` latestRelease null). The project's own SemVer pledge (CHANGELOG:5) is currently a false statement, and the roadmap's v1.0 "packaged releases" builds on a version that cannot be pinned. One git command fixes it.

Second, distribution. README:112 tells a stranger to `git clone https://github.com/yalotein/agents_debate.git` and closes by asking for a ⭐ (line 249); the repo is private. Either the launch decision has silently slipped or the README's audience silently changed — the repo cannot carry both. Every other doc inherits the ambiguity: the issues link, the agents_memory cross-link, even CONTRIBUTING's assumption of outside PRs.

Third, tracker truth. The board's own rule (docs/issues/README.md:3-4) requires closure with the fixing commit; instead I-017 and I-002 still describe a merge and a push that finished eight days before this review. HANDOFF.md:13 still says main "is still empty (two files)" under a September 4 header, and the plans board row repeats the done steps. A pickup brief that contradicts `git log` is worse than none — the next session either redoes the work or branches off the stale claim.

## The quieter rot: inconsistent floors

pyproject demands >=3.13; README's badge and prereqs say 3.11+ (README.md:8, :105); CONTRIBUTING.md:10 repeats 3.11; both CI python-version values are "3.11" (ci.yml:17, :43); the Dockerfile base line sits below both candidate floors; `docs/installation.md:7` says 3.13 while `:81` says any 3.11+. The only floor that can fail a user (pip's) is the only one CI never runs. Black and mypy target 3.11 inside a 3.13 project. One pass, one evening — and until it lands, "green CI" would still certify an environment the package refuses to install on.

## Doc-level contradictions

CHANGELOG 0.1.0 lists "Docker deployment" as Added while README says Docker is not supported (CHANGELOG.md:22 vs README.md:179). CHANGELOG.md:32 claims "Cross-debate memory recall is available via the API/CLI" — `cli.py` contains no memory code (critic finding CRIT-01). LONGPOLL_STATUS.md references scripts that are not in root `examples/` (lines 17, 19) and doubles the path in its verify command (line 43). A Feishu operator is the user least able to debug a wrong path.

## Process observations

CONTRIBUTING has no branch/PR model at all — "Before you push" implies direct pushes — while the project's real process is branch-and-review; and its conda env name is one HANDOFF says is dead. The issue board's deferral discipline, by contrast, is genuinely good: every deferred item carries a written reason and a target. The roadmap is honest at the milestone level (v0.2/v1.0 correctly unchecked); its only lie is inheriting the missing tag.

## What I would tell the stakeholder

The team converted 60+ review findings into seven milestones and closed six — that is real, evidenced, and creditable. The remaining gap is not engineering: it is one git tag, one visibility decision, one CI repair, and three doc tables. I score 5.5, up from 3.5, and would move to 7-8 the day the tag exists, CI is green on the declared floor, the repo's visibility matches its README, and the boards stop contradicting the log.

## What this role would do first

Tag `2fa5079` (or the post-wave-1 commit) as v0.1.0 and push the tag plus the GitHub release, decide public-vs-private and make the README's clone instructions match that decision, then close the stale I-017 and I-002 rows. The release gate in one sentence: *a stranger can clone from main at a tagged commit, install on the documented Python, and watch CI green on that exact path.*

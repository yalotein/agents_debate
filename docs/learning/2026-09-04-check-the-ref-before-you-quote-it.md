# 2026-09-04 · "Ahead by 10" is meaningless against a ref you never fetched

## What happened

Asked whether the session's work had been pushed, I answered from
`git status -sb`: ten commits ahead of `origin/final-version`. True as stated,
but I had never run `git fetch` in that clone. `origin/final-version` was a
local cache of whatever the remote looked like when the repo was cloned. The
number was real; what it measured was not.

Fetching first would have cost one second. In this case the remote had not
moved and the answer survived, but that was luck, not method. Had a teammate
pushed, "ten ahead" would have been wrong, and the fast-forward claim I made
in the same breath would have been wrong in a way that mattered.

## The second thing the same check missed

Fast-forward-ness is not the same question as safety. `git merge-base
--is-ancestor` said the push was clean, and it was: nothing of anyone else's
would be dropped. What it cannot see is that `git log origin/<branch> -8
--name-only` listed `README.md`, `README_zh.md` and `gui/app.py` — three files
a teammate had rewritten the previous day, and three files this work also
rewrote. A safe push and a considerate push are different tests.

## How to apply

Before quoting any position relative to a remote, fetch. Before pushing to a
branch someone else works on, run both checks:

```sh
git fetch origin <branch>
git merge-base --is-ancestor origin/<branch> HEAD   # will anything be lost?
comm -12 \
  <(git diff --name-only origin/<branch>..HEAD | sort -u) \
  <(git log origin/<branch> -8 --name-only --format="" | sort -u | grep -v '^$')
```

The first answers whether the push is destructive. The second answers whether
it is rude. Overlap in files someone is actively editing is the argument for a
branch and a pull request, even when the push would be perfectly safe.

## Related

- [A docs-truth pass is a bug hunt](2026-09-04-docs-truth-pass-finds-code-bugs.md)
- [A scanner that carries the secret](2026-09-04-a-scanner-that-carries-the-secret.md)

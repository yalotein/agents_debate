# 2026-09-26 psycopg2 on Python 3.13

## What changed

`requirements.txt` pins `psycopg2-binary==2.9.11`.

## Why

`2.9.9` publishes no Python 3.13 wheel. On 3.13, pip builds it from source and
the compile fails against the current Python headers. `2.9.11` has macOS arm64
and Linux x86_64 wheels for 3.13, and it matches the floor RAGFlow already
allows.

## Verification

`pip install -r requirements.txt -e .` in the macOS `agents-debate` conda env
finished on Python 3.13.15. `import agents_debate` and `import psycopg2`
succeeded. `psycopg2.__version__` is `2.9.11`.

Related: [[apps/agents_debate/docs/changelogs/2026-09-26-python-3.13|Python 3.13 changelog]], [[apps/agents_debate/docs/changelogs/2026-09-26-install-python-313|install guide Python 3.13 changelog]]

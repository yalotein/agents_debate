# 2026-09-26 install guide requires Python 3.13

## What changed

`docs/installation.md` requires Python 3.13 and points at `environment.yml`
for the `agents_home` checkout.

## Why

The app pin `psycopg2-binary==2.9.11` is the release that publishes a
Python 3.13 wheel. A 3.11 virtualenv cannot install the current
`requirements.txt`.

## Verification

The requirements line is `psycopg2-binary==2.9.11`, and `environment.yml`
requests `python=3.13`.

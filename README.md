# CRRT-paper
Working repo for CRRT paper

## Checks

`.github/workflows/checks.yml` runs on every push: `ruff check`, the test
suite (`uv sync --locked`, so a stale `uv.lock` fails), and
`scripts/check_repo.py`, which fails on a tracked data file, a notebook with
outputs, or assistant attribution in a file or commit message. On a pull
request, `pr-text.yml` checks the title and body for attribution. main
requires all three (`hygiene`, `tests`, `pr-text`) to pass before a merge.

The same checks run locally before each commit once hooks are enabled:

    git config core.hooksPath .githooks

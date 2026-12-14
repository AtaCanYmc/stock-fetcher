---
name: stock-fetcher-dev-and-release
description: >-
  Runbook for developing, testing, linting, and verifying changes in the
  stock-fetcher repository: make check, stdlib unittest, offline VCR cassettes,
  pre-commit/Ruff 0.17.7 alignment, security invariants, Bruno collection runs,
  and Release Please rules. Use when contributing to or auditing this repo.
---

# stock-fetcher Development & Verification Runbook

## Environment Setup

```bash
make install-dev
```

Installs `.[dev,all]` and the `pre-commit` hook into `.venv`.

## Required Verification Gates

Run before every commit or PR:

```bash
make check
.venv/bin/pre-commit run -a
```

`make check` runs in order:
1. `ruff check .` (uses `src = ["src"]` and `known-first-party = ["stock_fetcher"]` in `pyproject.toml`, aligned with `.pre-commit-config.yaml` `v0.17.7`).
2. `ruff format --check .`
3. `PYTHONPATH=src python3 -m unittest discover -s tests -v` (stdlib `unittest`, not pytest).
4. `make validate-links` (verifies every relative link in all `**/*.md` files).

## Focused Test Commands

```bash
# Single test file
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -p "test_security.py" -v

# Single test method by substring
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -p "test_cache.py" -k test_cache_key_generation

# MCP v2 stdio smoke test
PYTHONPATH=src .venv/bin/python tests/mcp_stdio_smoke.py

# Bruno keyless collection check
(cd bruno && bru run wikimedia --env Default && bru run "openverse/Search Images (Public).bru" --env Default)
```

## Non-Negotiable Repository Rules

- **VCR cassettes**: `tests/test_e2e_vcr.py` uses `record_mode="none"`. Never re-record cassettes or require live network access in unit tests.
- **Security invariants**: Keep `tests/test_security.py` and `tests/test_downloads.py` green; never use URL substring checks for host validation (triggers CodeQL `py/incomplete-url-substring-sanitization`).
- **Release Please**: Use Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `chore:`). Never hand-edit version numbers in `pyproject.toml`, `src/stock_fetcher/__init__.py`, `site/index.html`, or `CHANGELOG.md`.
- **Docs hygiene**: Keep `make validate-links` green and avoid em-dashes or buzzword filler in `README.md`.

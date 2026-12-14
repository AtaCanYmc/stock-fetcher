# Contributing to stock-fetcher

This document details guidelines for submitting code changes, reporting defects, and proposing features for `stock-fetcher`.

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Development Setup](#development-setup)
- [Branching Strategy](#branching-strategy)
- [Commit Message Specification](#commit-message-specification)
- [Verification Commands](#verification-commands)
- [Pull Request Checklist](#pull-request-checklist)

---

## Code of Conduct

Maintain professional, technical communication in all issues, pull requests, and review discussions.

---

## Development Setup

Requirements:
- Python 3.10 or higher.
- `git`.

CI tests Python 3.10, 3.11, and 3.12. On each version it installs the built wheel in separate environments and checks the base SDK, the CLI with `[cli]` and `[all]`, and MCP stdio with `[mcp]` and `[all]`.

Clone the repository and install all development dependencies:

```bash
git clone https://github.com/AtaCanYmc/stock-fetcher.git
cd stock-fetcher
make install-dev
make check
```

The Makefile uses your active virtual environment or creates `.venv` in the checkout. Make targets such as `make check` use that environment automatically. Run `source .venv/bin/activate` to use its tools directly from your shell.

### Documentation site

GitHub Pages serves the checked-in `site/` directory. Edit reference content in `docs/`, then run `.venv/bin/python scripts/render_site_docs.py` after `make install-dev` and commit the refreshed HTML. Edit `site/index.html` directly for the homepage. To preview both, run `python -m http.server 8000 --directory site` and open [localhost:8000](http://localhost:8000/).

---

## Branching Strategy

Create topical branches off the latest `main` branch using standard prefixes:

- `feat/`: New capability or provider client.
- `fix/`: Defect remediation or bug fix.
- `docs/`: Documentation additions or clarifications.
- `refactor/`: Code reorganization without behavioral modifications.
- `chore/`: CI, dependencies, or tooling maintenance.

Example:

```bash
git checkout -b feat/wikimedia-provider
```

---

## Commit Message Specification

All commit messages must adhere to the [Conventional Commits](https://www.conventionalcommits.org/) specification:

```text
<type>(<scope>): <short description>

[optional body]

[optional footer(s)]
```

### Allowed Types

- `feat`: A new feature or provider implementation.
- `fix`: A bug fix.
- `docs`: Documentation changes only.
- `style`: Changes that do not affect the meaning of the code.
- `refactor`: A code change that neither fixes a bug nor adds a feature.
- `perf`: A code change that improves performance.
- `test`: Adding missing tests or correcting existing tests.
- `chore`: Changes to build processes, auxiliary tools, or libraries.

Example:

```text
feat(clients): add Flickr scrapper response parser validation
```

---

## Verification Commands

Execute all linting, formatting, and link verifications prior to pushing commits. You can run all checks via `make`:

```bash
make check
```

Or execute individual steps:

```bash
# 1. Run Ruff linter
make lint

# 2. Run Ruff format check
make format-check

# 3. Run full unit and integration test suite
make test

# 4. Verify internal markdown links
make validate-links

# 5. Verify distribution build
make build
```

---

## Pull Request Checklist

Before opening a pull request, verify that:

- Commits follow the Conventional Commits specification.
- Local verification commands pass with zero warnings or errors.
- Any new public classes or methods include descriptive docstrings and type annotations.
- Documentation in `README.md` or `docs/` is updated if CLI flags or MCP schemas changed.
- No temporary files, `.env` files, or extraneous dependencies are committed.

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
- [Release Verification](#release-verification)

---

## Code of Conduct

Maintain professional, technical communication in all issues, pull requests, and review discussions.

---

## Development Setup

Requirements:
- Python 3.10 or higher.
- `git`.

CI tests Python 3.10, 3.11, and 3.12. On each version it installs the built wheel in separate environments and checks the base SDK, the CLI with `[cli]` and `[all]`, and MCP stdio with `[mcp]` and `[all]`. It also checks a base sdist install and runs the offline test suite against the installed `[all]` wheel from outside the checkout.

Clone the repository and install all development dependencies:

```bash
git clone https://github.com/AtaCanYmc/stock-fetcher.git
cd stock-fetcher
make install-dev
make check
```

The Makefile uses your active virtual environment or creates `.venv` in the checkout. Make targets such as `make check` use that environment automatically. Run `source .venv/bin/activate` to use its tools directly from your shell.

### Documentation site

GitHub Pages serves the checked-in `site/` directory. Edit reference content in `docs/`, then run `.venv/bin/python scripts/render_site_docs.py` after `make install-dev` and commit the refreshed HTML. Edit `site/index.html` directly for the homepage. The social preview is a 1280x640 screenshot of `assets/social-card.html`, saved to `site/assets/social-card.jpg`. To preview both, run `python -m http.server 8000 --directory site` and open [localhost:8000](http://localhost:8000/).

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

Run linting, formatting, type checking, tests, and link verification before pushing commits.

```bash
make check
```

Or execute individual steps:

```bash
# 1. Run Ruff linter
make lint

# 2. Run Ruff format check
make format-check

# 3. Check the models, public SDK and MCP boundaries, and the REST provider clients
make type-check

# 4. Run full unit and integration test suite
make test

# 5. Verify internal markdown links
make validate-links
```

---

## Pull Request Checklist

Before opening a pull request, verify that:

- Commits follow the Conventional Commits specification.
- Local verification commands pass with zero warnings or errors.
- Any new public classes or methods include descriptive docstrings and type annotations.
- Documentation in `README.md` or `docs/` is updated if CLI flags or MCP schemas changed.
- No temporary files, `.env` files, or extraneous dependencies are committed.

## Release Verification

Build fresh artifacts and run the installed checks locally with `make build` followed by `make test-release`. The check expects one wheel and one source tarball for the same version. It validates distribution metadata with `twine check --strict`, runs `pip check` and entry point smoke tests in separate environments, and runs the offline regressions against the wheel. Package installation may use the package index. The provider tests use recorded fixtures and mocks.

For v1.0, require all CI matrix jobs to pass before declaring the interfaces stable. Release Please runs after the matrix succeeds on `main`. The PyPI workflow then builds and verifies the tagged revision and gives the verified artifacts to a separate publishing job. For a manual retry, run **Publish to PyPI** against the intended release tag. [Public API and compatibility](docs/public_api.md)

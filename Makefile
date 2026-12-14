.PHONY: help venv install install-dev lint lint-fix format format-check type-check build test test-release test-mcp test-bruno render-site validate-skills pre-commit clean check validate-links

PYTHON ?= python3
VENV ?= $(CURDIR)/.venv
INSTALL_ENV := $(if $(VIRTUAL_ENV),$(VIRTUAL_ENV),$(VENV))
INSTALL_PYTHON := $(INSTALL_ENV)/bin/python
export PATH := $(INSTALL_ENV)/bin:$(PATH)

define VALIDATE_LINKS_PY
import re, glob, os, sys
broken = []
for f in glob.glob("**/*.md", recursive=True):
    content = re.sub(r"```[\s\S]*?```", "", open(f, encoding="utf-8").read())
    content = re.sub(r"`[^`]*`", "", content)
    for link in re.findall(r"\[.*?\]\((?!https?://|mailto:)(.*?)(?:#.*)?\)", content):
        link = link.strip().split("?")[0]
        if not link or link.startswith("#"):
            continue
        target = os.path.normpath(os.path.join(os.path.dirname(f), link))
        if not os.path.exists(target):
            broken.append(f"{f} -> {link}")
if broken:
    print("Broken markdown links detected:", broken, file=sys.stderr)
    sys.exit(1)
print("All markdown links verified.")
endef
export VALIDATE_LINKS_PY

define VALIDATE_SKILLS_PY
import glob, os, sys, yaml
paths = sorted(glob.glob("skills/*/SKILL.md"))
if not paths:
    print("No skills/*/SKILL.md files found.", file=sys.stderr)
    sys.exit(1)
for path in paths:
    text = open(path, encoding="utf-8").read()
    if not text.startswith("---\n"):
        print(f"Missing YAML frontmatter: {path}", file=sys.stderr)
        sys.exit(1)
    fm = yaml.safe_load(text.split("---\n", 2)[1])
    folder = os.path.basename(os.path.dirname(path))
    if fm.get("name") != folder or not isinstance(fm.get("description"), str) or not fm["description"].strip():
        print(f"Invalid skill frontmatter in {path}: {fm}", file=sys.stderr)
        sys.exit(1)
print(f"All {len(paths)} skills validated.")
endef
export VALIDATE_SKILLS_PY

help:
	@echo "Available targets:"
	@echo "  install          Install package in editable mode in a virtual environment"
	@echo "  install-dev      Set up the development environment and Git hooks"
	@echo "  lint             Run Ruff linter"
	@echo "  lint-fix         Run Ruff linter with auto-fix"
	@echo "  format           Format codebase using Ruff"
	@echo "  format-check     Verify formatting without modifying files"
	@echo "  type-check       Check the SDK models and public API types"
	@echo "  build            Build sdist and wheel distributions"
	@echo "  test             Run unit and integration tests"
	@echo "  test-release     Verify built artifacts, installed entry points, and offline regressions"
	@echo "  test-mcp         Run MCP v2 stdio smoke test"
	@echo "  test-bruno       Run keyless Bruno API collection checks via bru CLI"
	@echo "  render-site      Regenerate site/*.html guides from docs/*.md"
	@echo "  validate-skills  Validate YAML frontmatter in skills/*/SKILL.md"
	@echo "  validate-links   Verify relative internal markdown links"
	@echo "  pre-commit       Run all pre-commit hooks across the repository"
	@echo "  check            Run linting, formatting, typing, tests, and link validation"
	@echo "  clean            Remove build and cache artifacts"

venv:
ifeq ($(VIRTUAL_ENV),)
	@test -x "$(INSTALL_PYTHON)" || $(PYTHON) -m venv "$(VENV)"
endif

install: venv
	"$(INSTALL_PYTHON)" -m pip install -e .

install-dev: venv
	"$(INSTALL_PYTHON)" -m pip install -e ".[dev,all]"
	"$(INSTALL_PYTHON)" -m pre_commit install

lint:
	ruff check .

lint-fix:
	ruff check --fix .

format:
	ruff format .

format-check:
	ruff format --check .

type-check:
	"$(INSTALL_PYTHON)" -m mypy

build: venv
	"$(INSTALL_PYTHON)" -m pip install --upgrade build
	"$(INSTALL_PYTHON)" -m build

validate-links:
	@$(PYTHON) -c "$$VALIDATE_LINKS_PY"

validate-skills:
	@"$(INSTALL_PYTHON)" -c "$$VALIDATE_SKILLS_PY"

render-site:
	"$(INSTALL_PYTHON)" scripts/render_site_docs.py

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

test-release:
	bash scripts/check_distributions.sh dist

test-mcp:
	PYTHONPATH=src "$(INSTALL_PYTHON)" tests/mcp_stdio_smoke.py

test-bruno:
	cd bruno && \
		bru run wikimedia --env Default && \
		bru run "openverse/Search Images (Public).bru" --env Default && \
		bru run "unsplash/Robots Check (Web).bru" --env Default && \
		bru run "unsplash/Search Photos (Keyless Web).bru" --env Default && \
		bru run "pexels/Robots Check (Web).bru" --env Default && \
		bru run "pexels/Search Photos (Keyless Web).bru" --env Default && \
		bru run "pexels/Search Videos (Keyless Web).bru" --env Default && \
		bru run "pixabay/Robots Check (Web).bru" --env Default

pre-commit:
	"$(INSTALL_PYTHON)" -m pre_commit run -a

check: lint format-check type-check test validate-links

clean:
	rm -rf build/ dist/ src/*.egg-info *.egg-info .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} +

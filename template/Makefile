.DEFAULT_GOAL := help

# Every target calls scripts/dev/tasks.py, so a person without make runs: python scripts/dev/tasks.py <task>
PY ?= python3
TASKS := $(PY) scripts/dev/tasks.py

.PHONY: help all venv test lint lint-fix typecheck

help: ## Show this help
	@echo "Available targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

all: ## Run lint, typecheck and test in order
	$(TASKS) all

venv: ## Create .venv (if missing), install dev deps, and install the pre-commit hooks
	$(TASKS) venv --python $(PY)

test: ## Run the pytest suite (override with TEST=path/to/test_file.py)
	$(TASKS) test --path "$(TEST)"

lint: ## Run ruff over src/, scripts/, and tests/
	$(TASKS) lint

lint-fix: ## Run ruff over src/, scripts/, and tests/, auto-applying safe fixes
	$(TASKS) lint-fix

typecheck: ## Run mypy over src/
	$(TASKS) typecheck

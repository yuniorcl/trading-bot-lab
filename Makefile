# All project tooling runs inside the dev container. Override with CONTAINER=docker.
CONTAINER ?= podman
COMPOSE ?= $(CONTAINER) compose
ONLINE = $(COMPOSE) run --rm lab
OFFLINE = $(COMPOSE) run --rm test uv run --no-sync

.PHONY: build lock sync lint format format-check typecheck test check shell import-csv

build: ## Build the dev image
	$(COMPOSE) build lab

lock: ## Resolve dependencies and update uv.lock (network)
	$(ONLINE) uv lock

sync: ## Install locked dependencies into the venv volume (network)
	$(ONLINE) uv sync --locked

lint: ## Ruff lint (no network)
	$(OFFLINE) ruff check src tests

format: ## Apply ruff formatting (no network)
	$(OFFLINE) ruff format src tests

format-check: ## Check formatting (no network)
	$(OFFLINE) ruff format --check src tests

typecheck: ## mypy strict (no network)
	$(OFFLINE) mypy src tests

test: ## pytest (no network)
	$(OFFLINE) pytest

check: lint format-check typecheck test ## All quality gates

import-csv: ## Import a canonical bar CSV: make import-csv FILE=data/... OUT=reports/... (no network)
	@test -n "$(FILE)" -a -n "$(OUT)" || (echo "usage: make import-csv FILE=<csv> OUT=<dir>" && exit 1)
	$(OFFLINE) python -m trading_bot_lab.market_data "$(FILE)" --out "$(OUT)"

shell: ## Interactive shell in the dev container
	$(ONLINE) bash

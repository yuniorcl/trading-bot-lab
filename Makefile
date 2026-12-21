# All project tooling runs inside the dev container. Override with CONTAINER=docker.
CONTAINER ?= podman
COMPOSE ?= $(CONTAINER) compose
ONLINE = $(COMPOSE) run --rm lab
OFFLINE = $(COMPOSE) run --rm test uv run --no-sync

.PHONY: build lock sync lint format format-check typecheck test check shell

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

shell: ## Interactive shell in the dev container
	$(ONLINE) bash

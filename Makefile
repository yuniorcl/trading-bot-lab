# All project tooling runs inside the dev container. Override with CONTAINER=docker.
CONTAINER ?= podman
COMPOSE ?= $(CONTAINER) compose
ONLINE = $(COMPOSE) run --rm lab
OFFLINE = $(COMPOSE) run --rm test uv run --no-sync

.PHONY: build lock sync lint format format-check typecheck test check shell import-csv fetch-bars convert-bars store-bars check-watchlist backtest replay ui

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

fetch-bars: ## Download Alpaca bars (NETWORK): make fetch-bars SYMBOLS=ABCD START=...Z END=...Z OUT=data/raw/alpaca/<name> [TIMEFRAME=1m]
	@test -f .env || (echo ".env missing: copy .env.example and fill the Alpaca data keys" && exit 1)
	$(COMPOSE) run --rm fetch uv run --no-sync python -m trading_bot_lab.market_data.alpaca fetch \
		--symbols "$(SYMBOLS)" --timeframe "$(or $(TIMEFRAME),1m)" --start "$(START)" --end "$(END)" --out "$(OUT)"

convert-bars: ## Convert a raw Alpaca download to bar-csv/1 + report (no network): make convert-bars RAW=... OUT=...
	$(OFFLINE) python -m trading_bot_lab.market_data.alpaca convert --raw "$(RAW)" --out "$(OUT)"

store-bars: ## Store a canonical bar CSV as Parquet partitions (no network): make store-bars CSV=... [STORE=data/store]
	@test -n "$(CSV)" || (echo "usage: make store-bars CSV=<canonical csv> [STORE=data/store]" && exit 1)
	$(OFFLINE) python -m trading_bot_lab.market_data.store_cli ingest "$(CSV)" --store "$(or $(STORE),data/store)"

check-watchlist: ## Validate a point-in-time watchlist (no network): make check-watchlist FILE=data/watchlists/...
	@test -n "$(FILE)" || (echo "usage: make check-watchlist FILE=<watchlist csv>" && exit 1)
	$(OFFLINE) python -m trading_bot_lab.market_data.watchlist_cli "$(FILE)"

backtest: ## Run a strategy on stored bars (no network): make backtest RUN=<id> WATCHLIST=data/watchlists/... STRATEGY=config/strategies/... [STORE=data/store] [OUT=reports/backtests]
	@test -n "$(RUN)" -a -n "$(WATCHLIST)" -a -n "$(STRATEGY)" || (echo "usage: make backtest RUN=<id> WATCHLIST=<csv> STRATEGY=<yaml>" && exit 1)
	$(OFFLINE) python -m trading_bot_lab.backtest --run-id "$(RUN)" --watchlist "$(WATCHLIST)" --strategy "$(STRATEGY)" \
		--store "$(or $(STORE),data/store)" --out "$(or $(OUT),reports/backtests)" --commit "$$(git rev-parse --short HEAD)$$(git diff --quiet HEAD || echo -dirty)"

replay: ## Replay bar by bar, interactive (no network): make replay WATCHLIST=data/watchlists/... STRATEGY=config/strategies/... [BOT=on|off]
	@test -n "$(WATCHLIST)" -a -n "$(STRATEGY)" || (echo "usage: make replay WATCHLIST=<csv> STRATEGY=<yaml> [BOT=on|off]" && exit 1)
	$(COMPOSE) run --rm -it test uv run --no-sync python -m trading_bot_lab.replay --watchlist "$(WATCHLIST)" --strategy "$(STRATEGY)" \
		--bot "$(or $(BOT),on)" --store "$(or $(STORE),data/store)" --out "$(or $(OUT),reports/replays)" --commit "$$(git rev-parse --short HEAD)$$(git diff --quiet HEAD || echo -dirty)"

ui: ## Read-only dashboard on http://localhost:8501 (Ctrl+C to stop)
	mkdir -p reports/lab
	LAB_COMMIT="$$(git rev-parse --short HEAD)$$(git diff --quiet HEAD || echo -dirty)" $(COMPOSE) up ui

shell: ## Interactive shell in the dev container
	$(ONLINE) bash

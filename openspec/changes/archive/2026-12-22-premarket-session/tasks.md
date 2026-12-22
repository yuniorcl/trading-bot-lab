## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/premarket-session` from `main` and verify that it is the current branch

## 1. Config (TDD)

- [x] 1.1 Tests: `premarket` block loads as Decimals; invalid participation and negative bps are rejected; `null` is accepted in the file. Implement in `config/models.py` and `config/backtest.yaml`
- [x] 1.2 Tests: strategy `premarket` defaults to `false`; with `false` a window before 09:30 is rejected; with `true` a 04:00 start is valid. Implement in `strategies/config.py`; add `premarket: false` to `lower-high-short.yaml`
- [x] 1.3 Tests: `load_settings` builds `PremarketExecution` only for premarket strategies and fails, naming the field, on a `null` premarket cost. Implement in `backtest/cli.py` and `backtest/session.py` (`BacktestSettings.premarket`)

## 2. Session loop and execution (TDD)

- [x] 2.1 Tests: premarket bars skipped without the option; processed with it; after-hours always skipped; the first 04:00 bar starts the new day. Implement in `BacktestSession.process`
- [x] 2.2 Tests for `to_premarket`: MARKET to a marketable LIMIT with tick rounding (BUY up, SELL down); LIMIT unchanged. Implement in a small `backtest/premarket.py`
- [x] 2.3 Tests: a premarket entry LIMIT that the next bar does not fill is CANCELLED; a partial fill keeps its quantity. Implement in the session
- [x] 2.4 Tests: premarket fills and risk sizing use the premarket costs and participation. Implement by choosing costs per bar
- [x] 2.5 Tests: mental stop (no STOP order in premarket; triggered on reach, including the entry bar; marketable close re-priced each bar; loss beyond 1R possible). Implement in the session
- [x] 2.6 Tests: handover at 09:30 (native STOP attached; already triggered closes at MARKET); time exit and targets in premarket. Implement

## 3. Trace and lab (TDD)

- [x] 3.1 Tests: `by_session` in metrics; manifest reason only for premarket runs. Implement in `metrics.py`, `manifest.py` and `cli.py`
- [x] 3.2 Tests: the lab's `premarket` parameter and its validation error; the checkbox in `app.py`. Implement in `dashboard/lab.py` and `dashboard/app.py`

## 4. Existing tests (MANDATORY)

- [x] 4.1 Update the tests whose expectations change (the `metrics.json` key, the session requirement scenario) without weakening any assertion

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check` (ruff, format, mypy strict, pytest without network)
- [x] 5.2 Write `reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked with `git ls-files`

## 6. Reproducibility (MANDATORY - AGENT MUST EXECUTE)

- [x] 6.1 Rerun Lower High on the tutor watchlist (premarket off) under a new run id: closed trades and net equal `ulfur-2026-10-12-lhs-v0.1.0`; the same run twice gives byte-identical reports
- [x] 6.2 Exploratory run of Lower High with `premarket: true` (window 04:00–15:30) on the same plays; record the results in the report as evidence, not as a decision

## 7. Documentation (MANDATORY)

- [x] 7.1 Update `docs/trading-rules.md` (session line), `docs/architecture.md` (session loop), `docs/data-and-execution.md` (premarket assumptions) and `docs/status.md`

# Quality verification: market-replay

Date: 2026-12-22. Branch: `feature/market-replay`. Run in the podman container (python 3.12, uv 0.14.0). No new dependencies. No network.

## User decisions applied
- **D1:** the backtest loop becomes `BacktestSession`; `run_backtest` is a loop over it.
- **D2:** manual entries are decided between bars, go through risk with the last close as reference, fill from the next bar and get the strategy config's exits.
- **D3:** `flatten` cancels the working exits and the entry, then closes at market.

## Commands and results

| Command | Result |
|---|---|
| `make lint` | All checks passed! |
| `make format-check` | 126 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 126 source files |
| `make test` (no network) | 849 passed: 831 existing + 18 new |
| Smoke test with real stored data: `printf 'n 3\nshort 1000 6.20\nn\nstatus\nflat\nn\nend\nquit\n' \| podman compose run --rm -T test uv run --no-sync python -m trading_bot_lab.replay --watchlist data/watchlists/csbr-2026-12-18.csv --strategy config/strategies/lower-high-short.yaml --commit smoke` | Every view starts with SIMULACIÓN (details below) |

### What the smoke test showed
- Risk allowed 52 shares.
- Only 30 filled on the next bar: the 10 % volume cap on a 302-volume bar.
- The stop was attached at 6.20.
- `flat` cancelled the stop and the rest of the entry and sent a MARKET close.
- The close filled 10 shares on a 101-volume bar.

## Refactor guard
`backtest/runner.py` was moved to `backtest/session.py` and a thin `runner.py` was written. All 831 earlier tests passed unchanged on the first run after the refactor. A new test also checks that a replay stepped one bar at a time to the end equals `run_backtest` on the same input.

## TDD cycle
- Replay and shell tests: red first, because the module did not exist.
- Session tests (manual entry, flatten, optional strategy): written **after** the code, which was implemented together with the refactor, so they were never seen failing. The mutations below cover them.
- First green: 2 test mistakes, both fixed in the tests.
  1. An attached stop also produces a risk assessment when the entry fills.
  2. One shell scenario ran out of bars before the close could fill.

## Mutations
Each was restored afterwards.

| Mutation | First run | After new tests |
|---|---|---|
| Manual entries lose the MANUAL origin | 5 failed | — |
| Flatten leaves the entry working | 1 failed | — |
| The no-strategy guard does not return | 14 failed | — |
| `until` excludes the given instant | 2 failed | — |
| Fills repeated in every view | 1 failed | — |
| `status` accepts arguments | **0 failed** | 1 failed (invalid-command test extended) |
| SIMULACIÓN banner removed | 1 failed | — |

## Traceability
Every `market-replay` scenario and the new `backtest-runner` session requirement have a test:
- `tests/unit/backtest/test_session.py`;
- `tests/unit/replay/test_replay.py`;
- `tests/unit/replay/test_shell.py`, which includes saving a real report from a temporary store.

## Known limits
- One manual target per command: the exits come from the strategy config. Editing a plan after entry is out of scope.
- No broker failure scenarios (disconnects, lost acks): phase 5.
- `make replay` needs an interactive terminal (`-it`). Tests drive the shell with text, without a TTY.

## Result
PASS.

# Quality verification: fix-stop-tick-increment

Date: 2026-12-22. Branch: `fix/stop-tick-increment`. Run in the podman container.

## Bug
`make backtest` on the tutor's plays (watchlist `ulfur-2026-10-12`, 207 short plays) raised `InvalidTradingObjectError: stop_loss 8.2692 is not a multiple of the minimum price increment 0.01`. The bar's high was a sub-penny print, 8.2592.

## TDD
- **Red:** 5 failing tests, 883 passing (`round_up_to_increment` did not exist; stop 5.8092 instead of 5.81).
- **Green:** after the fix.

## Commands and results

| Command | Result |
|---|---|
| `make check` | ruff OK, mypy strict OK (137 files), 888 passed |
| `openspec validate fix-stop-tick-increment --strict` | valid |
| `make backtest RUN=ulfur-2026-10-12-lhs-v0.1.0 ...` | completed: 151,134 bars, 131 closed trades |

## First results on the tutor's plays
Lower High SHORT 0.1.0. Simulated and not certified.

| Metric | Value |
|---|---|
| Entries proposed / rejected by risk / filled | 177 / 46 / 131. Rejections: 35 max concurrent symbols, 11 risk budget. |
| Win rate | 29.8 % |
| Expectancy | −0.70 R (−0.23 R before costs) |
| Profit factor | 0.27 |
| Net | −714.63 USD on 3,000 (max drawdown 23.9 %) |

For comparison, the tutor's own 278 short trades on the same plays: +24,977 USD, 66.5 % winners, PF 1.47. The rule, as defined, does not capture the tutor's edge.

## Result
PASS for the fix. The strategy result is evidence, not a decision: its status stays DRAFT until the user decides.

# Quality verification: premarket-session

- Date: 2026-12-22. Branch: `feature/premarket-session`. Run in the podman container (`make`).

## TDD
Each block was written test first and seen failing before the implementation:
- **Config:** 5 failing strategy-config tests.
- **Premarket module:** import error, because the module did not exist.
- **Session:** 14 failing tests.
- **Metrics and manifest:** 3 failing tests.
- **Lab:** 4 failing tests.

## Commands executed

| Command | Result |
|---|---|
| `make check` | ruff OK, format OK, mypy strict OK (140 files), **940 passed**, 0 failed, 0 skipped |
| `openspec validate premarket-session --strict` | valid |

Network guard (`tests/conftest.py`) active. No test was disabled or weakened.

Two test expectations were corrected while writing:
- **Premarket target:** targets are submitted when the mark reaches them and fill from the next bar, as in the regular session.
- **Empty CLI run:** with no closed trade, `by_session` is empty. The assertion is now "no PREMARKET".

## Reproducibility (6.1)
Lower High SHORT 0.1.0, `premarket: false`, on watchlist `ulfur-2026-10-12`, run twice: `lhs-pm-off-a` and `lhs-pm-off-b`.
- 151,134 bars, **131 closed trades, net −714.625529572 USD**. This equals the run before the change (`ulfur-2026-10-12-lhs-v0.1.0`).
- `trades.csv` and `equity.csv` are byte-identical across the three runs.
- `fills.csv` and `orders.csv` are identical once the run id inside the order ids is normalised.
- `metrics.json` equals the old one except for the new `by_session` key: `{"REGULAR": 131 trades, 39 winners, −714.63}`.

## Exploratory run (6.2): evidence, not a decision
Lower High with `premarket: true` and entry window 04:00–15:30 (`reports/tmp/lhs-premarket.yaml`), run `ulfur-2026-10-12-lhs-pm-on`.

| | Value |
|---|---|
| Entries proposed / rejected / filled | 185 / 51 / 134 |
| Win rate | 26.9 % |
| Expectancy | −0.84 R |
| Profit factor | 0.23 |
| Net | −813.94 USD (max drawdown 27.1 %) |
| By session | PREMARKET 70 trades, 18 winners, −448.55 · REGULAR 64 trades, 18 winners, −365.39 |

The manifest carries the four not-certified reasons, including `premarket execution is a hypothesis`. Lower High does not improve with premarket. The rule itself has no edge on these plays; the window was not the problem.

Worst trades, checked against the bars:
- **EZGO 2026-12-02** (premarket): −2.86 R. A real squeeze, 2.17 → 2.98 → 4.20 in the 09:13–09:14 bars. The mental stop paid the jump, as designed.
- **BNAI 2026-11-25** (regular, 1 share): −4.02 R. **APUS 2026-11-25** (regular, 65 shares): −3.40 R. The fixed minimum commission dominates tiny positions sized from a nearly used-up daily room. This predates the change and is recorded for review.

## Outcome
**PASS.** No blocking issue.

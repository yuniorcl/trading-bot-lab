## Context

`run_backtest` returns a `BacktestResult` with:
- orders (each with its intent, including `stop_loss` and origin);
- fills, whose `commission` holds every explicit fee: commission, regulatory fee and locate;
- risk assessments;
- equity points: realized net plus unrealized at the close;
- the final snapshot.

Fill prices already include spread and slippage. `load_bars` returns a dataset `fingerprint`. `docs/validation.md` defines the metrics and the run record.

## Goals / Non-Goals

**Goals:** exact, reproducible metrics of one run, and a manifest that identifies it.

**Non-Goals:**
- Bootstrap, baselines and stress scenarios: they come with the validation protocol (walk-forward, phase 8).
- Splitting the fees of a fill into commission, regulatory fee and locate: the fill keeps one total today.
- A CLI and charts (phase 4).
- Comparing runs.

## Decisions

### D1. A trade is flat → position → flat, per symbol
Fills are processed in time order. A trade opens on the first fill that leaves the symbol non-flat and closes on the fill that leaves it flat. The runner never adds to a position or reverses it (risk forbids it), so each trade has one entry order and its exits.

- Gross P&L is the cash flow of the fills: sells minus buys.
- Net P&L is gross minus the fees.
- Slippage is already in the prices and is not subtracted again.

### D2. Initial risk is defined by the price stop
Initial risk = |average entry − entry order `stop_loss`| × entry quantity, and R = net P&L / initial risk.

This uses the stop that the strategy declared, without costs, as `docs/validation.md` asks ("R por riesgo inicial definido"). The risk sizing includes costs, so a −1R trade loses slightly more than 1R once fees are counted. That is visible and intended.

### D3. MAE/MFE from the bars of the trade, flagged as approximate
MAE and MFE are taken per share from the high and low of the symbol's bars, from the entry fill's bar to the exit fill's bar, both included, measured against the average entry.

Bars are not prices in time order: the entry bar's extremes may come from before the entry. The report says so. This errs toward larger excursions, which is conservative for MAE.

### D4. Undefined values are `null` with their denominator
The following are `None` (`null` in JSON, "n/a" in Markdown) when their denominator is 0:
- win rate (no closed trades);
- profit factor (no losers);
- expectancy (no closed trades);
- averages (no trades of that kind);
- drawdown % (peak equity ≤ 0).

The counts go with them. Nothing is turned into 0 or infinity.

Derived figures (ratios, averages, R, drawdown %) are rounded half-even to 4 decimals. Sums of money stay exact.

### D5. Drawdown on the run's equity curve
Equity at each point = initial equity + realized net + unrealized at the close. Max drawdown is the largest fall from a previous peak, in USD and as % of that peak.

### D6. Manifest identifies the run and its exploratory status
- The config hash is the SHA-256 of the settings and the cost assumptions serialized as canonical JSON.
- The commit and the dataset fingerprint come from the caller.
- `certified = False` with reasons when:
  - shorts assume unlimited locates;
  - costs are `hypothesis`;
  - exploratory mode is on.

Today every run is exploratory, as ADR-011 and the cost-model change say.

### D7. Byte-stable files that never overwrite
- JSON with sorted keys; decimals as strings; times in UTC ISO-8601.
- CSV with a fixed header and fixed row order.
- Markdown built from the same metrics.
- No wall-clock time anywhere.
- An existing file stops the write before anything is written.

The same pattern is used for the import reports (`report_io`).

## Risks / Trade-offs

- [Bar MAE/MFE is approximate] → D3 flags it in the report.
- [R excludes costs] → D2 makes it explicit; net P&L in USD stays the main figure.

## Migration Plan

New modules only.

## Open Questions

None blocking. For approval: D1 (trade = flat to flat), D2 (R from the declared price stop, without costs) and D3 (MAE/MFE from bars, including the entry and exit bars).

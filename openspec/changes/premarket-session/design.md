## Context

`BacktestSession.process` skips every bar whose `calendar.session_at` is not `REGULAR`. Orders reach the fill model as MARKET, LIMIT or STOP. The protective STOP is attached in the entry bar and filled stop-first (`backtest-runner` D3). Exits come from the hybrid rule through `_reconcile`. Costs are one `CostEstimate` plus `participation_pct` in `BacktestSettings`. ADR-014 fixes the scope; this design turns it into code.

## Goals / Non-Goals

**Goals:** premarket bars in backtest and Laboratorio for strategies that ask for them; execution that does not flatter premarket (no native stops, marketable limits, higher costs, less volume); results that can be told apart; Lower High unchanged.

**Non-Goals:** after-hours; Paper or any broker; real premarket TIF rules; SSR or halts (`short-realism`); a new strategy (`top-short-strategy`).

## Decisions

### D1 — Opt-in lives in the strategy config
`premarket: bool = false` in the strategy model. Validation: with `false` the entry window must start at or after 09:30; with `true`, at or after 04:00. The CLI and the lab set `BacktestSettings.premarket: PremarketExecution | None` from it. `None` keeps today's behaviour exactly.
*Alternative:* a global flag in `settings.yaml`. It would change every strategy at once, and premarket would silently alter Lower High's history and VWAP.

### D2 — Assumptions in `config/backtest.yaml`, validated
```yaml
premarket:
  spread_estimate_bps: "80"            # 2x regular (hypothesis, ADR-014)
  adverse_slippage_bps: "20"           # 2x regular
  max_volume_participation_pct: "5"    # regular: 10
  marketable_limit_offset_bps: "50"    # limit = close ± 0.5 %
```
`null` in any field blocks a premarket run (fail closed), as with the regular costs. `PremarketExecution` holds a `CostEstimate`, the participation and the offset.

### D3 — Costs and volume by the bar's session
The fill model already takes `costs` and `participation_pct` per call. The session passes the premarket ones for premarket bars. Risk sizing for a premarket entry uses the premarket estimate too.

### D4 — Order translation at submission (premarket bars only)
A pure function `to_premarket(intent, reference_close, execution) -> OrderIntent`:
- MARKET becomes LIMIT. BUY limit = close × (1 + offset), rounded **up** to a valid tick. SELL limit = close × (1 − offset), rounded **down**. It is marketable but capped.
- LIMIT is unchanged. STOP is never submitted (D5).

An entry LIMIT translated this way lives **one bar**: if the next bar does not fill it, it is cancelled (no chasing). A partial fill keeps the filled part and cancels the rest.

### D5 — Mental stop
In premarket the plan's stop is not an order. After fills on a premarket bar, the stop is **triggered** for an open position when the bar reaches it (short: `high ≥ stop`; long: `low ≤ stop`), including the entry bar. Once triggered it stays triggered: each following bar has a CLOSE marketable LIMIT for the whole open quantity at that bar's close ± offset, cancelled and re-priced each bar until the position is flat. Targets and breakeven still work. Breakeven only moves the mental level.

On the first regular bar (09:30) the session attaches the native STOP as today. A stop already triggered becomes a MARKET close.
*Consequence:* a loss can exceed 1R. Metrics already report R per trade.

### D6 — Session boundaries
`process` accepts `PREMARKET` bars only when `settings.premarket` is set. `AFTER_HOURS` and closed bars are always skipped and counted. The NY date already starts a new ledger session at the first bar of the day, now 04:00. The daily latch and limits therefore cover premarket and regular together. The strategy's VWAP comes from its own history, which now includes premarket. That matches the v7 script and the tutor's charts.

### D7 — Trace
- `build_manifest(..., extra_reasons)` gets `premarket execution is a hypothesis` when the run used premarket.
- `metrics.json` adds `by_session: {PREMARKET|REGULAR: {trades, winners, net}}`, keyed by the trade's entry time, for every run. Regular-only runs show one key.
- `fills.csv` and `orders.csv` keep their columns.

### D8 — Laboratorio
`LabParameters` gets `premarket: bool`. A "Premarket (04:00–09:30 ET)" checkbox (`lab-premarket`) applies it, and the entry-window inputs accept times from 04:00 when it is on. Validation is the same model as the YAML (D1).

## Risks / Trade-offs

- **Offsets and cost multipliers are guesses.** Mitigation: config values, manifest reason, and a sensitivity run planned with `short-realism`.
- **Thin premarket bars or missing minutes** mean no fill and no stop trigger until data arrives. Gaps hurt or help at random. Mitigation: the report counts premarket bars; a minute without data never invents a price.
- **Watchlist eligibility starts at the tutor's first trade.** A premarket bot cannot beat him to the entry, which biases toward his timing. It is documented and out of scope.
- **`metrics.json` gains a key.** Old reports differ by that key only; trades and figures stay the same.

## Migration Plan

`config/strategies/lower-high-short.yaml` gets `premarket: false` explicitly. Rerun `ulfur-2026-10-12-lhs-v0.1.0` to a new run id: trades and net must equal the previous run.

## Open Questions

None blocking. The values in D2 are hypotheses the user accepted to tune later ("después ajustamos").

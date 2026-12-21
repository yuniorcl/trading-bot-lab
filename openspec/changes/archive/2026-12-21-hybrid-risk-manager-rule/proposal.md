## Why

The hybrid Risk Manager is the P0 hypothesis in `docs/trading-rules.md`. An entry, automatic or manual, gets its exit managed by the bot: an absolute stop, targets in R, optional breakeven after the first partial, a time exit, and stepping aside when the position changes outside its control.

Phase 2 asks for it as a **pure rule**, so it can be tested and replayed before any broker exists (phases 3–7). It is the last change of phase 2.

## What Changes

- **`ExitPlan`:** armed by the user per symbol before or after the entry. It holds:
  - symbol and direction;
  - an absolute stop;
  - targets, each an R multiple and a fraction of the entry, at most 100 % in total;
  - the maximum quantity;
  - an `exit_by` instant, since nothing is held overnight on purpose;
  - a breakeven mode (`NONE` or `ENTRY_PRICE`, after the first target fills);
  - a `plan_id` and a version for the audit trail.
- **`HybridExitRule.step(plan, progress, observation) -> (progress, ExitDecision)`:** a deterministic, side-effect-free step.
  - **Input:** the observation has the time, a conservative mark, the observed position (direction, quantity, average entry), the entry's filled quantity and whether the entry order has ended, and the quantity filled by each of the rule's exits.
  - **Output:** the **desired working exit orders**. That is at most one protective stop (quantity, price) and the exit orders that have been triggered (target, stop breach, time), each with a quantity and a price limit or a market order.
  - The execution layer (phases 3 and 5) compares that with what is actually working and turns the difference into orders. That step is out of scope here.
- **Invariant:** the stop quantity plus every exit quantity never exceeds the observed position. This holds even if every order fills at once ("no assumir simultaneidad de fills"), so the bot cannot oversell or reverse.
- **Targets act as a simulated OCO:**
  - when the mark reaches a target, the stop is reduced by that target's quantity and a marketable limit exit is requested for it;
  - if that exit is still unfilled and the mark comes back through the stop, the rule turns the unfilled rest into a market exit.
- **The stop only moves toward protection.** Breakeven only after the first target fills.
- **Time exit:** at `exit_by` the targets and the stop are dropped and a market exit of the whole position is requested.
- **Suspension:** if the observed position differs from what the plan's fills explain, or the entry exceeds the maximum quantity, or the stop is not on the protective side of the entry, the rule suspends. It keeps only the protective stop, capped at the observed quantity, and requests nothing new.
- **`handoff`:** the user takes the position back, and the rule then wants no working orders.
- The same rule manages exits of automatic strategies (the strategy sets the plan at entry) and of manual entries (the user arms the plan), so it serves FR03, FR09 and the phase 3 backtest.
- New ADR-011 (ACEPTADO): broker independence. Nothing paid until strategies are validated, and the broker is chosen later in its own ADR. It goes in this branch as documentation only.

## Capabilities

### New Capabilities
- `hybrid-exit-rule`: the exit plan, the step rule, the invariants, suspension and handoff.

### Modified Capabilities
- None.

## Impact

- New code: `src/trading_bot_lab/hybrid/` (`plan.py`, `rule.py`). Tests go in `tests/unit/hybrid/`.
- No new dependency, configuration, network or broker.
- The rule does not create client order ids or `OrderIntent`s. Mapping its desired orders to intents and to the ledger happens in the phase 3 runner.

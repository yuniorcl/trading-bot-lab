## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/risk-sizing-policy` from `main` and verify that it is the current branch

## 1. Inputs (TDD)

- [x] 1.1 Write failing tests: `RiskLimits.from_config` (default config, each unsupported switch); `RiskSnapshot` validation (Decimal amounts, positive quantities, one row per symbol, stops at breakeven or beyond accepted, session day as a date); `CostEstimate` validation; `RiskConfig` field `max_position_equity_fraction` (0 < x ≤ 1)
- [x] 1.2 Add `max_position_equity_fraction` to `RiskConfig` and `config/risk.yaml`; implement `risk/limits.py`, `risk/snapshot.py`, `risk/costs.py` (D1, D2, D7)

## 2. Daily loss guard (TDD)

- [x] 2.1 Write failing tests for every `daily-loss-guard` scenario (long and short, gap through the stop, gains, pending reserves, exit costs)
- [x] 2.2 Implement `risk/daily_loss.py` (D4)

## 3. Sizing, gates and closes (TDD)

- [x] 3.1 Write failing tests for every `risk-sizing` scenario, including the worked example, exposure cap, budget below one share, MARKET with and without a reference price, every gate alone and several together, a short with each availability, and close cases
- [x] 3.2 Implement `risk/policy.py` (`RiskPolicy.evaluate`, `RiskAssessment`) (D3, D5, D6, D8)

## 4. Review existing tests (MANDATORY)

- [x] 4.1 Every spec scenario maps to a test; no mocks; no network; earlier tests pass

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check`
- [x] 5.2 Write `openspec/changes/risk-sizing-policy/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 6. Documentation (MANDATORY)

- [x] 6.1 Record the approved daily loss formula in `docs/trading-rules.md` and the implemented risk package in `docs/architecture.md`
- [x] 6.2 Update `docs/status.md` and `docs/backlog/02-phase.md`

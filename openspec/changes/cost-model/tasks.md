## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/cost-model` from `main` and verify that it is the current branch

## 1. Cost configuration (TDD)

- [x] 1.1 Write failing tests: basis required, `regulatory_fee_per_share_sold` and `locate_cost_bps` amounts, old fields refused, assumed locates require exploratory, repository values loaded
- [x] 1.2 Change `CostAssumptions` and `config/backtest.yaml` (D1, D3)

## 2. Conversion to CostEstimate (TDD)

- [x] 2.1 Write failing tests for `cost_estimate` (spread folded, unknown cost, unknown locate), `locate(price)`, `short_availability`, and the long and short worked examples with repository costs
- [x] 2.2 Implement `cost_estimate`, `short_availability` and `locate_cost_bps` in `risk/costs.py`; use it in `risk/policy.py` (D2, D4, D5, D6)

## 3. Review existing tests (MANDATORY)

- [x] 3.1 Every scenario maps to a test; no network; earlier tests pass

## 4. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 4.1 `make check`
- [x] 4.2 Write `openspec/changes/cost-model/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 5. Documentation (MANDATORY)

- [x] 5.1 Hypothesis costs in `docs/trading-rules.md`; split `cost-fill-model` in `docs/backlog/03-phase.md`
- [x] 5.2 Update `docs/status.md` (phase 3 IN_PROGRESS) and the status artifact

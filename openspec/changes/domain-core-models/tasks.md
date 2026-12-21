## 0. Setup (MANDATORY - FIRST STEP)

- [x] 0.1 Create branch `feature/domain-core-models` from `main` and verify that it is the current branch

## 1. Trading intents (TDD)

- [x] 1.1 Write failing tests for every `trading-intents` scenario: signal (valid, lookahead, non-UTC), intent (valid, price/type mismatch, tick ≥ $1 and < $1, quantity and id), entry stop (missing, long side, short side, close with stop), risk decision (partial allow, allow out of range, reject without reason)
- [x] 1.2 Implement `domain/trading.py` (D1–D4, D8)

## 2. Order lifecycle (TDD)

- [x] 2.1 Write failing tests for every `order-lifecycle` scenario: submit (partial authorisation, reject, mismatch, submitted before decision), transitions (accept without fill, unknown not terminal, illegal moves, immutability), fills (two partials, overfill, mismatch, duplicate id, after cancel, on unknown, before submission)
- [x] 2.2 Implement `domain/orders.py` (D5, D6)

## 3. Virtual clock and event queue (TDD)

- [x] 3.1 Write failing tests for every `virtual-clock` scenario
- [x] 3.2 Implement `engine/clock.py` and `engine/events.py` (D7)

## 3b. Origin and signal reference (TDD, added after the drift review)

- [x] 3b.1 Write failing tests: invalid `signal_id`, strategy origin kept, `Origin.from_signal`, manual origin, strategy exit without signal, strategy entry without signal refused, origin fields not matching their kind, missing origin, order exposes origin
- [x] 3b.2 Implement `Origin`, `Signal.signal_id` and the intent rule (D9)

## 4. Review existing tests (MANDATORY)

- [x] 4.1 Every spec scenario maps to a test; no mocks of the objects under test; no network; earlier tests pass

## 5. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [x] 5.1 `make check`
- [x] 5.2 Write `openspec/changes/domain-core-models/reports/YYYY-MM-DD-quality-verification.md` and confirm it is tracked (`git ls-files`)

## 6. Documentation (MANDATORY)

- [x] 6.1 Describe the models and the order lifecycle in `docs/architecture.md` (implemented vs. target), without duplicating the specs
- [x] 6.2 Update `docs/status.md` (phase 2 IN_PROGRESS) and `docs/backlog/02-phase.md`

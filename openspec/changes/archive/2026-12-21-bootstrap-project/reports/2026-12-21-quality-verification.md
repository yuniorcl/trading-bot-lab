# Quality verification — bootstrap-project
- Date: 2026-12-21
- Branch: feature/bootstrap-project
- Runtime: podman 5.6.0 + podman-compose; image `localhost/trading-bot-lab:dev` (python:3.12-slim, Python 3.12.16, uv 0.14.0 pinned)
- Nothing installed on the host.

## Commands executed
- `make build` → exit 0, image built
- `make sync` (`uv sync --locked`, service `lab`) → exit 0, 20 packages resolved from `uv.lock`
- `make check` (service `test`, `network_mode: none`, `uv run --no-sync`) → exit 0
  - `ruff check src tests` → All checks passed
  - `ruff format --check src tests` → 16 files already formatted
  - `mypy src tests` (strict + pydantic plugin) → Success: no issues found in 16 source files
  - `pytest` → 25 passed in 0.23s

## Results
- ruff: pass · mypy: pass (0 errors) · pytest: 25 passed, 0 failed, 0 skipped
- Network guard active: yes. `tests/conftest.py` autouse guard; `test_should_raise_network_access_blocked_when_test_opens_connection` passes.
- Container isolation: `podman compose run --rm test python -c "socket.socket().connect(('1.1.1.1',53))"` → `OSError: [Errno 101] Network is unreachable`.
- Tool versions: pydantic 2.14.4, PyYAML 6.0.5, ruff 0.17.8, pytest 9.2.0, mypy 2.5.0.

## TDD evidence (red → green)
| Block | Red (observed) | Green |
|---|---|---|
| Network guard | ImportError `tests.network_guard` | 1 passed |
| Environment | collection error (module missing) | 2 passed |
| Money | collection error (module missing) | 6 passed |
| Config loader | ImportError `ConfigError` | 25 passed |

## Spec coverage
Every scenario in `specs/project-config` and `specs/environment-guard` maps to at least one test in `tests/unit/config/test_loader.py`, `tests/unit/config/test_money.py`, `tests/unit/domain/test_environment.py` or `tests/unit/test_network_guard.py`. No test only verifies mocks.

## Reproducibility
N/A for this change (no datasets or runs). Dependency set reproducible via `uv.lock` + `uv sync --locked`.

## Findings during verification
- ruff 0.17 also formats Markdown code blocks; ruff targets restricted to `src tests` in the Makefile so docs are never rewritten.

## Outcome
- PASS — blocking issues: none

## Context

Phase 0 of the roadmap (ADR-009, "backtest first"). The repository holds docs and three proposed YAML files (`config/settings.yaml`, `risk.yaml`, `backtest.yaml`), with no code yet. Nothing is installed on the host for this project: like Trading Assistant, the toolchain runs inside a container (podman with podman-compose on the development Mac; `docker` is an alias of podman). This change creates the smallest toolchain and code that later phases build on: validated configuration and a hard guarantee that only simulated environments exist.

## Goals / Non-Goals

**Goals:**
- Reproducible environment: `uv sync` from a committed lock gives the same toolchain.
- Quality gates that every later change runs: ruff, mypy strict and pytest, with no network.
- Configuration contracts enforced in code (fail closed, no silent defaults, exact money).
- `Environment` with no LIVE member.

**Non-Goals:**
- Streamlit UI, engine worker or IPC (phases 4–5).
- Validation of `config/strategies/*.yaml` (phase 3, when strategies exist).
- Semantic risk checks across fields (for example risk per trade ≤ daily loss); these belong to the phase-2 risk policy, where they are tested with the formula the user approves.
- CI on a hosted service; a local command set is enough for now.

## Decisions

### D1. Containerised toolchain; uv inside the container
The host only needs podman (or Docker). `docker/lab/Dockerfile` is based on `python:3.12-slim` (the same family as Trading Assistant's backend) and copies the `uv` binary from `ghcr.io/astral-sh/uv`. `compose.yaml` defines:
- `lab`: the repository bind-mounted at `/app`, with the virtualenv in a named volume at `/opt/venv` (`UV_PROJECT_ENVIRONMENT`), so nothing is written to the host except `uv.lock`. Network is enabled only to resolve and download dependencies (`uv lock`, `uv sync`).
- `test`: the same image and volumes with `network_mode: none` and `uv run --no-sync`, so the network-free guarantee is enforced by the container as well as by the pytest guard (D6).

A `Makefile` wraps the commands (`make sync | lint | format | typecheck | test | check`) and uses `CONTAINER ?= podman`, so Docker users can run `make CONTAINER=docker`. The build backend is `hatchling` with a src layout. The uv image tag is pinned to the exact version recorded in the first quality report.
- *Alternatives:* pip + requirements.txt as in Trading Assistant (simpler, but no lock with hashes and no reproducible resolution); installing uv and Python on the host (rejected by the user); Poetry (slower).

### D2. Pydantic v2 models only at the configuration boundary
`Settings`, `RiskConfig` and `BacktestConfig` are `BaseModel`s with `extra="forbid"` and `frozen=True`, grouped into a frozen `LabConfig`. Pydantic stays in `trading_bot_lab/config/`; the domain will use plain dataclasses (CLAUDE.md: Pydantic only at the boundaries).
- *Alternative:* dataclasses + manual validation, which means more code and worse error messages for no gain at a boundary.

### D3. Exact money through an annotated `Money` type
`Money = Annotated[Decimal, BeforeValidator(reject_float)]` accepts `str`, `int` and `Decimal` and rejects `float` before Pydantic converts it. Positive-only fields add `Field(gt=0)`. Unknown costs stay `Decimal | None`, so `None` means "unknown" and is never replaced with 0.
- *Alternative:* accept floats and quantize. Rejected, because the YAML author's intent can already be lost in the float.

### D4. `Environment` as a `StrEnum` with exactly three members
`domain/environment.py` defines `Environment(StrEnum): BACKTEST, REPLAY, PAPER`. Pydantic rejects any other value, so LIVE is never representable. Cross-field rules sit in a `model_validator` on `Settings`: the selected environment must be in `allowed_environments`, and `PAPER` requires `paper.enabled`. A dedicated test asserts the member set, so adding LIVE later becomes a visible, reviewed change.
- *Alternative:* a LIVE member guarded at runtime. Rejected: the code must not be able to represent real money.

### D5. One loader function and one error type
`load_lab_config(config_dir: Path) -> LabConfig` reads the three files with `yaml.safe_load` and wraps every failure (missing file, YAML syntax, non-mapping top level, Pydantic `ValidationError`) in `ConfigError(file_name, reason)`. The reason lists every offending field as a dotted path (for example `paper.enabled`), so one error can report several fields. This single, typed failure path is what callers fail closed on. `schema_version` is `Literal[1]`.

### D6. Network guard without an extra dependency
`tests/network_guard.py` defines `NetworkAccessBlockedError` (a `RuntimeError`, not an `OSError`, so code that retries or swallows socket errors cannot hide the attempt) and `block_network()`. That function patches `socket.getaddrinfo`, `socket.socket.connect` and `connect_ex`; DNS has to be blocked too because `create_connection` resolves the name before connecting. An autouse fixture in `tests/conftest.py` applies it to every test. It is about 15 lines and covers `create_connection` and HTTP clients built on `socket`.
- *Alternative:* `pytest-socket`, which adds an extra dependency for the same behaviour. It can be adopted later if a test needs selective allow-listing.

### D7. Tooling settings
- ruff: `select = ["E","F","W","I","B","UP","SIM","RUF","N","S"]`; line length 100; `S101` (asserts) allowed in tests.
- mypy: `strict = true` with the pydantic plugin, over `src` and `tests`.
- pytest: `-q --strict-markers`, `testpaths = ["tests"]`.
- ruff runs on `src tests` only: ruff 0.17 also formats Markdown code blocks and must never rewrite docs.

### Package layout (only what this change needs)
```
docker/lab/Dockerfile
compose.yaml
Makefile
.dockerignore
src/trading_bot_lab/__init__.py
src/trading_bot_lab/domain/__init__.py
src/trading_bot_lab/domain/environment.py
src/trading_bot_lab/config/__init__.py      # public API: load_lab_config, LabConfig, ConfigError
src/trading_bot_lab/config/models.py        # Settings, RiskConfig, BacktestConfig, Money
src/trading_bot_lab/config/loader.py
tests/network_guard.py                      # NetworkAccessBlockedError + block_network()
tests/conftest.py                           # autouse fixture applying the guard
tests/unit/config/test_loader.py
tests/unit/config/test_money.py
tests/unit/domain/test_environment.py
tests/unit/test_network_guard.py
```
Test fixtures write temporary YAML into `tmp_path`, starting from a copy of the repository `config/`, so each test changes exactly one field.

## Risks / Trade-offs

- [The YAML models are written for files that are still drafts] → The models mirror the current files exactly; later phases change model and YAML together in their own change.
- [`extra="forbid"` makes adding a config key a code change] → Intended: an unknown key is more likely a typo than a feature.
- [The socket guard does not block subprocesses that open sockets] → No test starts subprocesses in phase 0; revisit in phase 5 (worker).
- [Building the image downloads base images and packages] → Done only with user approval; tests themselves run with `network_mode: none`.
- [Bind mount and named volume ownership under podman] → The container runs as root inside a rootless podman VM; files created on the host (`uv.lock`, reports) stay owned by the host user. Verified in the first run.

## Migration Plan

New project, so there is nothing to migrate. Rollback: delete the branch `feature/bootstrap-project`, then `podman compose down -v` and remove the `trading-bot-lab` image.

## Open Questions

- None blocking. Hosted CI (GitHub Actions) can be added when the repository is pushed; for now it is left out.

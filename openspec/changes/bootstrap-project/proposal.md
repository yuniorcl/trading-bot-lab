## Why

Roadmap phase 0. The repository has only documentation and proposed YAML: there is no Python project, no quality gate and nothing enforces the configuration contracts or the "no LIVE environment" rule. Every later phase (data, domain, backtest) needs a reproducible toolchain and validated configuration first.

## What Changes

- Python 3.12 project managed with uv **inside a container** (podman/Docker, as in Trading Assistant): `docker/lab/Dockerfile`, `compose.yaml`, `Makefile`, `pyproject.toml`, `uv.lock`, `src/trading_bot_lab/` package. Nothing is installed on the host.
- Quality gates: ruff (lint + format), mypy strict, pytest. Tests cannot use the network (autouse guard in `tests/conftest.py`).
- Typed, immutable configuration models for `config/settings.yaml`, `config/risk.yaml` and `config/backtest.yaml`, with a single loader that rejects unknown fields, invalid values and float money values.
- `Environment` enum limited to `BACKTEST`, `REPLAY`, `PAPER`. `LIVE` (or any other value) is rejected; `PAPER` is rejected unless explicitly enabled.
- Out of scope: Streamlit UI (phase 4), worker/IPC (phase 5), strategy YAML validation (phase 3), any network or broker access.

## Capabilities

### New Capabilities
- `project-config`: loading and validating the lab configuration files into typed, immutable models with exact decimal money values.
- `environment-guard`: the allowed execution environments, rejection of LIVE and implicit PAPER, and the no-network guarantee for the test suite.

### Modified Capabilities
_None._

## Impact

- New files: `docker/lab/Dockerfile`, `compose.yaml`, `Makefile`, `.dockerignore`, `pyproject.toml`, `uv.lock`, `.python-version`, `src/trading_bot_lab/{config,domain}/`, `tests/`.
- New dependencies (installed only in the container image/volume, with user approval): runtime `pydantic`, `pyyaml`; dev `pytest`, `ruff`, `mypy`, `types-PyYAML`.
- Host prerequisite: podman (or Docker) only. Python 3.12 and uv are not installed on the host.
- `config/*.yaml` keep their current content and must load without changes.
- No impact on Trading Assistant or any external system.

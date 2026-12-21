## 0. Setup (MANDATORY - FIRST STEP)

- [ ] 0.1 Create branch `feature/bootstrap-project` from `main` and verify that it is the current branch

## 1. Container toolchain (design D1)

- [ ] 1.1 Add `docker/lab/Dockerfile` (python:3.12-slim + uv binary), `compose.yaml` (`lab` and `test` services, `/opt/venv` volume, `test` with `network_mode: none`), `.dockerignore` and a `Makefile` (`CONTAINER ?= podman`)
- [ ] 1.2 Build the image (`make build`), after user approval; record the exact uv version and pin it in the Dockerfile

## 2. Project skeleton and quality tooling

- [ ] 2.1 Add `pyproject.toml` (hatchling, src layout, Python 3.12), `.python-version`, and ruff/mypy/pytest settings from design D7
- [ ] 2.2 Inside the container, add dependencies with uv: runtime `pydantic`, `pyyaml`; dev `pytest`, `ruff`, `mypy`, `types-PyYAML`. Commit-ready `uv.lock`
- [ ] 2.3 Create the empty packages `trading_bot_lab`, `trading_bot_lab.domain`, `trading_bot_lab.config`. Verify that `make lint`, `make typecheck` and `make test` run, and that `make test` has no network

## 3. Network guard (TDD)

- [ ] 3.1 Write failing test `test_should_raise_network_access_blocked_when_test_opens_connection`
- [ ] 3.2 Implement the autouse guard in `tests/conftest.py` (design D6); the test passes

## 4. Environment (TDD)

- [ ] 4.1 Write failing test `test_should_expose_only_simulated_members_when_listing_environment`
- [ ] 4.2 Implement `Environment(StrEnum)` in `domain/environment.py`

## 5. Money type (TDD)

- [ ] 5.1 Write failing tests `test_should_parse_money_as_decimal_when_value_is_quoted_string`, `test_should_reject_money_when_value_is_float` and `test_should_keep_none_when_cost_is_unknown`
- [ ] 5.2 Implement `Money` (design D3)

## 6. Configuration models and loader (TDD)

- [ ] 6.1 Write failing test `test_should_load_valid_settings_when_yaml_matches_schema`, using the repository `config/`
- [ ] 6.2 Implement `Settings`, `RiskConfig`, `BacktestConfig`, `LabConfig` and `load_lab_config` with `ConfigError`
- [ ] 6.3 Write tests and make them pass: `test_should_reject_config_when_yaml_has_unknown_field`, `..._when_file_is_missing`, `..._when_yaml_is_malformed`, `..._when_value_is_out_of_range`, `..._when_schema_version_is_unsupported`, `test_should_reject_modification_when_config_is_loaded`
- [ ] 6.4 Write tests and make them pass: `test_should_reject_environment_when_value_is_live` (both cases), `test_should_reject_allowed_environments_when_they_include_live`, `test_should_reject_environment_when_not_in_allowed_list`, `test_should_reject_paper_when_not_explicitly_enabled`

## 7. Review existing tests (MANDATORY)

- [ ] 7.1 Check that every spec scenario maps to at least one test and that no test only verifies mocks

## 8. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)

- [ ] 8.1 Run `make check` (ruff check, ruff format --check, mypy, pytest in the network-less `test` service); confirm the network guard is active
- [ ] 8.2 Write `openspec/changes/bootstrap-project/reports/YYYY-MM-DD-quality-verification.md` with the real commands and results

## 9. Documentation (MANDATORY)

- [ ] 9.1 Update the README "Arranque" section and `docs/openspec-tasks-mandatory-steps.md` with the exact container commands that were verified
- [ ] 9.2 Update `docs/status.md` (phase 0 PASS/FAIL/BLOCKED with evidence)

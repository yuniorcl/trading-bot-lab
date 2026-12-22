"""Run manifest: what was run, on which data and config, and whether it can certify anything.

The caller passes the code commit and the dataset fingerprint; nothing here reads git or files.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from trading_bot_lab.config.models import BacktestConfig, RiskConfig

FILL_MODEL = (
    "bar-fill v1: next bar only; limits fill when traded through; stops on touch, at the open "
    "on a gap; adverse cost; volume participation cap"
)
COST_MODEL = "cost-model v1: commission, regulatory fee, locate bps, adverse slippage + spread/2"
CALENDAR = "US equities, America/New_York, regular session, holidays and early closes"


@dataclass(frozen=True, slots=True)
class RunManifest:
    run_id: str
    strategy_id: str
    strategy_version: str
    dataset_fingerprint: str
    config_hash: str
    code_commit: str
    seed: int
    fill_model: str
    cost_model: str
    calendar: str
    strategy_config: Mapping[str, object]
    certified: bool
    not_certified_reasons: tuple[str, ...]


def build_manifest(
    *,
    run_id: str,
    strategy_id: str,
    strategy_version: str,
    risk: RiskConfig,
    backtest: BacktestConfig,
    dataset_fingerprint: str,
    code_commit: str,
    strategy_config: Mapping[str, object],
    extra_reasons: Sequence[str] = (),
) -> RunManifest:
    reasons = (*_not_certified_reasons(backtest), *extra_reasons)
    return RunManifest(
        run_id=run_id,
        strategy_id=strategy_id,
        strategy_version=strategy_version,
        dataset_fingerprint=dataset_fingerprint,
        config_hash=config_hash(risk, backtest),
        code_commit=code_commit,
        seed=backtest.seed,
        fill_model=FILL_MODEL,
        cost_model=COST_MODEL,
        calendar=CALENDAR,
        strategy_config=dict(strategy_config),
        certified=not reasons,
        not_certified_reasons=reasons,
    )


def config_hash(risk: RiskConfig, backtest: BacktestConfig) -> str:
    """SHA-256 of the risk and backtest config as canonical JSON (D6)."""
    canonical = json.dumps(
        {"risk": risk.model_dump(mode="json"), "backtest": backtest.model_dump(mode="json")},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _not_certified_reasons(backtest: BacktestConfig) -> tuple[str, ...]:
    reasons: list[str] = []
    if backtest.short.assume_unlimited_locates:
        reasons.append("shorts assume unlimited locates")
    if backtest.costs.basis == "hypothesis":
        reasons.append("costs are hypothesis, not a broker schedule")
    if backtest.exploratory_scenarios_enabled:
        reasons.append("exploratory scenarios are enabled")
    return tuple(reasons)

"""Read-only Streamlit dashboard (change dashboard-readonly). Run with `make ui`.

Reads `LAB_REPORTS` (default reports) and `LAB_STORE` (default data/store); never writes,
never starts a run, never sends a command. Every page starts with the SIMULACIÓN banner.
"""

import os
from datetime import time
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from trading_bot_lab.backtest.trades import ClosedTrade
from trading_bot_lab.dashboard.charts import equity_figure, local, price_figure
from trading_bot_lab.dashboard.lab import (
    LabParameterError,
    LabParameters,
    LabRun,
    available_days,
    parameter_differences,
    run_lab,
    save_lab_run,
)
from trading_bot_lab.dashboard.runs import (
    RunDetail,
    RunStatus,
    RunSummary,
    list_runs,
    load_run,
    manifest_differences,
)
from trading_bot_lab.domain.market_bar import Timeframe
from trading_bot_lab.market_data.store import StoreError, load_bars
from trading_bot_lab.strategies.config import load_lower_high_short_config

FEED = "SIP"
LAB_NOTE = (
    "Universo elegido en el laboratorio: no es point-in-time y la ejecución no está certificada. "
    "Ajustar parámetros sobre pocos días sobreajusta: comprueba cada cambio en otros días."
)
PAGES = ("Laboratorio", "Ejecuciones", "Ejecución", "Comparar")


def main() -> None:
    st.set_page_config(page_title="Trading Bot Lab · SIMULACIÓN", layout="wide")
    reports = Path(os.environ.get("LAB_REPORTS", "reports"))
    store = Path(os.environ.get("LAB_STORE", "data/store"))
    page = st.sidebar.radio("Página", PAGES)
    st.warning(
        "SIMULACIÓN · datos históricos, fills y P&L simulados · "
        "ninguna cifra es dinero real ni promesa de resultados"
    )
    if page == "Laboratorio":
        _lab_page(store, reports)
        return
    runs = list_runs(reports)
    if not runs:
        st.info(f"No hay ejecuciones en {reports}. Lanza `make backtest` o `make replay`.")
        return
    if page == "Ejecuciones":
        _runs_page(runs)
    elif page == "Ejecución":
        _run_page(runs, store)
    else:
        _compare_page(runs)


def _key(run: RunSummary) -> str:
    return f"{run.kind}/{run.run_id}"


def _runs_page(runs: tuple[RunSummary, ...]) -> None:
    st.header("Ejecuciones")
    st.dataframe(
        [
            {
                "tipo": run.kind,
                "run": run.run_id,
                "estado": run.status.value,
                "motivo": run.reason,
                "estrategia": f"{run.strategy_id or ''} {run.strategy_version or ''}".strip(),
                "trades cerrados": run.closed_trades,
                "P&L neto (sim.)": _text(run.net),
                "profit factor": _text(run.profit_factor),
                "max drawdown": _text(run.max_drawdown),
                "certificada": run.certified,
            }
            for run in runs
        ],
        hide_index=True,
    )


def _run_page(runs: tuple[RunSummary, ...], store: Path) -> None:
    valid = [run for run in runs if run.status is RunStatus.OK]
    if not valid:
        st.info("No hay ejecuciones completas.")
        return
    chosen = st.selectbox("Ejecución", [_key(run) for run in valid])
    summary = next(run for run in valid if _key(run) == chosen)
    detail = load_run(summary.path, summary.kind)
    st.header(f"{summary.kind}/{summary.run_id}")
    st.markdown(f"Estrategia `{summary.strategy_id}` {summary.strategy_version}")
    if not summary.certified:
        st.markdown("**No certificada:** " + "; ".join(summary.not_certified_reasons))
    columns = st.columns(4)
    columns[0].metric("Trades cerrados", summary.closed_trades)
    columns[1].metric("P&L neto (simulado)", _usd(summary.net))
    columns[2].metric("Profit factor", _text(summary.profit_factor))
    columns[3].metric("Max drawdown", _usd(summary.max_drawdown))
    _charts(detail, store)
    if detail.trades:
        st.subheader("Trades")
        st.dataframe([dict(row) for row in detail.trades], hide_index=True)
    with st.expander("Manifiesto"):
        st.json(dict(summary.manifest))


def _charts(detail: RunDetail, store: Path) -> None:
    timeframe = Timeframe(st.radio("Velas", ("1m", "5m"), horizontal=True))
    if detail.orders is None:
        st.caption("Este informe no tiene orders.csv: el gráfico muestra solo los fills.")
    for symbol, day in detail.symbol_days:
        st.subheader(f"{symbol} · {day.isoformat()}")
        try:
            loaded = load_bars(store, symbol=symbol, timeframe=Timeframe.ONE_MINUTE, feed=FEED,
                               first_day=day, last_day=day)  # fmt: skip
        except StoreError as error:
            st.error(f"No se pueden leer las velas: {error}")
            continue
        if not loaded.bars:
            st.info("Ese día no está en el store.")
            continue
        orders = None if detail.orders is None else [o for o in detail.orders if o.symbol == symbol]
        fills = [f for f in detail.fills if f.symbol == symbol]
        st.plotly_chart(price_figure(loaded.bars, orders=orders, fills=fills, timeframe=timeframe))
    if detail.equity:
        st.subheader("Equity (simulada)")
        st.plotly_chart(equity_figure(detail.equity))


def _compare_page(runs: tuple[RunSummary, ...]) -> None:
    valid = {_key(run): run for run in runs if run.status is RunStatus.OK}
    chosen = st.multiselect("Ejecuciones a comparar", list(valid))
    if len(chosen) < 2:
        st.info("Elige dos o más ejecuciones.")
        return
    selected = [valid[key] for key in chosen]
    st.dataframe(
        [
            {
                "run": _key(run),
                "trades cerrados": run.closed_trades,
                "P&L neto (sim.)": _text(run.net),
                "profit factor": _text(run.profit_factor),
                "max drawdown": _text(run.max_drawdown),
                "entradas propuestas": run.entries_proposed,
            }
            for run in selected
        ],
        hide_index=True,
    )
    differences = manifest_differences([run.manifest for run in selected])
    st.markdown(
        "**Diferencias en el manifiesto:** "
        + (", ".join(differences) if differences else "ninguna")
    )


def _lab_page(store: Path, reports: Path) -> None:
    st.header("Laboratorio")
    st.warning(LAB_NOTE)
    days = available_days(store)
    if not days:
        st.info(f"No hay velas en {store}. Descarga días con `make fetch-bars`.")
        return
    labels = [d.label for d in days]
    chosen = days[labels.index(st.selectbox("Acción y día", labels, key="lab-day"))]
    if chosen.incomplete:
        st.warning(f"Día incompleto: {chosen.regular_bars} de {chosen.expected_bars} velas.")
    strategy_path = Path(os.environ.get("LAB_STRATEGY", "config/strategies/lower-high-short.yaml"))
    defaults = LabParameters.from_config(load_lower_high_short_config(strategy_path))
    parameters = _parameter_inputs(defaults)
    runs: list[LabRun] = st.session_state.setdefault("lab_runs", [])
    if st.button("Ejecutar", key="lab-run", type="primary"):
        try:
            runs.append(
                run_lab(store=store, config_dir=Path(os.environ.get("LAB_CONFIG", "config")),
                        strategy_path=strategy_path, symbol=chosen.symbol, day=chosen.day,
                        parameters=parameters, commit=os.environ.get("LAB_COMMIT", "unknown"))
            )  # fmt: skip
        except (LabParameterError, StoreError) as error:
            st.error(f"No se ejecuta: {error}")
            return
    if not runs:
        return
    _lab_result(runs[-1])
    if len(runs) > 1:
        _lab_comparison(runs)
    if st.button("Guardar esta ejecución", key="lab-save"):
        try:
            st.success(f"Guardada en {save_lab_run(runs[-1], reports)}")
        except FileExistsError:
            st.warning("Esta ejecución ya estaba guardada; no se ha escrito nada.")


def _parameter_inputs(defaults: LabParameters) -> LabParameters:
    left, middle, right = st.columns(3)
    swing = left.number_input(
        "Velas de confirmación del swing",
        min_value=1,
        max_value=10,
        value=defaults.swing_confirmation_bars,
        key="lab-swing",
    )
    stop_offset = _price_input(
        left, "Margen del stop (USD)", defaults.stop_offset, "lab-stop-offset"
    )
    min_price = _price_input(middle, "Precio mínimo", defaults.min_price, "lab-min-price")
    max_price = _price_input(middle, "Precio máximo", defaults.max_price, "lab-max-price")
    below_vwap = middle.checkbox("Solo bajo el VWAP", value=defaults.below_vwap, key="lab-vwap")
    premarket = right.checkbox(
        "Premarket (04:00 a 09:30 ET)",
        value=defaults.premarket,
        key="lab-premarket",
        help="Hipótesis de ejecución de premarket (ADR-014): solo limitadas, stop mental, "
        "más costes. Permite entradas desde las 04:00.",
    )
    entry_start = _time_input(right, "Entradas desde (ET)", defaults.entry_start, "lab-entry-start")
    entry_end = _time_input(right, "Entradas hasta (ET)", defaults.entry_end, "lab-entry-end")
    time_exit = _time_input(right, "Salida por tiempo (ET)", defaults.time_exit, "lab-time-exit")
    columns = st.columns(len(defaults.target_r))
    target_r = tuple(
        _decimal(
            column.number_input(
                f"Objetivo {i + 1} (R)",
                min_value=0.1,
                step=0.5,
                value=float(r),
                key=f"lab-target-{i}",
            ),
            r,
        )
        for i, (column, r) in enumerate(zip(columns, defaults.target_r, strict=True))
    )
    return LabParameters(
        swing_confirmation_bars=int(swing),
        stop_offset=stop_offset,
        min_price=min_price,
        max_price=max_price,
        below_vwap=bool(below_vwap),
        entry_start=entry_start,
        entry_end=entry_end,
        time_exit=time_exit,
        target_r=target_r,
        premarket=bool(premarket),
    )


def _lab_result(run: LabRun) -> None:
    st.subheader(f"{run.symbol} · {run.day.isoformat()} · {run.run_id}")
    columns = st.columns(5)
    columns[0].metric("Entradas propuestas", run.metrics.entries.proposed)
    columns[1].metric("Trades cerrados", run.metrics.closed_trades)
    columns[2].metric("P&L neto (simulado)", _usd(run.metrics.net))
    columns[3].metric("Profit factor", _text(run.metrics.profit_factor))
    columns[4].metric("Max drawdown", _usd(run.metrics.max_drawdown))
    timeframe = Timeframe(st.radio("Velas", ("1m", "5m"), horizontal=True, key="lab-timeframe"))
    st.plotly_chart(price_figure(run.bars, orders=run.orders, fills=run.fills, timeframe=timeframe))
    if run.book.closed:
        st.dataframe([_trade_row(t) for t in run.book.closed], hide_index=True)
    if run.rejections:
        st.markdown("**Entradas bloqueadas por el riesgo:** " + " · ".join(run.rejections))


def _trade_row(trade: ClosedTrade) -> dict[str, object]:
    return {
        "entrada (ET)": f"{local(trade.entered_at):%H:%M}",
        "salida (ET)": f"{local(trade.exited_at):%H:%M}",
        "cantidad": trade.quantity,
        "entrada media": str(trade.average_entry),
        "salida media": str(trade.average_exit),
        "neto": _usd(trade.net),
        "R": _text(trade.r_multiple),
    }


def _lab_comparison(runs: list[LabRun]) -> None:
    st.subheader("Comparación de esta sesión")
    st.dataframe(
        [
            {"#": i + 1, "run": r.run_id, "trades cerrados": r.metrics.closed_trades,
             "P&L neto (sim.)": _usd(r.metrics.net),
             "profit factor": _text(r.metrics.profit_factor),
             "max drawdown": _usd(r.metrics.max_drawdown)}
            for i, r in enumerate(runs)
        ],
        hide_index=True,
    )  # fmt: skip
    previous, last = runs[-2], runs[-1]
    if (previous.symbol, previous.day) != (last.symbol, last.day):
        changed = ["día"]
    else:
        changed = parameter_differences(previous.parameters, last.parameters)
    st.markdown(
        "**Cambios respecto a la ejecución anterior:** " + (", ".join(changed) or "ninguno")
    )


def _price_input(container: DeltaGenerator, label: str, default: Decimal, key: str) -> Decimal:
    value = container.number_input(
        label, min_value=0.0001, step=0.01, value=float(default), format="%.4f", key=key
    )
    return _decimal(value, default)


def _time_input(container: DeltaGenerator, label: str, default: time, key: str) -> time:
    value = container.time_input(label, value=default, key=key, step=300)
    return value if isinstance(value, time) else default


def _decimal(value: float, default: Decimal) -> Decimal:
    exact = Decimal(f"{value:.4f}")
    return default if exact == default else exact.normalize()


def _usd(value: Decimal | None) -> str:
    """Display only: money to the cent. Files keep the exact value."""
    return "n/a" if value is None else f"{value.quantize(Decimal('0.01'), ROUND_HALF_EVEN)} USD"


def _text(value: object) -> str:
    return "n/a" if value is None else str(value)


main()

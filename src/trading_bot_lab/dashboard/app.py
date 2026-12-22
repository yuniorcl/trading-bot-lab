"""Read-only Streamlit dashboard (change dashboard-readonly). Run with `make ui`.

Reads `LAB_REPORTS` (default reports) and `LAB_STORE` (default data/store); never writes,
never starts a run, never sends a command. Every page starts with the SIMULACIÓN banner.
"""

import os
from pathlib import Path

import streamlit as st

from trading_bot_lab.dashboard.charts import equity_figure, price_figure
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

FEED = "SIP"
PAGES = ("Ejecuciones", "Ejecución", "Comparar")


def main() -> None:
    st.set_page_config(page_title="Trading Bot Lab · SIMULACIÓN", layout="wide")
    reports = Path(os.environ.get("LAB_REPORTS", "reports"))
    store = Path(os.environ.get("LAB_STORE", "data/store"))
    page = st.sidebar.radio("Página", PAGES)
    st.warning(
        "SIMULACIÓN · datos históricos, fills y P&L simulados · "
        "ninguna cifra es dinero real ni promesa de resultados"
    )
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
    columns[1].metric("P&L neto (simulado)", _text(summary.net))
    columns[2].metric("Profit factor", _text(summary.profit_factor))
    columns[3].metric("Max drawdown", _text(summary.max_drawdown))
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


def _text(value: object) -> str:
    return "n/a" if value is None else str(value)


main()

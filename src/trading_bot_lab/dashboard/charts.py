"""Plotly figures of a run (change dashboard-readonly, D4). Pure: data in, figure out.

Times are drawn in New York local time; exact prices go in the hover text.
"""

from collections.abc import Sequence
from datetime import datetime

import plotly.graph_objects as go

from trading_bot_lab.dashboard.runs import EquityRow, FillRow, OrderRow
from trading_bot_lab.domain.market_bar import MarketBar, Timeframe
from trading_bot_lab.market_data.aggregation import aggregate_to_five_minutes
from trading_bot_lab.market_data.calendar import NEW_YORK
from trading_bot_lab.strategies.lower_high_short import session_vwap

BOT_COLOUR = "#d62728"
MANUAL_COLOUR = "#1f77b4"
FILL_COLOUR = "#111111"
STOP_COLOUR = "#ff7f0e"
TARGET_COLOUR = "#2ca02c"
NO_ORDERS_NOTE = "orders.csv not available in this report: fills only"


def local(instant: datetime) -> datetime:
    """New York wall-clock time, without tzinfo, for the chart axis."""
    return instant.astimezone(NEW_YORK).replace(tzinfo=None)


def price_figure(
    bars: Sequence[MarketBar],
    *,
    orders: Sequence[OrderRow] | None,
    fills: Sequence[FillRow],
    timeframe: Timeframe,
) -> go.Figure:
    """Candles of one symbol-day with VWAP, entries by origin, fills, stops and targets."""
    one_minute = sorted(bars, key=lambda b: b.open_at)
    shown = _bars_for(one_minute, timeframe)
    symbol = one_minute[0].symbol if one_minute else ""
    figure = go.Figure()
    figure.add_trace(
        go.Candlestick(
            name=f"{symbol} {timeframe.value}",
            x=[local(b.open_at) for b in shown],
            open=[float(b.open) for b in shown],
            high=[float(b.high) for b in shown],
            low=[float(b.low) for b in shown],
            close=[float(b.close) for b in shown],
        )
    )
    figure.add_trace(
        go.Scatter(
            name="VWAP",
            mode="lines",
            x=[local(b.close_at) for b in one_minute],
            y=[_vwap_at(one_minute, i) for i in range(len(one_minute))],
            line={"width": 1, "color": "#7f7f7f"},
        )
    )
    if orders is None:
        figure.add_annotation(text=NO_ORDERS_NOTE, showarrow=False, xref="paper", yref="paper",
                              x=0, y=1.08)  # fmt: skip
    else:
        _entries(figure, orders, one_minute)
        _segments(figure, orders, one_minute)
    figure.add_trace(
        go.Scatter(
            name="Fills",
            mode="markers",
            x=[local(f.filled_at) for f in fills],
            y=[float(f.price) for f in fills],
            hovertext=[f"{f.side} {f.quantity} @ {f.price} (fees {f.fees})" for f in fills],
            hoverinfo="text+x",
            marker={"symbol": "circle", "size": 9, "color": FILL_COLOUR},
        )
    )
    figure.update_layout(xaxis_rangeslider_visible=False, xaxis_title="Hora (America/New_York)",
                         yaxis_title="Precio (USD)", height=560)  # fmt: skip
    return figure


def equity_figure(equity: Sequence[EquityRow]) -> go.Figure:
    figure = go.Figure(
        go.Scatter(
            name="Equity (simulada)",
            mode="lines",
            x=[local(row.at) for row in equity],
            y=[float(row.equity) for row in equity],
            hovertext=[
                f"equity {r.equity} · realized {r.realized_net} · unrealized {r.unrealized}"
                for r in equity
            ],
            hoverinfo="text+x",
        )
    )
    figure.update_layout(yaxis_title="Equity simulada (USD)", height=320)
    return figure


def _bars_for(one_minute: list[MarketBar], timeframe: Timeframe) -> Sequence[MarketBar]:
    if timeframe is Timeframe.ONE_MINUTE or not one_minute:
        return one_minute
    # A stored day is over: every bucket up to the last bar is final.
    data_end = one_minute[-1].open_at + Timeframe.FIVE_MINUTES.duration
    return aggregate_to_five_minutes(one_minute, data_end=data_end)


def _vwap_at(bars: list[MarketBar], index: int) -> float | None:
    vwap = session_vwap(bars[: index + 1])
    return float(vwap) if vwap is not None else None


def _close_known_at(bars: list[MarketBar], instant: datetime) -> float | None:
    known = [b for b in bars if b.available_at <= instant]
    return float(known[-1].close) if known else None


def _entries(figure: go.Figure, orders: Sequence[OrderRow], bars: list[MarketBar]) -> None:
    for origin, name, colour in (("STRATEGY", "Entrada bot", BOT_COLOUR),
                                 ("MANUAL", "Entrada manual", MANUAL_COLOUR)):  # fmt: skip
        entries = [o for o in orders if o.purpose == "OPEN" and o.origin == origin]
        if not entries:
            continue
        figure.add_trace(
            go.Scatter(
                name=name,
                mode="markers",
                x=[local(o.submitted_at) for o in entries],
                y=[_close_known_at(bars, o.submitted_at) for o in entries],
                hovertext=[
                    f"{o.side} {o.order_type} {o.quantity} · stop {o.stop_loss} · {o.status}"
                    for o in entries
                ],
                hoverinfo="text+x",
                marker={
                    "symbol": [
                        "triangle-down" if o.side == "SELL" else "triangle-up" for o in entries
                    ],
                    "size": 13,
                    "color": colour,
                },
            )
        )


def _segments(figure: go.Figure, orders: Sequence[OrderRow], bars: list[MarketBar]) -> None:
    last = bars[-1].close_at if bars else None
    for order in orders:
        if order.purpose != "CLOSE":
            continue
        if order.order_type == "STOP" and order.stop_price is not None:
            name, price, colour = f"Stop {order.client_order_id}", order.stop_price, STOP_COLOUR
        elif order.order_type == "LIMIT" and order.limit_price is not None:
            name, price, colour = (
                f"Objetivo {order.client_order_id}",
                order.limit_price,
                TARGET_COLOUR,
            )
        else:
            continue
        end = order.ended_at or last
        if end is None:
            continue
        figure.add_trace(
            go.Scatter(
                name=name,
                legendgroup=name.split()[0],
                showlegend=False,
                mode="lines",
                x=[local(order.submitted_at), local(end)],
                y=[float(price), float(price)],
                hovertext=[f"{name} {order.quantity} @ {price} · {order.status}"] * 2,
                hoverinfo="text+x",
                line={"color": colour, "dash": "dash", "width": 2},
            )
        )

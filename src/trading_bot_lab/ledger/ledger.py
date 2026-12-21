"""In-memory execution ledger (single writer). Every operation is atomic (D8): it computes
the new state first and assigns it only when everything is valid."""

from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal

from trading_bot_lab.domain.orders import Fill, Order, OrderStatus
from trading_bot_lab.domain.position import Position
from trading_bot_lab.domain.trading import Purpose
from trading_bot_lab.risk.policy import RiskAssessment
from trading_bot_lab.risk.snapshot import OpenPosition, PendingClose, PendingEntry, RiskSnapshot

ZERO = Decimal(0)


class LedgerError(ValueError):
    """An operation would make the ledger inconsistent; nothing was changed."""


@dataclass(frozen=True, slots=True)
class _OrderRecord:
    order: Order
    entry_price: Decimal | None
    per_share_risk: Decimal
    fixed_costs: Decimal

    @property
    def is_open_entry(self) -> bool:
        order = self.order
        return (
            order.intent.purpose is Purpose.OPEN
            and not order.is_terminal
            and order.remaining_quantity > 0
        )

    @property
    def is_open_close(self) -> bool:
        order = self.order
        return (
            order.intent.purpose is Purpose.CLOSE
            and not order.is_terminal
            and order.remaining_quantity > 0
        )

    @property
    def reserved_risk(self) -> Decimal:
        """Remaining quantity x per-share risk + fixed costs while the entry is open (D5)."""
        if not self.is_open_entry:
            return ZERO
        return self.order.remaining_quantity * self.per_share_risk + self.fixed_costs


@dataclass(frozen=True, slots=True)
class _PositionRecord:
    position: Position
    stop: Decimal
    mark: Decimal


class ExecutionLedger:
    def __init__(self, *, initial_equity: Decimal, session_day: date) -> None:
        if not isinstance(initial_equity, Decimal) or initial_equity <= 0:
            raise LedgerError(f"initial_equity must be a positive Decimal, got {initial_equity!r}")
        _require_day(session_day)
        self._initial_equity = initial_equity
        self._session_day = session_day
        self._orders: dict[str, _OrderRecord] = {}
        self._positions: dict[str, _PositionRecord] = {}
        self._realized_net_today = ZERO
        self._realized_net_total = ZERO
        self._latched = False

    # --- Queries ------------------------------------------------------------------------

    @property
    def session_day(self) -> date:
        return self._session_day

    @property
    def realized_net_today(self) -> Decimal:
        return self._realized_net_today

    @property
    def realized_net_total(self) -> Decimal:
        return self._realized_net_total

    @property
    def daily_loss_latched(self) -> bool:
        return self._latched

    def order(self, client_order_id: str) -> Order:
        return self._record(client_order_id).order

    def position(self, symbol: str) -> Position | None:
        record = self._positions.get(symbol)
        return record.position if record else None

    def snapshot(self, *, data_stale: bool) -> RiskSnapshot:
        open_positions = []
        for symbol, held in sorted(self._positions.items()):
            average = held.position.average_entry
            if average is None:  # flat positions are removed; kept for the type checker
                continue
            open_positions.append(
                OpenPosition(
                    symbol,
                    held.position.direction,
                    held.position.quantity,
                    average,
                    held.stop,
                    held.mark,
                )
            )
        pending_entries = []
        pending_closes = []
        for entry in self._orders.values():
            intent = entry.order.intent
            if entry.is_open_entry and entry.entry_price is not None:
                pending_entries.append(
                    PendingEntry(
                        intent.symbol,
                        intent.direction,
                        entry.order.remaining_quantity,
                        entry.entry_price,
                        entry.reserved_risk,
                    )
                )
            elif entry.is_open_close:
                pending_closes.append(PendingClose(intent.symbol, entry.order.remaining_quantity))
        return RiskSnapshot(
            equity=self._initial_equity + self._realized_net_total,
            session_day=self._session_day,
            realized_net_today=self._realized_net_today,
            open_positions=tuple(open_positions),
            pending_entries=tuple(pending_entries),
            pending_closes=tuple(pending_closes),
            daily_loss_latched=self._latched,
            unknown_order_state=any(
                record.order.status is OrderStatus.UNKNOWN for record in self._orders.values()
            ),
            data_stale=data_stale,
        )

    # --- Commands -----------------------------------------------------------------------

    def record_submission(self, order: Order, assessment: RiskAssessment) -> None:
        intent = order.intent
        if order.status is not OrderStatus.SUBMIT_PENDING:
            raise LedgerError(f"{intent.client_order_id}: only SUBMIT_PENDING orders are recorded")
        if intent.client_order_id in self._orders:
            raise LedgerError(f"{intent.client_order_id} is already recorded")
        if assessment.decision != order.decision:
            raise LedgerError(
                f"{intent.client_order_id}: assessment decision differs from the order's"
            )
        if intent.purpose is Purpose.OPEN:
            sizing = assessment.sizing
            if sizing is None:
                raise LedgerError(f"{intent.client_order_id}: an entry needs its sizing breakdown")
            in_use = intent.symbol in self._positions or any(
                record.is_open_entry and record.order.intent.symbol == intent.symbol
                for record in self._orders.values()
            )
            if in_use:
                raise LedgerError(f"{intent.symbol} already has a position or pending entry")
            record = _OrderRecord(
                order, sizing.entry_price, sizing.per_share_risk, sizing.fixed_costs
            )
        else:
            held = self._positions.get(intent.symbol)
            if held is None or held.position.direction is not intent.direction:
                raise LedgerError(
                    f"no open {intent.direction} position in {intent.symbol} to close"
                )
            closing = sum(
                record.order.remaining_quantity
                for record in self._orders.values()
                if record.is_open_close and record.order.intent.symbol == intent.symbol
            )
            if order.quantity > held.position.quantity - closing:
                raise LedgerError(
                    f"{intent.symbol}: close of {order.quantity} exceeds the "
                    f"{held.position.quantity - closing} shares left to close"
                )
            record = _OrderRecord(order, None, ZERO, ZERO)
        self._orders[intent.client_order_id] = record

    def record_status(self, client_order_id: str, status: OrderStatus) -> None:
        record = self._record(client_order_id)
        self._orders[client_order_id] = replace(record, order=record.order.transition_to(status))

    def record_fill(self, fill: Fill) -> None:
        record = self._record(fill.client_order_id)
        order = record.order.apply_fill(fill)  # validates match, quantity, status, duplicates
        intent = order.intent
        held = self._positions.get(intent.symbol)
        realized_gross = ZERO
        if intent.purpose is Purpose.OPEN:
            if held is None:
                stop = intent.stop_loss
                if stop is None:  # guaranteed by OrderIntent for OPEN
                    raise LedgerError(f"{intent.client_order_id}: entry without stop_loss")
                position = Position.flat(intent.symbol, intent.direction)
                new_held: _PositionRecord | None = _PositionRecord(
                    position.add(intent.direction, fill.quantity, fill.price), stop, fill.price
                )
            else:
                new_held = replace(
                    held, position=held.position.add(intent.direction, fill.quantity, fill.price)
                )
        else:
            if held is None:
                raise LedgerError(
                    f"no open position in {intent.symbol} for close fill {fill.fill_id}"
                )
            position, realized_gross = held.position.reduce(fill.quantity, fill.price)
            new_held = None if position.is_flat else replace(held, position=position)
        net = realized_gross - fill.commission
        # commit: nothing above raised
        self._orders[fill.client_order_id] = replace(record, order=order)
        if new_held is None:
            self._positions.pop(intent.symbol, None)
        else:
            self._positions[intent.symbol] = new_held
        self._realized_net_today += net
        self._realized_net_total += net

    def mark(self, symbol: str, price: Decimal) -> None:
        held = self._held(symbol)
        self._positions[symbol] = replace(held, mark=_require_price("mark", price))

    def move_stop(self, symbol: str, price: Decimal) -> None:
        held = self._held(symbol)
        self._positions[symbol] = replace(held, stop=_require_price("stop", price))

    def latch_daily_loss(self) -> None:
        self._latched = True

    def start_session(self, day: date) -> None:
        _require_day(day)
        if day <= self._session_day:
            raise LedgerError(f"session {day} is not after the current session {self._session_day}")
        self._session_day = day
        self._realized_net_today = ZERO
        self._latched = False

    # --- Helpers ------------------------------------------------------------------------

    def _record(self, client_order_id: str) -> _OrderRecord:
        record = self._orders.get(client_order_id)
        if record is None:
            raise LedgerError(f"order {client_order_id} is not recorded")
        return record

    def _held(self, symbol: str) -> _PositionRecord:
        held = self._positions.get(symbol)
        if held is None:
            raise LedgerError(f"no open position in {symbol}")
        return held


def _require_day(day: object) -> None:
    if isinstance(day, datetime) or not isinstance(day, date):
        raise LedgerError(f"session day must be a date, got {day!r}")


def _require_price(name: str, price: object) -> Decimal:
    if not isinstance(price, Decimal) or not price.is_finite() or price <= 0:
        raise LedgerError(f"{name} must be a positive finite Decimal, got {price!r}")
    return price

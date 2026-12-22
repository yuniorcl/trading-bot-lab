"""Backtest session: processes closed bars one at a time through strategy, risk, orders, fills,
ledger and exits. Backtest and replay drive the same session (change market-replay, D1).

Per bar, always in this order (change backtest-runner, D1): clock and session -> fills ->
marks and latch -> exits (hybrid rule) -> entries (strategy + risk). Deterministic, no IO.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal

from trading_bot_lab.backtest.fill_model import fill_orders
from trading_bot_lab.backtest.premarket import PremarketExecution, marketable_limit, to_premarket
from trading_bot_lab.backtest.strategy import EntryProposal, InvalidProposalError, Strategy
from trading_bot_lab.domain.market_bar import MarketBar
from trading_bot_lab.domain.orders import Fill, Order, OrderStatus
from trading_bot_lab.domain.trading import (
    Decision,
    Direction,
    OrderIntent,
    OrderType,
    Origin,
    Purpose,
    RiskDecision,
    Side,
    Signal,
)
from trading_bot_lab.engine.clock import VirtualClock
from trading_bot_lab.hybrid.plan import ExitPlan, InvalidExitPlanError
from trading_bot_lab.hybrid.rule import (
    ExitDecision,
    ExitTag,
    HybridProgress,
    Observation,
    PlanStatus,
    step,
)
from trading_bot_lab.ledger.ledger import ExecutionLedger
from trading_bot_lab.market_data.calendar import NEW_YORK, MarketSession, UsEquityCalendar
from trading_bot_lab.risk.costs import CostEstimate
from trading_bot_lab.risk.daily_loss import should_latch
from trading_bot_lab.risk.limits import RiskLimits
from trading_bot_lab.risk.policy import RiskAssessment, RiskPolicy, ShortAvailability
from trading_bot_lab.risk.snapshot import RiskSnapshot

ZERO = Decimal(0)
EXIT_STRATEGY_ID = "hybrid-exit"
MANUAL_VERSION = "manual"


@dataclass(frozen=True, slots=True)
class BacktestSettings:
    run_id: str
    initial_equity: Decimal
    limits: RiskLimits
    costs: CostEstimate | None
    participation_pct: Decimal
    short_availability: ShortAvailability
    premarket: PremarketExecution | None = None  # None: regular session only (ADR-014)


@dataclass(frozen=True, slots=True)
class EquityPoint:
    at: datetime
    realized_net: Decimal
    unrealized: Decimal
    position_quantity: int
    pending_close_quantity: int


@dataclass(frozen=True, slots=True)
class BacktestResult:
    orders: tuple[Order, ...]
    fills: tuple[Fill, ...]
    assessments: tuple[RiskAssessment, ...]
    equity: tuple[EquityPoint, ...]
    final_snapshot: RiskSnapshot
    skipped_bars: int
    entries_proposed: int
    ended_at: dict[str, datetime] = field(default_factory=dict)
    """When each terminal order ended (fill, cancel or expiry), by client order id."""


@dataclass(frozen=True, slots=True)
class _Desired:
    tag: ExitTag
    order_type: OrderType
    quantity: int
    price: Decimal | None


@dataclass(slots=True)
class _ManagedPlan:
    plan: ExitPlan
    entry_id: str
    progress: HybridProgress
    exit_ids: dict[ExitTag, list[str]] = field(default_factory=dict)
    working: dict[ExitTag, str] = field(default_factory=dict)
    stop_triggered: bool = False  # premarket mental stop reached (premarket-session D5)


class ManualEntryError(ValueError):
    """A manual command cannot be applied now (no bar yet for the symbol, no position)."""


class BacktestSession:
    """One simulated trading session. Call `process` for each closed bar in time order."""

    def __init__(
        self,
        settings: BacktestSettings,
        strategy: Strategy | None = None,
        calendar: UsEquityCalendar | None = None,
    ) -> None:
        self._strategy = strategy
        self._settings = settings
        self._calendar = calendar or UsEquityCalendar()
        self._policy = RiskPolicy(settings.limits)
        self._ledger: ExecutionLedger | None = None
        self._clock: VirtualClock | None = None
        self._sequence = 0
        self._signals = 0
        self._proposals = 0
        self._ended_at: dict[str, datetime] = {}
        self._order_ids: list[str] = []
        self._fills: list[Fill] = []
        self._assessments: list[RiskAssessment] = []
        self._equity: list[EquityPoint] = []
        self._plans: dict[str, _ManagedPlan] = {}  # by entry client order id
        self._history: dict[str, list[MarketBar]] = {}
        self._last_close: dict[str, Decimal] = {}
        self._skipped = 0
        self._premarket_bar = False
        self._one_bar_entries: set[str] = set()  # premarket entry limits live one bar (D4)

    # --- Loop ---------------------------------------------------------------------------

    def process(self, bar: MarketBar) -> bool:
        """Process one closed bar; False when it is outside the simulated sessions (skipped).

        Premarket bars are simulated only with premarket enabled (ADR-014); after-hours never."""
        market_session = self._calendar.session_at(bar.open_at)
        premarket = (
            market_session is MarketSession.PREMARKET and self._settings.premarket is not None
        )
        if market_session is not MarketSession.REGULAR and not premarket:
            self._skipped += 1
            return False
        self._premarket_bar = premarket
        self._process(bar)
        return True

    def result(self) -> BacktestResult:
        ledger = self._ledger or ExecutionLedger(
            initial_equity=self._settings.initial_equity, session_day=date.min
        )
        return BacktestResult(
            orders=tuple(ledger.order(order_id) for order_id in self._order_ids),
            fills=tuple(self._fills),
            assessments=tuple(self._assessments),
            equity=tuple(self._equity),
            final_snapshot=ledger.snapshot(data_stale=False),
            skipped_bars=self._skipped,
            entries_proposed=self._proposals,
            ended_at=dict(self._ended_at),
        )

    def _process(self, bar: MarketBar) -> None:
        ledger = self._start(bar)
        self._fill(ledger, bar)
        self._mark(ledger, bar)
        self._manage_exits(ledger, bar)
        self._enter(ledger, bar)
        self._record_equity(ledger)

    def _start(self, bar: MarketBar) -> ExecutionLedger:
        day = bar.open_at.astimezone(NEW_YORK).date()
        if self._ledger is None or self._clock is None:
            self._clock = VirtualClock(bar.available_at)
            self._ledger = ExecutionLedger(
                initial_equity=self._settings.initial_equity, session_day=day
            )
        else:
            self._clock.advance_to(bar.available_at)
            if day > self._ledger.session_day:
                self._new_session(self._ledger, day)
        self._history.setdefault(bar.symbol, []).append(bar)
        self._last_close[bar.symbol] = bar.close
        return self._ledger

    def _new_session(self, ledger: ExecutionLedger, day: date) -> None:
        """DAY orders expire; plans of positions still open are suspended (D5)."""
        for order_id in self._order_ids:
            if not ledger.order(order_id).is_terminal:
                self._end(ledger, order_id, OrderStatus.EXPIRED)
        ledger.start_session(day)
        for entry_id, managed in list(self._plans.items()):
            if ledger.position(managed.plan.symbol) is None:
                del self._plans[entry_id]
                continue
            managed.progress = replace(
                managed.progress,
                status=PlanStatus.SUSPENDED,
                suspension_reasons=("position still open at a new session",),
            )
            managed.working.clear()

    # --- Fills --------------------------------------------------------------------------

    def _fill(self, ledger: ExecutionLedger, bar: MarketBar) -> None:
        working = [
            order
            for order in (ledger.order(order_id) for order_id in self._order_ids)
            if order.intent.symbol == bar.symbol
            and order.status in {OrderStatus.ACCEPTED, OrderStatus.PARTIALLY_FILLED}
            and order.submitted_at <= bar.open_at
        ]
        if not working:
            return
        fills = self._fill_orders(working, bar)
        attached: list[Order] = []
        for fill in fills:
            self._record_fill(ledger, fill)
            self._fills.append(fill)
            managed = self._plans.get(fill.client_order_id)
            if managed is not None and ExitTag.STOP not in managed.working:
                stop = self._attach_stop(ledger, managed, bar)
                if stop is not None:
                    attached.append(stop)
        if attached:
            for fill in self._fill_orders(attached, bar):  # stop-first in the entry bar (D3)
                self._record_fill(ledger, fill)
                self._fills.append(fill)
        self._expire_one_bar_entries(ledger, working)

    def _expire_one_bar_entries(self, ledger: ExecutionLedger, tried: Sequence[Order]) -> None:
        """A premarket entry limit that had its bar is cancelled; a partial fill is kept (D4)."""
        for order in tried:
            order_id = order.intent.client_order_id
            if order_id in self._one_bar_entries:
                self._one_bar_entries.discard(order_id)
                if not ledger.order(order_id).is_terminal:
                    self._end(ledger, order_id, OrderStatus.CANCELLED)

    def _fill_orders(self, orders: Sequence[Order], bar: MarketBar) -> tuple[Fill, ...]:
        premarket = self._settings.premarket if self._premarket_bar else None
        return fill_orders(
            orders,
            bar,
            costs=premarket.costs if premarket else self._settings.costs,
            participation_pct=(
                premarket.participation_pct if premarket else self._settings.participation_pct
            ),
        )

    def _attach_stop(
        self, ledger: ExecutionLedger, managed: _ManagedPlan, bar: MarketBar
    ) -> Order | None:
        if self._premarket_bar:  # no stop orders in premarket: the stop is mental (D5)
            return None
        filled = ledger.order(managed.entry_id).filled_quantity
        desired = _Desired(ExitTag.STOP, OrderType.STOP, filled, managed.plan.stop)
        order_id = self._submit_exit(ledger, managed, desired, at=bar.open_at)
        return ledger.order(order_id) if order_id else None

    # --- Marks and latch ----------------------------------------------------------------

    def _mark(self, ledger: ExecutionLedger, bar: MarketBar) -> None:
        position = ledger.position(bar.symbol)
        if position is not None:
            adverse = bar.low if position.direction is Direction.LONG else bar.high
            ledger.mark(bar.symbol, adverse)
        snapshot = ledger.snapshot(data_stale=False)
        if not snapshot.daily_loss_latched and should_latch(
            snapshot, self._settings.costs, self._settings.limits
        ):
            ledger.latch_daily_loss()

    # --- Exits --------------------------------------------------------------------------

    def _manage_exits(self, ledger: ExecutionLedger, bar: MarketBar) -> None:
        now = self._now()
        for entry_id, managed in list(self._plans.items()):
            if managed.plan.symbol != bar.symbol:
                continue
            entry = ledger.order(entry_id)
            if not entry.is_terminal and now >= managed.plan.exit_by:
                self._end(ledger, entry_id, OrderStatus.CANCELLED)
                entry = ledger.order(entry_id)
            managed.progress, decision = step(
                managed.plan, managed.progress, self._observe(ledger, managed, entry, bar)
            )
            self._reconcile(ledger, managed, decision, bar)
            if managed.progress.status in {PlanStatus.DONE, PlanStatus.HANDED_OFF} or (
                entry.is_terminal and entry.filled_quantity == 0
            ):
                del self._plans[entry_id]

    def _observe(
        self, ledger: ExecutionLedger, managed: _ManagedPlan, entry: Order, bar: MarketBar
    ) -> Observation:
        position = ledger.position(bar.symbol)
        exit_fills = {
            tag: sum(ledger.order(order_id).filled_quantity for order_id in order_ids)
            for tag, order_ids in managed.exit_ids.items()
        }
        return Observation(
            at=self._now(),
            symbol=bar.symbol,
            mark=bar.close,
            position_direction=position.direction if position else None,
            position_quantity=position.quantity if position else 0,
            average_entry=position.average_entry if position else None,
            entry_filled=entry.filled_quantity,
            entry_done=entry.is_terminal,
            exit_fills={tag: quantity for tag, quantity in exit_fills.items() if quantity},
        )

    def _reconcile(
        self, ledger: ExecutionLedger, managed: _ManagedPlan, decision: ExitDecision, bar: MarketBar
    ) -> None:
        """Keep identical exits, cancel the rest first, then submit what is missing (D4)."""
        desired: dict[ExitTag, _Desired] = {}
        if decision.stop is not None:
            desired[ExitTag.STOP] = self._desired_stop(managed, decision.stop.quantity,
                                                       decision.stop.stop_price, bar)  # fmt: skip
            if desired[ExitTag.STOP].quantity == 0:
                del desired[ExitTag.STOP]
        for exit_order in decision.exits:
            order_type = OrderType.MARKET if exit_order.limit_price is None else OrderType.LIMIT
            desired[exit_order.tag] = _Desired(
                exit_order.tag, order_type, exit_order.quantity, exit_order.limit_price
            )
        for tag, order_id in list(managed.working.items()):
            order = ledger.order(order_id)
            if order.is_terminal:
                del managed.working[tag]
            elif tag not in desired or not _matches(order, desired[tag]):
                self._end(ledger, order_id, OrderStatus.CANCELLED)
                del managed.working[tag]
        for tag, wanted in desired.items():
            if tag not in managed.working:
                self._submit_exit(ledger, managed, wanted, at=self._now())
        if decision.stop is not None and ledger.position(managed.plan.symbol) is not None:
            ledger.move_stop(managed.plan.symbol, decision.stop.stop_price)

    def _desired_stop(
        self, managed: _ManagedPlan, quantity: int, stop: Decimal, bar: MarketBar
    ) -> _Desired:
        """Native STOP in the regular session; a mental stop in premarket (D5).

        Premarket: reaching the stop triggers it for good; while triggered, a marketable LIMIT
        close at this bar's close works from the next bar. On the open, a triggered stop closes
        at MARKET. A zero quantity means "no stop order now"."""
        long = managed.plan.direction is Direction.LONG
        premarket = self._settings.premarket if self._premarket_bar else None
        if premarket is not None and not managed.stop_triggered:
            managed.stop_triggered = bar.low <= stop if long else bar.high >= stop
        if not managed.stop_triggered:
            if premarket is not None:
                return _Desired(ExitTag.STOP, OrderType.STOP, 0, stop)
            return _Desired(ExitTag.STOP, OrderType.STOP, quantity, stop)
        if premarket is None:
            return _Desired(ExitTag.STOP, OrderType.MARKET, quantity, None)
        side = Side.SELL if long else Side.BUY
        price = marketable_limit(side, bar.close, premarket.limit_offset_bps)
        return _Desired(ExitTag.STOP, OrderType.LIMIT, quantity, price)

    def _submit_exit(
        self, ledger: ExecutionLedger, managed: _ManagedPlan, wanted: _Desired, *, at: datetime
    ) -> str | None:
        plan = managed.plan
        intent = OrderIntent(
            client_order_id=self._next_order_id(),
            symbol=plan.symbol,
            side=Side.SELL if plan.direction is Direction.LONG else Side.BUY,
            purpose=Purpose.CLOSE,
            quantity=wanted.quantity,
            order_type=wanted.order_type,
            limit_price=wanted.price if wanted.order_type is OrderType.LIMIT else None,
            stop_price=wanted.price if wanted.order_type is OrderType.STOP else None,
            stop_loss=None,
            origin=Origin.strategy(EXIT_STRATEGY_ID, plan.version),
        )
        intent = self._for_session(intent)
        assessment = self._evaluate(ledger, intent, reference_price=None, at=at)
        if not assessment.decision.is_allowed:
            return None
        self._submit(ledger, intent, assessment, at)
        managed.exit_ids.setdefault(wanted.tag, []).append(intent.client_order_id)
        managed.working[wanted.tag] = intent.client_order_id
        return intent.client_order_id

    # --- Entries ------------------------------------------------------------------------

    def _enter(self, ledger: ExecutionLedger, bar: MarketBar) -> None:
        strategy = self._strategy
        if strategy is None:
            return
        history = tuple(self._history[bar.symbol])
        for proposal in strategy.on_bar(bar, history):
            self._signals += 1
            signal = Signal(
                signal_id=f"{self._settings.run_id}-s{self._signals:05d}",
                strategy_id=strategy.strategy_id,
                strategy_version=strategy.version,
                symbol=bar.symbol,
                direction=_direction(proposal),
                decision_at=self._now(),
                data_as_of=bar.available_at,
                evidence=proposal.evidence,
            )
            self._open(
                ledger,
                bar.symbol,
                proposal,
                bar.close,
                Origin.from_signal(signal),
                strategy.version,
            )

    # --- Manual commands (replay) -------------------------------------------------------

    def submit_manual(self, symbol: str, proposal: EntryProposal) -> RiskAssessment:
        """A manual entry decided now, between bars; it fills from the next bar (D2)."""
        ledger = self._ledger
        if ledger is None or symbol not in self._last_close:
            raise ManualEntryError(f"no bar processed yet for {symbol}")
        return self._open(
            ledger, symbol, proposal, self._last_close[symbol], Origin.manual(), MANUAL_VERSION
        )

    def flatten(self, symbol: str) -> RiskAssessment:
        """Cancel the symbol's working entry and exits, then close it at market (D3)."""
        ledger = self._ledger
        position = ledger.position(symbol) if ledger is not None else None
        if ledger is None or position is None:
            raise ManualEntryError(f"no open position in {symbol}")
        for entry_id, managed in list(self._plans.items()):
            if managed.plan.symbol != symbol:
                continue
            for order_id in [entry_id, *managed.working.values()]:
                if not ledger.order(order_id).is_terminal:
                    self._end(ledger, order_id, OrderStatus.CANCELLED)
            del self._plans[entry_id]
        intent = OrderIntent(
            client_order_id=self._next_order_id(),
            symbol=symbol,
            side=Side.SELL if position.direction is Direction.LONG else Side.BUY,
            purpose=Purpose.CLOSE,
            quantity=position.quantity,
            order_type=OrderType.MARKET,
            limit_price=None,
            stop_price=None,
            stop_loss=None,
            origin=Origin.manual(),
        )
        now = self._now()
        intent = self._for_session(intent)
        assessment = self._evaluate(ledger, intent, reference_price=None, at=now)
        if assessment.decision.is_allowed:
            self._submit(ledger, intent, assessment, now)
        return assessment

    # --- Read-only views (replay) -------------------------------------------------------

    @property
    def now(self) -> datetime | None:
        return self._clock.now() if self._clock is not None else None

    def history(self, symbol: str) -> tuple[MarketBar, ...]:
        return tuple(self._history.get(symbol, ()))

    def snapshot(self) -> RiskSnapshot | None:
        return self._ledger.snapshot(data_stale=False) if self._ledger is not None else None

    def working_orders(self) -> tuple[Order, ...]:
        ledger = self._ledger
        if ledger is None:
            return ()
        orders = (ledger.order(order_id) for order_id in self._order_ids)
        return tuple(order for order in orders if not order.is_terminal)

    # --- Opening ------------------------------------------------------------------------

    def _open(
        self,
        ledger: ExecutionLedger,
        symbol: str,
        proposal: EntryProposal,
        reference_price: Decimal,
        origin: Origin,
        plan_version: str,
    ) -> RiskAssessment:
        now = self._now()
        direction = _direction(proposal)
        self._proposals += 1
        intent = OrderIntent(
            client_order_id=self._next_order_id(),
            symbol=symbol,
            side=proposal.side,
            purpose=Purpose.OPEN,
            quantity=proposal.quantity,
            order_type=proposal.order_type,
            limit_price=proposal.limit_price,
            stop_price=proposal.stop_price,
            stop_loss=proposal.stop_loss,
            origin=origin,
        )
        if proposal.exit_by <= now:
            reason = f"exit_by {proposal.exit_by.isoformat()} is not after the decision time"
            rejection = _rejection(intent, now, reason)
            self._assessments.append(rejection)
            return rejection
        translated = self._for_session(intent)
        if translated is not intent:
            self._one_bar_entries.add(intent.client_order_id)
            intent = translated
        assessment = self._evaluate(ledger, intent, reference_price=reference_price, at=now)
        if not assessment.decision.is_allowed:
            return assessment
        try:
            plan = ExitPlan(
                plan_id=intent.client_order_id,
                version=plan_version,
                symbol=symbol,
                direction=direction,
                stop=proposal.stop_loss,
                targets=proposal.targets,
                max_quantity=assessment.decision.authorised_quantity,
                exit_by=proposal.exit_by,
                breakeven=proposal.breakeven,
            )
        except InvalidExitPlanError as error:
            raise InvalidProposalError(f"{intent.client_order_id}: {error}") from error
        self._submit(ledger, intent, assessment, now)
        self._plans[intent.client_order_id] = _ManagedPlan(
            plan, intent.client_order_id, HybridProgress.start(plan)
        )
        return assessment

    # --- Shared -------------------------------------------------------------------------

    def _for_session(self, intent: OrderIntent) -> OrderIntent:
        """The order as it can be sent now: MARKET becomes a marketable LIMIT in premarket."""
        premarket = self._settings.premarket if self._premarket_bar else None
        if premarket is None or intent.order_type is not OrderType.MARKET:
            return intent
        return to_premarket(intent, self._last_close[intent.symbol], premarket)

    def _evaluate(
        self,
        ledger: ExecutionLedger,
        intent: OrderIntent,
        *,
        reference_price: Decimal | None,
        at: datetime,
    ) -> RiskAssessment:
        assessment = self._policy.evaluate(
            intent,
            ledger.snapshot(data_stale=False),
            costs=(
                self._settings.premarket.costs
                if self._premarket_bar and self._settings.premarket
                else self._settings.costs
            ),
            reference_price=reference_price,
            short_availability=self._settings.short_availability,
            decided_at=at,
        )
        self._assessments.append(assessment)
        if assessment.should_latch and not ledger.daily_loss_latched:
            ledger.latch_daily_loss()
        return assessment

    def _submit(
        self, ledger: ExecutionLedger, intent: OrderIntent, assessment: RiskAssessment, at: datetime
    ) -> None:
        order = Order.submit(intent, assessment.decision, at)
        ledger.record_submission(order, assessment)
        ledger.record_status(intent.client_order_id, OrderStatus.ACCEPTED)  # simulated ack
        self._order_ids.append(intent.client_order_id)

    def _record_equity(self, ledger: ExecutionLedger) -> None:
        snapshot = ledger.snapshot(data_stale=False)
        unrealized = ZERO
        quantity = 0
        for row in snapshot.open_positions:
            position = ledger.position(row.symbol)
            if position is not None:
                unrealized += position.unrealized(self._last_close[row.symbol])
                quantity += position.quantity
        self._equity.append(
            EquityPoint(
                at=self._now(),
                realized_net=ledger.realized_net_total,
                unrealized=unrealized,
                position_quantity=quantity,
                pending_close_quantity=sum(row.quantity for row in snapshot.pending_closes),
            )
        )

    def _end(self, ledger: ExecutionLedger, order_id: str, status: OrderStatus) -> None:
        ledger.record_status(order_id, status)
        self._ended_at[order_id] = self._now()

    def _record_fill(self, ledger: ExecutionLedger, fill: Fill) -> None:
        ledger.record_fill(fill)
        if ledger.order(fill.client_order_id).is_terminal:
            self._ended_at[fill.client_order_id] = fill.filled_at

    def _next_order_id(self) -> str:
        self._sequence += 1
        return f"{self._settings.run_id}-{self._sequence:05d}"

    def _now(self) -> datetime:
        if self._clock is None:  # set by the first processed bar
            raise RuntimeError("the clock starts with the first processed bar")
        return self._clock.now()


def _matches(order: Order, wanted: _Desired) -> bool:
    intent = order.intent
    price = intent.stop_price if wanted.order_type is OrderType.STOP else intent.limit_price
    return (
        intent.order_type is wanted.order_type
        and order.remaining_quantity == wanted.quantity
        and (wanted.order_type is OrderType.MARKET or price == wanted.price)
    )


def _rejection(intent: OrderIntent, at: datetime, reason: str) -> RiskAssessment:
    decision = RiskDecision(
        intent.client_order_id, at, Decision.REJECT, intent.quantity, 0, (reason,)
    )
    return RiskAssessment(decision, ZERO, ZERO, False, None)


def _direction(proposal: EntryProposal) -> Direction:
    return Direction.LONG if proposal.side is Side.BUY else Direction.SHORT

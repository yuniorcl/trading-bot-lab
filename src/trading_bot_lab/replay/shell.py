"""Line-based replay shell: one command per line, a text view after each (D6).

Every view starts with SIMULACIÓN. Invalid commands print a usage line and change nothing.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TextIO

from trading_bot_lab.backtest.session import ManualEntryError
from trading_bot_lab.backtest.strategy import EntryProposal, InvalidProposalError
from trading_bot_lab.domain.trading import InvalidTradingObjectError, OrderType, Side
from trading_bot_lab.hybrid.plan import BreakevenMode, Target
from trading_bot_lab.market_data.calendar import NEW_YORK
from trading_bot_lab.replay.replay import Replay, ReplayView
from trading_bot_lab.strategies.config import LowerHighShortConfig

USAGE = (
    "usage: n [k] | until HH:MM | end | long QTY STOP [SYM] | short QTY STOP [SYM] | "
    "flat [SYM] | status | save RUN | quit"
)


@dataclass(frozen=True, slots=True)
class ManualDefaults:
    targets: tuple[Target, ...]
    breakeven: BreakevenMode
    time_exit_et: time


def manual_defaults(config: LowerHighShortConfig) -> ManualDefaults:
    """Exit plan of manual entries: the strategy config's targets, breakeven and time exit."""
    exits = config.exits
    return ManualDefaults(
        targets=tuple(Target(t.r_multiple, t.fraction) for t in exits.targets),
        breakeven=BreakevenMode[exits.breakeven],
        time_exit_et=exits.time_exit_et,
    )


class ReplayShell:
    def __init__(
        self,
        replay: Replay,
        *,
        defaults: ManualDefaults,
        banner: str,
        save: Callable[[str], Path],
        out: TextIO,
    ) -> None:
        self.replay = replay
        self._defaults = defaults
        self._banner = banner
        self._save = save
        self._out = out

    def run(self, lines: TextIO) -> None:
        self._show()
        for line in lines:
            if not self.execute(line.strip()):
                break

    def execute(self, line: str) -> bool:
        """Apply one command; False when the user quits."""
        words = line.split()
        if not words:
            return True
        command, args = words[0].lower(), words[1:]
        if command in {"quit", "q", "exit"}:
            return False
        try:
            message = self._dispatch(command, args)
        except (ValueError, InvalidOperation) as error:
            message = f"{error}\n{USAGE}"
        self._show(message)
        return True

    def _dispatch(self, command: str, args: list[str]) -> str:
        if command == "n" and len(args) <= 1:
            count = int(args[0]) if args else 1
            if count < 1:
                raise ValueError("k must be at least 1")
            self.replay.step(count)
            return ""
        if command == "until" and len(args) == 1:
            self.replay.until(self._instant(args[0]))
            return ""
        if command == "end" and not args:
            self.replay.to_end()
            return ""
        if command in {"long", "short"} and len(args) in {2, 3}:
            return self._manual(command, args)
        if command == "flat" and len(args) <= 1:
            symbol = self._symbol(args[0] if args else None)
            try:
                assessment = self.replay.session.flatten(symbol)
            except ManualEntryError as error:
                return f"refused: {error}"
            return f"flatten {symbol}: {assessment.decision.decision}"
        if command == "status" and not args:
            return ""
        if command == "save" and len(args) == 1:
            return f"report written to {self._save(args[0])}"
        raise ValueError(f"unknown command: {' '.join([command, *args])}")

    def _manual(self, command: str, args: list[str]) -> str:
        quantity, stop = int(args[0]), Decimal(args[1])
        symbol = self._symbol(args[2] if len(args) == 3 else None)
        now = self.replay.session.now
        if now is None:
            return "refused: no bar processed yet"
        day = now.astimezone(NEW_YORK).date()
        try:
            proposal = EntryProposal(
                side=Side.BUY if command == "long" else Side.SELL,
                order_type=OrderType.MARKET,
                quantity=quantity,
                limit_price=None,
                stop_price=None,
                stop_loss=stop,
                targets=self._defaults.targets,
                breakeven=self._defaults.breakeven,
                exit_by=datetime.combine(day, self._defaults.time_exit_et, NEW_YORK).astimezone(
                    UTC
                ),
                evidence=(("source", "manual replay"),),
            )
            assessment = self.replay.session.submit_manual(symbol, proposal)
        except (InvalidProposalError, InvalidTradingObjectError, ManualEntryError) as error:
            return f"refused: {error}"
        decision = assessment.decision
        reasons = f" ({'; '.join(decision.reasons)})" if decision.reasons else ""
        return f"{command} {symbol}: {decision.decision} {decision.authorised_quantity}{reasons}"

    def _symbol(self, given: str | None) -> str:
        if given:
            return given.upper()
        current = self.replay.view_symbol()
        if current is None:
            raise ValueError("no symbol yet: process a bar first")
        return current

    def _instant(self, text: str) -> datetime:
        local = time.fromisoformat(text)
        upcoming = self.replay.upcoming()
        reference = upcoming.open_at if upcoming else self.replay.session.now
        if reference is None:
            raise ValueError("no bars to replay")
        day = reference.astimezone(NEW_YORK).date()
        return datetime.combine(day, local, NEW_YORK).astimezone(UTC)

    def _show(self, message: str = "") -> None:
        view = self.replay.view()
        lines = [f"SIMULACIÓN · {self._banner}", *_describe(view)]
        if message:
            lines.append(f"> {message}")
        self._out.write("\n".join(lines) + "\n\n")


def _describe(view: ReplayView) -> list[str]:
    lines = [f"bars {view.processed}/{view.total}" + (" · end of data" if view.done else "")]
    if view.at is not None:
        local = view.at.astimezone(NEW_YORK)
        lines.append(f"time {local:%Y-%m-%d %H:%M} ET ({view.at:%H:%M} UTC)")
    if view.bar is not None:
        b = view.bar
        vwap = f"{view.vwap:.4f}" if view.vwap is not None else "n/a"
        lines.append(
            f"{b.symbol} O {b.open} H {b.high} L {b.low} C {b.close} V {b.volume} · VWAP {vwap}"
        )
        lines.append("closes: " + " ".join(str(r.close) for r in view.recent))
    for p in view.positions:
        lines.append(
            f"position {p.symbol} {p.direction} {p.quantity} @ {p.average_entry:.4f} stop {p.stop}"
        )
    for o in view.working:
        price = o.intent.stop_price or o.intent.limit_price or "MKT"
        lines.append(
            f"working {o.client_order_id} {o.intent.purpose} {o.intent.side} "
            f"{o.intent.order_type} {o.remaining_quantity} @ {price}"
        )
    lines.append(f"P&L realized {view.realized_net:.2f} · unrealized {view.unrealized:.2f}")
    for a in view.new_assessments:
        d = a.decision
        reasons = f" ({'; '.join(d.reasons)})" if d.reasons else ""
        lines.append(f"risk {d.client_order_id} {d.decision} {d.authorised_quantity}{reasons}")
    for f in view.new_fills:
        lines.append(
            f"fill {f.client_order_id} {f.side} {f.quantity} @ {f.price} fees {f.commission}"
        )
    return lines

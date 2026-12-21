from enum import StrEnum


class Environment(StrEnum):
    """Execution environments of the lab.

    Simulation only. There is intentionally no LIVE member: real-money execution must
    not be representable in code. Adding one requires an ADR and explicit approval.
    """

    BACKTEST = "BACKTEST"
    REPLAY = "REPLAY"
    PAPER = "PAPER"

"""
Value Area and Initial Balance data models.

ValueArea: Result of the CME Value Area algorithm.
InitialBalance: First N minutes of session price range and extensions.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(slots=True)
class ValueArea:
    """Result of the CME Value Area computation.

    The Value Area contains the price levels where a specified
    percentage of the session's volume was traded, expanding
    symmetrically from the POC.

    Attributes:
        vah: Value Area High — upper boundary.
        val: Value Area Low — lower boundary.
        va_width: Width of the value area (VAH - VAL).
        va_volume: Total volume within the value area.
        va_percentage: Actual achieved percentage of total volume.
        target_percentage: Requested target percentage.
    """

    vah: Decimal
    val: Decimal
    va_width: Decimal
    va_volume: float
    va_percentage: float
    target_percentage: float


@dataclass
class InitialBalance:
    """Initial Balance — the price range of the first N minutes of a session.

    Used to gauge session type (trend, range, neutral) and
    compute IB extensions and overlaps.

    Attributes:
        ib_high: Highest price during the IB period.
        ib_low: Lowest price during the IB period.
        ib_range: IB high - IB low.
        ib_volume: Total volume during the IB period.
        ib_mid: Midpoint of the IB range.
        ib_minutes: Duration of the IB period in minutes.
        is_complete: True once the IB period has ended.
        extensions_above: Count of price excursions above IB high after IB.
        extensions_below: Count of price excursions below IB low after IB.
        current_ib_ratio: Current session range / IB range.
    """

    ib_high: Decimal = Decimal("0")
    ib_low: Decimal = Decimal("999999")
    ib_range: Decimal = Decimal("0")
    ib_volume: float = 0.0
    ib_mid: Decimal = Decimal("0")
    ib_minutes: int = 60
    is_complete: bool = False
    extensions_above: int = 0
    extensions_below: int = 0
    current_ib_ratio: float = 0.0

    def finalize(self) -> None:
        """Compute derived fields once IB period is complete."""
        self.ib_range = self.ib_high - self.ib_low
        self.ib_mid = (self.ib_high + self.ib_low) / 2
        self.is_complete = True

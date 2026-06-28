"""
Point of Control (POC) and Naked/Virgin POC data models.

POCData: Current session POC with developing history and migration metrics.
NakedPOC: A prior session's POC that has not been revisited by price.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, date
from decimal import Decimal
from typing import List, Optional, Tuple

from volume_profile.config import NakedPOCStatus


@dataclass
class POCData:
    """Point of Control — the price level with the highest volume.

    Tracks the current POC along with its developing history,
    migration direction, velocity, and persistence.

    Attributes:
        price: Current POC price level.
        volume: Volume at the POC level.
        history: Time series of developing POC values [(timestamp, price), ...].
        migration: Net POC movement: current - initial (in price units).
        velocity: Rate of POC change (ticks per minute, computed from history).
        persistence: How long the POC has been at its current level (in updates).
        previous_price: The POC price before the most recent shift.
    """

    price: Decimal = Decimal("0")
    volume: float = 0.0
    history: List[Tuple[datetime, Decimal]] = field(default_factory=list)
    migration: Decimal = Decimal("0")
    velocity: float = 0.0
    persistence: int = 0
    previous_price: Optional[Decimal] = None

    @property
    def has_shifted(self) -> bool:
        """True if POC has moved from its initial position."""
        if not self.history:
            return False
        return self.price != self.history[0][1]

    @property
    def shift_count(self) -> int:
        """Number of times the POC has changed levels."""
        if len(self.history) < 2:
            return 0
        count = 0
        for i in range(1, len(self.history)):
            if self.history[i][1] != self.history[i - 1][1]:
                count += 1
        return count


@dataclass(slots=True)
class NakedPOC:
    """A prior session's POC that has not been revisited by current price.

    Naked POCs are important support/resistance levels. They are
    invalidated ("broken") when price trades through the level.
    Virgin POCs are a stricter variant that have never been touched at all.

    Attributes:
        price: The POC price level.
        session_date: Date of the session that produced this POC.
        creation_timestamp: Exact time when the session ended and POC was finalized.
        age_days: Number of calendar days since creation.
        distance_from_current: Current price - this POC price (signed).
        status: "active", "tested" (touched but held), or "broken" (invalidated).
        tested_count: Number of times price has touched without breaking.
        is_virgin: True if this POC has never been touched at all (stricter than naked).
    """

    price: Decimal
    session_date: date
    creation_timestamp: datetime
    age_days: int = 0
    distance_from_current: Decimal = Decimal("0")
    status: NakedPOCStatus = NakedPOCStatus.ACTIVE
    tested_count: int = 0
    is_virgin: bool = True

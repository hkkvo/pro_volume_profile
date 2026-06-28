"""
TPO (Time Price Opportunity) data model.

Classic Market Profile concept: tracks time-at-price using
letter-labeled periods (A, B, C, ... for each 30-minute block).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional


@dataclass
class TPOData:
    """Time Price Opportunity data for a single price level.

    TPO measures how many time periods visited a price level,
    providing a time-based complement to the volume histogram.

    Attributes:
        price: The price level.
        tpo_count: Number of distinct time periods that visited this level.
        time_periods: List of TPO period labels (e.g., ["A", "B", "D"]).
        first_visit: Timestamp of first visit to this level.
        last_visit: Timestamp of most recent visit.
        total_time_at_price: Duration from first to last visit.
    """

    price: Decimal = Decimal("0")
    tpo_count: int = 0
    time_periods: List[str] = field(default_factory=list)
    first_visit: Optional[datetime] = None
    last_visit: Optional[datetime] = None

    @property
    def total_time_at_price(self) -> Optional[timedelta]:
        """Duration from first visit to last visit at this price level."""
        if self.first_visit and self.last_visit:
            return self.last_visit - self.first_visit
        return None

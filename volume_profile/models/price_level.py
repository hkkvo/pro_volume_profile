"""
Price level data model for the Volume Profile Engine.

Represents a single price level in the volume histogram with
all associated metrics (volume, delta, TPO).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional


@dataclass
class PriceLevel:
    """A single price level in the volume profile histogram.

    Aggregates volume, delta, and TPO data at one tick-level price.

    Attributes:
        price: The price level (quantized to tick boundary).
        volume: Total accumulated volume at this level.
        buy_volume: Buy-side volume (if aggressor side available).
        sell_volume: Sell-side volume (if aggressor side available).
        delta: Net delta (buy_volume - sell_volume).
        tpo_count: Number of time periods that visited this level.
        tpo_periods: List of TPO period labels (e.g., ["A", "B", "D"]).
        first_trade_time: Timestamp of first trade at this level.
        last_trade_time: Timestamp of last trade at this level.
        trade_count: Number of individual trades at this level.
    """

    price: Decimal
    volume: float = 0.0
    buy_volume: float = 0.0
    sell_volume: float = 0.0
    delta: float = 0.0
    tpo_count: int = 0
    tpo_periods: List[str] = field(default_factory=list)
    first_trade_time: Optional[datetime] = None
    last_trade_time: Optional[datetime] = None
    trade_count: int = 0

    def add_volume(self, volume: float, side: Optional[str] = None) -> None:
        """Incrementally add volume to this level.

        Args:
            volume: Volume to add.
            side: Optional "buy" or "sell" for delta tracking.
        """
        self.volume += volume
        self.trade_count += 1

        if side == "buy":
            self.buy_volume += volume
            self.delta += volume
        elif side == "sell":
            self.sell_volume += volume
            self.delta -= volume

    def add_tpo(self, label: str) -> None:
        """Record a TPO period visit at this level.

        Args:
            label: TPO period label (e.g., "A", "B").
                   Only added if not already present for this level.
        """
        if label not in self.tpo_periods:
            self.tpo_periods.append(label)
            self.tpo_count += 1

    def update_timestamps(self, timestamp: datetime) -> None:
        """Update first/last trade timestamps.

        Args:
            timestamp: Timestamp of the current trade.
        """
        if self.first_trade_time is None:
            self.first_trade_time = timestamp
        self.last_trade_time = timestamp

    @property
    def time_at_price(self) -> Optional[timedelta]:
        """Total time span from first to last trade at this level."""
        if self.first_trade_time and self.last_trade_time:
            return self.last_trade_time - self.first_trade_time
        return None

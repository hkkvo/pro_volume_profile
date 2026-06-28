"""
OHLCV candle data model for the Volume Profile Engine.

Used when tick data is unavailable and volume must be distributed
across price levels using one of the distribution models.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(slots=True)
class Candle:
    """A single OHLCV candle bar.

    Attributes:
        timestamp: Candle open time (UTC-aware datetime).
        open: Opening price.
        high: Highest price during the period.
        low: Lowest price during the period.
        close: Closing price.
        volume: Total volume traded during the period.
    """

    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: float

    @property
    def typical_price(self) -> Decimal:
        """Typical Price = (High + Low + Close) / 3"""
        return (self.high + self.low + self.close) / 3

    @property
    def median_price(self) -> Decimal:
        """Median Price = (High + Low) / 2"""
        return (self.high + self.low) / 2

    @property
    def body_high(self) -> Decimal:
        """Upper bound of the candle body."""
        return max(self.open, self.close)

    @property
    def body_low(self) -> Decimal:
        """Lower bound of the candle body."""
        return min(self.open, self.close)

    @property
    def body_size(self) -> Decimal:
        """Absolute size of the candle body."""
        return abs(self.close - self.open)

    @property
    def range_size(self) -> Decimal:
        """Full candle range (High - Low)."""
        return self.high - self.low

    @property
    def upper_wick(self) -> Decimal:
        """Upper wick size (High - body_high)."""
        return self.high - self.body_high

    @property
    def lower_wick(self) -> Decimal:
        """Lower wick size (body_low - Low)."""
        return self.body_low - self.low

    @property
    def is_bullish(self) -> bool:
        """True if close > open."""
        return self.close > self.open

    @property
    def is_bearish(self) -> bool:
        """True if close < open."""
        return self.close < self.open

    @property
    def is_doji(self) -> bool:
        """True if body size is zero (open == close)."""
        return self.open == self.close

    @property
    def body_position_ratio(self) -> float:
        """Position of close within the candle range.

        Returns:
            (Close - Low) / (High - Low), or 0.5 if range is zero.
            Values > 0.6 indicate bullish, < 0.4 indicate bearish.
        """
        if self.range_size == 0:
            return 0.5
        return float((self.close - self.low) / self.range_size)

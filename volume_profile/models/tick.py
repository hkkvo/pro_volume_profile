"""
Tick data models for the Volume Profile Engine.

Handles both bid/ask quote ticks (the actual EURUSD data format)
and normalized trade ticks used internally by the engine.

The QuoteTick → TradeTick conversion is controlled by TickDataMode
in the config, supporting mid-price, bid-side, and ask-side profiles.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional


@dataclass(slots=True)
class QuoteTick:
    """A single bid/ask quote tick as received from the data feed.

    This matches the actual EURUSD tick data format:
        timestamp (epoch ms), askPrice, bidPrice, askVolume, bidVolume

    Attributes:
        timestamp_ms: Unix epoch timestamp in milliseconds.
        ask_price: Best ask (offer) price.
        bid_price: Best bid price.
        ask_volume: Volume available at ask.
        bid_volume: Volume available at bid.
    """

    timestamp_ms: int
    ask_price: Decimal
    bid_price: Decimal
    ask_volume: float
    bid_volume: float

    @property
    def mid_price(self) -> Decimal:
        """Midpoint of bid and ask prices."""
        return (self.ask_price + self.bid_price) / 2

    @property
    def spread(self) -> Decimal:
        """Bid-ask spread."""
        return self.ask_price - self.bid_price

    @property
    def timestamp(self) -> datetime:
        """Convert epoch milliseconds to UTC datetime."""
        return datetime.fromtimestamp(self.timestamp_ms / 1000.0, tz=timezone.utc)

    def to_trade_tick(self, mode: str = "mid") -> TradeTick:
        """Convert to a normalized TradeTick based on the selected mode.

        Args:
            mode: One of "mid", "bid", "ask".
                  - "mid": price = (ask + bid) / 2, volume = (ask_vol + bid_vol) / 2
                  - "bid": price = bid_price, volume = bid_volume
                  - "ask": price = ask_price, volume = ask_volume

        Returns:
            A TradeTick with the selected price and volume.
        """
        ts = self.timestamp

        if mode == "bid":
            return TradeTick(
                timestamp=ts,
                price=self.bid_price,
                volume=self.bid_volume,
                side="buy",  # bid-side represents buying interest
            )
        elif mode == "ask":
            return TradeTick(
                timestamp=ts,
                price=self.ask_price,
                volume=self.ask_volume,
                side="sell",  # ask-side represents selling interest
            )
        else:  # "mid"
            return TradeTick(
                timestamp=ts,
                price=self.mid_price,
                volume=(self.ask_volume + self.bid_volume) / 2.0,
                side=None,
            )


@dataclass(slots=True)
class TradeTick:
    """A normalized single-price trade tick used internally by the engine.

    All engine components work with TradeTick, regardless of whether
    the original data was bid/ask quotes or direct trade data.

    Attributes:
        timestamp: UTC-aware datetime of the trade.
        price: Trade price (Decimal for tick-level precision).
        volume: Trade volume.
        side: Optional aggressor side ("buy" or "sell") for delta computation.
    """

    timestamp: datetime
    price: Decimal
    volume: float
    side: Optional[str] = None

    @property
    def is_buy(self) -> bool:
        """True if this is a buy-side (aggressor) trade."""
        return self.side == "buy"

    @property
    def is_sell(self) -> bool:
        """True if this is a sell-side (aggressor) trade."""
        return self.side == "sell"

    @property
    def has_side(self) -> bool:
        """True if aggressor side information is available."""
        return self.side is not None

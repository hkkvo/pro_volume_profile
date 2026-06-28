"""
Delta Engine for the Volume Profile Engine.

Computes bid/ask delta profile from quote tick data.
Delta = buying pressure - selling pressure at each price level.

For bid/ask data (no aggressor side), delta is inferred:
    - Volume at ask price → selling pressure (offers being hit)
    - Volume at bid price → buying pressure (bids being lifted)
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class DeltaEngine:
    """Tracks delta (buy - sell volume) per price level.

    For bid/ask quote data, delta is computed as:
        delta = bid_volume - ask_volume
    (Higher bid volume = more buying pressure = positive delta)

    Cumulative delta tracks the running total across all levels.

    Complexity:
        update: O(1)
        get_delta: O(1)
    """

    def __init__(self, bucket_engine: PriceBucketEngine) -> None:
        """Initialize the Delta Engine.

        Args:
            bucket_engine: For price quantization.
        """
        self._bucket_engine = bucket_engine
        self._cumulative_delta: float = 0.0
        self._delta_at_level: dict = {}  # price → net delta

    def update_from_quote(
        self,
        ask_price: Decimal,
        bid_price: Decimal,
        ask_volume: float,
        bid_volume: float,
    ) -> None:
        """Update delta from bid/ask quote data.

        Convention: Positive delta = buying pressure.
            - bid_volume contributes positive delta (buying interest at bid)
            - ask_volume contributes negative delta (selling interest at ask)

        Args:
            ask_price: Ask (offer) price.
            bid_price: Bid price.
            ask_volume: Volume at ask.
            bid_volume: Volume at bid.

        Complexity: O(1).
        """
        # Delta at bid price (buying pressure)
        bid_q = self._bucket_engine.quantize(bid_price)
        self._delta_at_level[bid_q] = self._delta_at_level.get(bid_q, 0.0) + bid_volume

        # Delta at ask price (selling pressure — negative)
        ask_q = self._bucket_engine.quantize(ask_price)
        self._delta_at_level[ask_q] = self._delta_at_level.get(ask_q, 0.0) - ask_volume

        # Cumulative: net of bid - ask
        tick_delta = bid_volume - ask_volume
        self._cumulative_delta += tick_delta

    def update_from_trade(
        self,
        price: Decimal,
        volume: float,
        side: Optional[str] = None,
    ) -> None:
        """Update delta from a trade with known aggressor side.

        Args:
            price: Trade price.
            volume: Trade volume.
            side: "buy" or "sell".

        Complexity: O(1).
        """
        if side is None:
            return

        quantized = self._bucket_engine.quantize(price)
        if side == "buy":
            self._delta_at_level[quantized] = (
                self._delta_at_level.get(quantized, 0.0) + volume
            )
            self._cumulative_delta += volume
        elif side == "sell":
            self._delta_at_level[quantized] = (
                self._delta_at_level.get(quantized, 0.0) - volume
            )
            self._cumulative_delta -= volume

    def get_delta(self, price: Decimal) -> float:
        """Get net delta at a specific price level.

        Args:
            price: The price level.

        Returns:
            Net delta (positive = buying pressure).
        """
        quantized = self._bucket_engine.quantize(price)
        return self._delta_at_level.get(quantized, 0.0)

    @property
    def cumulative_delta(self) -> float:
        """Cumulative session delta (positive = net buying)."""
        return self._cumulative_delta

    def get_delta_at_poc(self, poc_price: Optional[Decimal]) -> float:
        """Get delta at the POC price level.

        Args:
            poc_price: The POC price.

        Returns:
            Delta at POC, or 0.0 if POC is None.
        """
        if poc_price is None:
            return 0.0
        return self.get_delta(poc_price)

    def reset(self) -> None:
        """Reset for a new session."""
        self._cumulative_delta = 0.0
        self._delta_at_level.clear()

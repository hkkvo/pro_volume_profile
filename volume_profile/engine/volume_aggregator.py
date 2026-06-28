"""
Volume Aggregator for the Volume Profile Engine.

Maintains the core histogram: Price (Decimal) → Accumulated Volume.
Tracks POC (max volume price) incrementally — no scanning needed.
Optionally tracks delta (buy - sell volume per level).

Uses SortedDict for ordered price-level iteration (required by
Value Area and HVN/LVN engines).

All updates are O(1) amortized (SortedDict uses O(log n) for inserts).
"""

from __future__ import annotations

import threading
from decimal import Decimal
from typing import Dict, Optional, Tuple

from sortedcontainers import SortedDict

from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class VolumeAggregator:
    """Incremental volume histogram with O(1) POC tracking.

    Core data structure of the Volume Profile Engine. Every tick
    flows through here to update the histogram.

    Thread Safety:
        Single-writer / multiple-reader model.
        Write operations (add) acquire an RLock.
        Read operations (get, snapshot) return copies for thread safety.

    Attributes:
        bucket_engine: The PriceBucketEngine for price quantization.

    Complexity:
        add: O(log n) amortized (SortedDict insert)
        get: O(log n) (SortedDict lookup)
        max_volume_price: O(1) (tracked incrementally)
        snapshot: O(n) (copy)
    """

    def __init__(self, bucket_engine: PriceBucketEngine) -> None:
        """Initialize the volume aggregator.

        Args:
            bucket_engine: PriceBucketEngine for price quantization.
        """
        self.bucket_engine = bucket_engine

        # Core histogram: price → accumulated volume
        self._histogram: SortedDict = SortedDict()

        # Delta histogram: price → net delta (buy_vol - sell_vol)
        self._delta: SortedDict = SortedDict()

        # Incrementally tracked aggregates
        self._total_volume: float = 0.0
        self._max_volume: float = 0.0
        self._max_volume_price: Optional[Decimal] = None
        self._level_count: int = 0

        # Track price range
        self._price_high: Optional[Decimal] = None
        self._price_low: Optional[Decimal] = None

        # Thread safety
        self._lock = threading.RLock()

    def add(
        self,
        price: Decimal,
        volume: float,
        side: Optional[str] = None,
    ) -> None:
        """Add volume at a price level.

        The price is quantized to the nearest tick boundary before
        insertion. The POC (max volume price) is updated incrementally.

        Args:
            price: Trade price (will be quantized).
            volume: Volume to add.
            side: Optional "buy" or "sell" for delta tracking.

        Complexity: O(log n) amortized due to SortedDict insert.
        """
        if volume <= 0:
            return

        quantized = self.bucket_engine.quantize(price)

        with self._lock:
            # Update histogram
            current = self._histogram.get(quantized, 0.0)
            new_volume = current + volume
            self._histogram[quantized] = new_volume

            # Track total
            self._total_volume += volume

            # Track level count (new level added)
            if current == 0.0:
                self._level_count += 1

            # Update POC incrementally — O(1)
            if new_volume > self._max_volume:
                self._max_volume = new_volume
                self._max_volume_price = quantized

            # Update price range
            if self._price_high is None or quantized > self._price_high:
                self._price_high = quantized
            if self._price_low is None or quantized < self._price_low:
                self._price_low = quantized

            # Update delta if side is provided
            if side is not None:
                current_delta = self._delta.get(quantized, 0.0)
                if side == "buy":
                    self._delta[quantized] = current_delta + volume
                elif side == "sell":
                    self._delta[quantized] = current_delta - volume

    def get(self, price: Decimal) -> float:
        """Get volume at a specific price level.

        Args:
            price: The price level (will be quantized).

        Returns:
            Accumulated volume at that level, or 0.0 if no trades.

        Complexity: O(log n).
        """
        quantized = self.bucket_engine.quantize(price)
        return self._histogram.get(quantized, 0.0)

    def get_delta(self, price: Decimal) -> float:
        """Get net delta at a specific price level.

        Args:
            price: The price level (will be quantized).

        Returns:
            Net delta (buy_vol - sell_vol), or 0.0 if no data.
        """
        quantized = self.bucket_engine.quantize(price)
        return self._delta.get(quantized, 0.0)

    @property
    def total_volume(self) -> float:
        """Total accumulated volume across all levels. O(1)."""
        return self._total_volume

    @property
    def max_volume(self) -> float:
        """Maximum volume at any single level (POC volume). O(1)."""
        return self._max_volume

    @property
    def max_volume_price(self) -> Optional[Decimal]:
        """Price at the maximum volume level (POC price). O(1)."""
        return self._max_volume_price

    @property
    def level_count(self) -> int:
        """Number of price levels with non-zero volume. O(1)."""
        return self._level_count

    @property
    def price_range(self) -> Optional[Tuple[Decimal, Decimal]]:
        """(lowest_price, highest_price) with non-zero volume, or None."""
        if self._price_low is None or self._price_high is None:
            return None
        return (self._price_low, self._price_high)

    @property
    def is_empty(self) -> bool:
        """True if no volume has been added."""
        return self._total_volume == 0.0

    def histogram_items(self):
        """Iterate over (price, volume) pairs in price order.

        Returns:
            Iterator of (Decimal, float) tuples sorted by price ascending.

        Complexity: O(n) total iteration.
        """
        return self._histogram.items()

    def histogram_values(self):
        """Iterate over volume values in price order.

        Returns:
            Iterator of float values sorted by price ascending.
        """
        return self._histogram.values()

    def histogram_keys(self):
        """Iterate over price levels in sorted order.

        Returns:
            Iterator of Decimal prices sorted ascending.
        """
        return self._histogram.keys()

    def snapshot(self) -> SortedDict:
        """Return a thread-safe copy of the histogram.

        Returns:
            A copy of the internal SortedDict.

        Complexity: O(n).
        """
        with self._lock:
            return SortedDict(self._histogram)

    def delta_snapshot(self) -> SortedDict:
        """Return a thread-safe copy of the delta histogram.

        Returns:
            A copy of the internal delta SortedDict.
        """
        with self._lock:
            return SortedDict(self._delta)

    def volume_above(self, price: Decimal) -> float:
        """Total volume at price levels strictly above the given price.

        Args:
            price: The reference price.

        Returns:
            Sum of volumes above this price.

        Complexity: O(k) where k = levels above price.
        """
        total = 0.0
        for p, v in self._histogram.items():
            if p > price:
                total += v
        return total

    def volume_below(self, price: Decimal) -> float:
        """Total volume at price levels strictly below the given price.

        Args:
            price: The reference price.

        Returns:
            Sum of volumes below this price.

        Complexity: O(k) where k = levels below price.
        """
        total = 0.0
        for p, v in self._histogram.items():
            if p < price:
                total += v
        return total

    def reset(self) -> None:
        """Reset the aggregator to empty state.

        Used at session boundaries.
        """
        with self._lock:
            self._histogram.clear()
            self._delta.clear()
            self._total_volume = 0.0
            self._max_volume = 0.0
            self._max_volume_price = None
            self._level_count = 0
            self._price_high = None
            self._price_low = None

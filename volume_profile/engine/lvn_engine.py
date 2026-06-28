"""
LVN (Low Volume Node) detection engine.

Detects local minima (valleys) in the volume histogram.
LVNs represent thin price areas where the market moved quickly,
often acting as potential breakout/breakdown zones.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.models.nodes import HVN, LVN


class LVNEngine:
    """Detects Low Volume Nodes in the volume histogram.

    Algorithm:
        1. Find local minima (valleys) in the volume histogram.
        2. Filter by max_volume_threshold (% of POC volume).
        3. Compute depth, width, and positional metrics.
        4. Determine if each LVN sits between two HVNs.

    Complexity: O(n) where n = number of price levels.

    LVN Significance:
        - Deeper LVNs (lower depth value) = more significant.
        - LVNs between two HVNs indicate potential double distribution.
        - Wider LVNs = less likely to be revisited.
    """

    def __init__(
        self,
        max_volume_pct: float = 0.20,
        min_distance: int = 5,
    ) -> None:
        """Initialize the LVN Engine.

        Args:
            max_volume_pct: Max volume as fraction of POC volume to qualify as LVN.
            min_distance: Minimum ticks between detected LVN valleys.
        """
        self.max_volume_pct = max_volume_pct
        self.min_distance = min_distance

    def detect(
        self,
        aggregator: VolumeAggregator,
        bucket_engine: PriceBucketEngine,
        poc_price: Optional[Decimal] = None,
        hvns: Optional[List[HVN]] = None,
    ) -> List[LVN]:
        """Detect LVNs in the current histogram.

        Args:
            aggregator: VolumeAggregator with the histogram data.
            bucket_engine: For distance computation.
            poc_price: POC price for distance calculations.
            hvns: List of detected HVNs (for between_hvns detection).

        Returns:
            List of LVN objects sorted by depth (deepest first).

        Complexity: O(n) where n = number of price levels.
        """
        if aggregator.is_empty:
            return []

        poc_vol = aggregator.max_volume
        if poc_vol <= 0:
            return []

        poc = poc_price or aggregator.max_volume_price

        # Extract prices and volumes
        prices = list(aggregator.histogram_keys())
        volumes = [aggregator.get(p) for p in prices]
        n = len(prices)

        if n < 3:
            return []

        # Compute average volume for depth calculation
        avg_vol = aggregator.total_volume / n if n > 0 else 0.0
        volume_threshold = poc_vol * self.max_volume_pct

        # Find local minima
        valley_indices = self._find_valleys(volumes, self.min_distance)

        lvns = []
        for idx in valley_indices:
            vol = volumes[idx]

            # Volume threshold check
            if vol > volume_threshold:
                continue

            # Compute depth: 1.0 - (volume / avg_volume)
            depth = 1.0 - (vol / avg_vol) if avg_vol > 0 else 0.0
            depth = max(0.0, min(1.0, depth))  # Clamp to [0, 1]

            # Compute width (contiguous low-volume levels)
            width = self._compute_valley_width(volumes, idx, volume_threshold)

            # Distance from POC
            dist = 0
            if poc is not None:
                dist = abs(bucket_engine.distance(poc, prices[idx]))

            # Check if between two HVNs
            between = False
            if hvns and len(hvns) >= 2:
                between = self._is_between_hvns(prices[idx], hvns)

            lvns.append(LVN(
                price=prices[idx],
                volume=vol,
                depth=depth,
                width=width,
                distance_from_poc=dist,
                between_hvns=between,
            ))

        # Sort by depth (deepest first — most significant)
        lvns.sort(key=lambda l: l.depth, reverse=True)

        return lvns

    def _find_valleys(self, values: List[float], min_distance: int) -> List[int]:
        """Find local minima indices in a list of values.

        A local minimum is a value strictly less than both neighbors.

        Args:
            values: List of float values.
            min_distance: Minimum index distance between valleys.

        Returns:
            List of valley indices, sorted by index.
        """
        n = len(values)
        if n < 3:
            return []

        candidates = []
        for i in range(1, n - 1):
            if values[i] < values[i - 1] and values[i] < values[i + 1]:
                candidates.append(i)

        if not candidates:
            return []

        # Filter by min_distance: keep deepest valley within each window
        candidates.sort(key=lambda i: values[i])  # Sort by volume ascending (deepest first)
        selected = []

        for idx in candidates:
            too_close = False
            for sel in selected:
                if abs(idx - sel) < min_distance:
                    too_close = True
                    break
            if not too_close:
                selected.append(idx)

        selected.sort()
        return selected

    def _compute_valley_width(
        self, values: List[float], valley_idx: int, threshold: float
    ) -> int:
        """Compute width of a valley (contiguous levels below threshold).

        Args:
            values: Volume values.
            valley_idx: Index of the valley.
            threshold: Volume threshold for "low volume".

        Returns:
            Number of contiguous levels below threshold around the valley.
        """
        width = 1

        # Expand left
        i = valley_idx - 1
        while i >= 0 and values[i] <= threshold:
            width += 1
            i -= 1

        # Expand right
        i = valley_idx + 1
        while i < len(values) and values[i] <= threshold:
            width += 1
            i += 1

        return width

    @staticmethod
    def _is_between_hvns(price: Decimal, hvns: List[HVN]) -> bool:
        """Check if a price level sits between two HVN peaks.

        Args:
            price: The LVN price to check.
            hvns: List of detected HVNs.

        Returns:
            True if there's at least one HVN above and one below this price.
        """
        has_above = any(h.price > price for h in hvns)
        has_below = any(h.price < price for h in hvns)
        return has_above and has_below

    def reset(self) -> None:
        """Reset for a new session (no persistent state for LVN)."""
        pass

"""
Value Area Engine for the Volume Profile Engine.

Implements the standard CME Group Value Area algorithm:
    1. Start at POC price level.
    2. Compare volume of 2 levels above VA boundary vs 2 levels below.
    3. Add the side with greater volume.
    4. Tie-break: add upward side first.
    5. Stop when cumulative volume ≥ target percentage of total volume.

Default target: 70% (Volume Profile convention).
Also supports: 68.2% (one standard deviation, Market Profile convention).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from sortedcontainers import SortedDict

from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.models.value_area import ValueArea


class ValueAreaEngine:
    """Computes the Value Area using the CME Group algorithm.

    The Value Area is the contiguous price range around the POC
    where a specified percentage of total volume was traded.

    Algorithm (CME Standard):
        1. Start with just the POC level in the Value Area.
        2. Look at the two price levels immediately above the current
           Value Area High (VA High) and the two levels immediately
           below the current Value Area Low (VA Low).
        3. Whichever pair has the greater combined volume gets added.
        4. If volumes are equal, add the upward pair first.
        5. If only one level remains on a side (near range boundary),
           use just that one level.
        6. Repeat until cumulative VA volume ≥ target_pct × total_volume.

    Complexity:
        compute: O(k) where k = number of levels in the Value Area.
        Typical k is much smaller than total levels n.

    References:
        CME Group. "Market Profile®: An Introduction."
    """

    def __init__(self, target_pct: float = 0.70) -> None:
        """Initialize the Value Area Engine.

        Args:
            target_pct: Target value area percentage (0.0–1.0).
                        Default 0.70 (Volume Profile convention).
        """
        self.target_pct = target_pct

    def compute(
        self,
        aggregator: VolumeAggregator,
        poc_price: Optional[Decimal] = None,
        target_pct: Optional[float] = None,
    ) -> Optional[ValueArea]:
        """Compute the Value Area from the current histogram.

        Args:
            aggregator: The VolumeAggregator containing the histogram.
            poc_price: The POC price level. If None, uses aggregator's max_volume_price.
            target_pct: Override the default target percentage.

        Returns:
            ValueArea object, or None if the histogram is empty.

        Complexity: O(k) where k = levels in the Value Area.

        Edge Cases:
            - Empty histogram: returns None.
            - Single level: returns that level as both VAH and VAL.
            - POC at extreme: expands only in available direction.
        """
        if aggregator.is_empty:
            return None

        target = target_pct if target_pct is not None else self.target_pct
        total_volume = aggregator.total_volume

        if total_volume <= 0:
            return None

        target_volume = total_volume * target

        # Get the sorted price levels as a list for indexed access
        histogram = aggregator.snapshot()
        prices = list(histogram.keys())
        n = len(prices)

        if n == 0:
            return None

        # Find POC index
        poc = poc_price if poc_price is not None else aggregator.max_volume_price
        if poc is None:
            return None

        poc_idx = self._find_nearest_index(prices, poc)

        # Initialize VA with just the POC level
        va_high_idx = poc_idx
        va_low_idx = poc_idx
        va_volume = histogram[prices[poc_idx]]

        # Expand until target reached
        while va_volume < target_volume:
            # Check if we can expand in either direction
            can_expand_up = va_high_idx < n - 1
            can_expand_down = va_low_idx > 0

            if not can_expand_up and not can_expand_down:
                break  # Reached both extremes

            # Calculate volume for 2 levels above
            up_volume = 0.0
            up_count = 0
            if can_expand_up:
                idx1 = va_high_idx + 1
                up_volume += histogram[prices[idx1]]
                up_count = 1
                if idx1 + 1 < n:
                    up_volume += histogram[prices[idx1 + 1]]
                    up_count = 2

            # Calculate volume for 2 levels below
            down_volume = 0.0
            down_count = 0
            if can_expand_down:
                idx1 = va_low_idx - 1
                down_volume += histogram[prices[idx1]]
                down_count = 1
                if idx1 - 1 >= 0:
                    down_volume += histogram[prices[idx1 - 1]]
                    down_count = 2

            # Decide which side to add
            if not can_expand_down:
                # Can only go up
                va_high_idx += up_count
                va_volume += up_volume
            elif not can_expand_up:
                # Can only go down
                va_low_idx -= down_count
                va_volume += down_volume
            elif up_volume >= down_volume:
                # Up side wins (tie-break: up first)
                va_high_idx += up_count
                va_volume += up_volume
            else:
                # Down side wins
                va_low_idx -= down_count
                va_volume += down_volume

        vah = prices[va_high_idx]
        val = prices[va_low_idx]

        return ValueArea(
            vah=vah,
            val=val,
            va_width=vah - val,
            va_volume=va_volume,
            va_percentage=va_volume / total_volume if total_volume > 0 else 0.0,
            target_percentage=target,
        )

    @staticmethod
    def _find_nearest_index(prices: list, target: Decimal) -> int:
        """Find the index of the price nearest to target using binary search.

        Args:
            prices: Sorted list of Decimal prices.
            target: The target price to find.

        Returns:
            Index of the nearest price in the list.

        Complexity: O(log n).
        """
        if not prices:
            return 0

        # Binary search
        lo, hi = 0, len(prices) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if prices[mid] < target:
                lo = mid + 1
            elif prices[mid] > target:
                hi = mid
            else:
                return mid  # Exact match

        # Check neighbors for closest
        if lo > 0 and abs(prices[lo - 1] - target) < abs(prices[lo] - target):
            return lo - 1
        return lo

    @staticmethod
    def compute_overlap(va1: ValueArea, va2: ValueArea) -> float:
        """Compute the percentage overlap between two Value Areas.

        Args:
            va1: First Value Area.
            va2: Second Value Area.

        Returns:
            Overlap as a fraction of the smaller VA's width (0.0–1.0).
            0.0 if no overlap.
        """
        overlap_low = max(va1.val, va2.val)
        overlap_high = min(va1.vah, va2.vah)

        if overlap_high <= overlap_low:
            return 0.0

        overlap_width = overlap_high - overlap_low
        smaller_width = min(va1.va_width, va2.va_width)

        if smaller_width <= 0:
            return 0.0

        return float(overlap_width / smaller_width)

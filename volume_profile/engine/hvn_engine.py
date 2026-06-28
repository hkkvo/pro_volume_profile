"""
HVN (High Volume Node) detection engine.

Detects local maxima (peaks) in the volume histogram using
peak detection with configurable prominence and distance parameters.

HVNs represent price levels where significant volume accumulated,
acting as potential support/resistance zones.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.models.nodes import HVN


class HVNEngine:
    """Detects High Volume Nodes in the volume histogram.

    Algorithm:
        1. Extract volume values from the sorted histogram.
        2. Find local maxima using peak detection with:
           - min_prominence: minimum peak height above neighbors (as % of POC vol)
           - min_distance: minimum ticks between peaks
        3. Filter peaks below min_volume_threshold (% of POC vol).
        4. Merge nearby peaks within merge_distance ticks.
        5. Compute strength, width, and distance metrics for each HVN.

    Complexity: O(n) where n = number of price levels in histogram.
                Called periodically (every N updates), not per-tick.

    Note: Peak detection is implemented from scratch to avoid
          scipy dependency in the core engine. For production use,
          scipy.signal.find_peaks can be substituted for better performance.
    """

    def __init__(
        self,
        min_prominence: float = 0.15,
        min_distance: int = 5,
        merge_distance: int = 3,
        min_volume_pct: float = 0.40,
    ) -> None:
        """Initialize the HVN Engine.

        Args:
            min_prominence: Minimum prominence as fraction of POC volume.
            min_distance: Minimum ticks between detected peaks.
            merge_distance: Merge peaks within this many ticks.
            min_volume_pct: Minimum volume as fraction of POC volume.
        """
        self.min_prominence = min_prominence
        self.min_distance = min_distance
        self.merge_distance = merge_distance
        self.min_volume_pct = min_volume_pct
        self._previous_hvns: List[HVN] = []

    def detect(
        self,
        aggregator: VolumeAggregator,
        bucket_engine: PriceBucketEngine,
        poc_price: Optional[Decimal] = None,
    ) -> List[HVN]:
        """Detect HVNs in the current histogram.

        Args:
            aggregator: VolumeAggregator with the histogram data.
            bucket_engine: For distance computation.
            poc_price: POC price for distance and strength calculations.

        Returns:
            List of HVN objects sorted by strength (strongest first).

        Complexity: O(n) where n = number of price levels.
        """
        if aggregator.is_empty:
            return []

        poc_vol = aggregator.max_volume
        if poc_vol <= 0:
            return []

        poc = poc_price or aggregator.max_volume_price

        # Extract prices and volumes as parallel lists
        prices = list(aggregator.histogram_keys())
        volumes = [aggregator.get(p) for p in prices]
        n = len(prices)

        if n < 3:
            # Too few levels for meaningful peak detection
            return []

        # Find local maxima
        peak_indices = self._find_peaks(volumes, self.min_distance)

        # Filter by prominence and volume threshold
        hvns = []
        for idx in peak_indices:
            vol = volumes[idx]

            # Volume threshold check
            if vol < poc_vol * self.min_volume_pct:
                continue

            # Prominence check
            prominence = self._compute_prominence(volumes, idx)
            if prominence < poc_vol * self.min_prominence:
                continue

            # Compute width (contiguous levels above threshold)
            width = self._compute_width(volumes, idx, poc_vol * self.min_volume_pct)

            # Distance from POC
            dist = 0
            if poc is not None:
                dist = abs(bucket_engine.distance(poc, prices[idx]))

            # Strength = volume / POC volume
            strength = vol / poc_vol if poc_vol > 0 else 0.0

            # Check persistence (was this HVN detected previously?)
            persistence = self._get_persistence(prices[idx])

            hvns.append(HVN(
                price=prices[idx],
                volume=vol,
                strength=strength,
                width=width,
                persistence=persistence,
                distance_from_poc=dist,
            ))

        # Merge nearby HVNs
        hvns = self._merge_nearby(hvns, bucket_engine)

        # Sort by strength (strongest first)
        hvns.sort(key=lambda h: h.strength, reverse=True)

        # Update persistence tracking
        self._previous_hvns = hvns

        return hvns

    def _find_peaks(self, values: List[float], min_distance: int) -> List[int]:
        """Find local maxima indices in a list of values.

        A local maximum is a value that is strictly greater than
        both its immediate neighbors.

        Args:
            values: List of float values.
            min_distance: Minimum index distance between peaks.

        Returns:
            List of peak indices, sorted by index.

        Algorithm:
            1. Scan for all local maxima (value > left neighbor AND value > right neighbor).
            2. Filter by min_distance: keep strongest peak within each window.
        """
        n = len(values)
        if n < 3:
            return []

        # Find all local maxima
        candidates = []
        for i in range(1, n - 1):
            if values[i] > values[i - 1] and values[i] > values[i + 1]:
                candidates.append(i)

        # Also check endpoints if they're higher than their neighbor
        if n >= 2:
            if values[0] > values[1]:
                candidates.insert(0, 0)
            if values[-1] > values[-2]:
                candidates.append(n - 1)

        if not candidates:
            return []

        # Filter by min_distance: greedy approach — keep strongest in window
        candidates.sort(key=lambda i: values[i], reverse=True)
        selected = []
        used = set()

        for idx in candidates:
            # Check if any already-selected peak is too close
            too_close = False
            for sel in selected:
                if abs(idx - sel) < min_distance:
                    too_close = True
                    break
            if not too_close:
                selected.append(idx)

        selected.sort()
        return selected

    def _compute_prominence(self, values: List[float], peak_idx: int) -> float:
        """Compute the prominence of a peak.

        Prominence = peak height - max(left valley, right valley).
        Higher prominence = more distinct peak.

        Args:
            values: Volume values.
            peak_idx: Index of the peak.

        Returns:
            Prominence value.
        """
        peak_val = values[peak_idx]
        n = len(values)

        # Find left valley (minimum going left from peak)
        left_min = peak_val
        for i in range(peak_idx - 1, -1, -1):
            if values[i] < left_min:
                left_min = values[i]
            if values[i] > peak_val:
                break  # Found higher peak — stop

        # Find right valley (minimum going right from peak)
        right_min = peak_val
        for i in range(peak_idx + 1, n):
            if values[i] < right_min:
                right_min = values[i]
            if values[i] > peak_val:
                break

        # Prominence = peak - highest valley
        reference = max(left_min, right_min)
        return peak_val - reference

    def _compute_width(
        self, values: List[float], peak_idx: int, threshold: float
    ) -> int:
        """Compute the width of a peak (contiguous levels above threshold).

        Args:
            values: Volume values.
            peak_idx: Index of the peak.
            threshold: Volume threshold.

        Returns:
            Number of contiguous levels above threshold around the peak.
        """
        width = 1  # The peak itself

        # Expand left
        i = peak_idx - 1
        while i >= 0 and values[i] >= threshold:
            width += 1
            i -= 1

        # Expand right
        i = peak_idx + 1
        while i < len(values) and values[i] >= threshold:
            width += 1
            i += 1

        return width

    def _merge_nearby(
        self, hvns: List[HVN], bucket_engine: PriceBucketEngine
    ) -> List[HVN]:
        """Merge HVNs that are within merge_distance ticks of each other.

        Keeps the stronger HVN and adds the weaker one's volume.

        Args:
            hvns: List of detected HVNs.
            bucket_engine: For distance computation.

        Returns:
            Merged list of HVNs.
        """
        if len(hvns) <= 1:
            return hvns

        # Sort by price for merging
        hvns_sorted = sorted(hvns, key=lambda h: h.price)
        merged = [hvns_sorted[0]]

        for hvn in hvns_sorted[1:]:
            last = merged[-1]
            dist = abs(bucket_engine.distance(last.price, hvn.price))

            if dist <= self.merge_distance:
                # Merge: keep the one with higher volume
                if hvn.volume > last.volume:
                    # Replace with stronger, but inherit wider width
                    hvn_merged = HVN(
                        price=hvn.price,
                        volume=hvn.volume + last.volume,
                        strength=max(hvn.strength, last.strength),
                        width=max(hvn.width, last.width) + dist,
                        persistence=max(hvn.persistence, last.persistence),
                        distance_from_poc=hvn.distance_from_poc,
                    )
                    merged[-1] = hvn_merged
                else:
                    merged[-1] = HVN(
                        price=last.price,
                        volume=last.volume + hvn.volume,
                        strength=max(last.strength, hvn.strength),
                        width=max(last.width, hvn.width) + dist,
                        persistence=max(last.persistence, hvn.persistence),
                        distance_from_poc=last.distance_from_poc,
                    )
            else:
                merged.append(hvn)

        return merged

    def _get_persistence(self, price: Decimal) -> int:
        """Check if this HVN was detected in the previous cycle.

        Args:
            price: The HVN price to check.

        Returns:
            Persistence count (previous + 1 if found, else 1).
        """
        for prev in self._previous_hvns:
            if prev.price == price:
                return prev.persistence + 1
        return 1

    def reset(self) -> None:
        """Reset persistence tracking for a new session."""
        self._previous_hvns.clear()

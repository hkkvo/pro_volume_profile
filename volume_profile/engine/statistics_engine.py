"""
Statistics Engine for the Volume Profile Engine.

Computes descriptive statistics of the volume distribution using
Welford's online algorithm for incremental updates and periodic
batch computation for higher-order statistics.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.models.statistics import ProfileStatistics
from volume_profile.utils.math_utils import (
    WelfordAccumulator,
    shannon_entropy,
    gaussian_fit_rmse,
    compute_median,
)


class StatisticsEngine:
    """Computes volume distribution statistics.

    Two modes of operation:
        1. Incremental (per-tick): Updates Welford's accumulators for
           mean, variance, std_dev. O(1) per update.
        2. Batch (periodic): Computes full statistics including median,
           skewness, kurtosis, entropy from histogram snapshot. O(n).

    Complexity:
        update_incremental: O(1)
        compute_full: O(n) where n = number of price levels.
    """

    def __init__(self) -> None:
        """Initialize the Statistics Engine."""
        self._welford = WelfordAccumulator()

    def update_incremental(self, volume: float) -> None:
        """Update running statistics with a new volume observation.

        Called for each new volume addition to track running mean/variance.

        Args:
            volume: The volume value at a price level.

        Complexity: O(1).
        """
        self._welford.update(volume)

    def compute_full(
        self,
        aggregator: VolumeAggregator,
        poc_price: Optional[Decimal] = None,
    ) -> ProfileStatistics:
        """Compute complete statistics from the histogram snapshot.

        This is the periodic batch computation called every N updates
        (configured by hvn_lvn_recompute_interval).

        Args:
            aggregator: VolumeAggregator with the histogram data.
            poc_price: POC price for position ratio calculation.

        Returns:
            ProfileStatistics with all computed metrics.

        Complexity: O(n) where n = number of price levels.
        """
        if aggregator.is_empty:
            return ProfileStatistics()

        prices = list(aggregator.histogram_keys())
        volumes = [aggregator.get(p) for p in prices]
        n = len(volumes)

        if n == 0:
            return ProfileStatistics()

        total_vol = aggregator.total_volume
        poc_vol = aggregator.max_volume

        # Compute all statistics using a fresh Welford accumulator
        # (for accurate results from the full histogram)
        acc = WelfordAccumulator()
        for v in volumes:
            acc.update(v)

        # Median
        sorted_volumes = sorted(volumes)
        median = compute_median(sorted_volumes)

        # Entropy
        entropy = shannon_entropy(volumes)

        # Gaussian fit error
        gaussian_err = gaussian_fit_rmse(volumes)

        # POC distance ratio
        poc_distance_ratio = 0.0
        if poc_price is not None and len(prices) >= 2:
            price_range = prices[-1] - prices[0]
            midpoint = (prices[0] + prices[-1]) / 2
            if price_range > 0:
                poc_distance_ratio = float((poc_price - midpoint) / price_range)

        # Volume concentration ratio
        vol_concentration = poc_vol / total_vol if total_vol > 0 else 0.0

        # Coefficient of variation
        cv = acc.coefficient_of_variation

        return ProfileStatistics(
            mean=acc.mean,
            median=median,
            mode=poc_vol,
            mode_price=poc_price or Decimal("0"),
            variance=acc.variance,
            std_dev=acc.std_dev,
            skewness=acc.skewness,
            kurtosis=acc.kurtosis,
            entropy=entropy,
            coefficient_of_variation=cv,
            volume_concentration_ratio=vol_concentration,
            poc_distance_ratio=poc_distance_ratio,
            total_volume=total_vol,
            level_count=n,
        )

    def reset(self) -> None:
        """Reset for a new session."""
        self._welford.reset()

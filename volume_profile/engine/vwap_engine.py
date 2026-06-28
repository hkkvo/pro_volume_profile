"""
VWAP Engine for the Volume Profile Engine.

Computes Session VWAP (Volume Weighted Average Price) incrementally
with standard deviation bands using Welford's online algorithm.

All updates are O(1) — no re-scanning of historical data.
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Optional

from volume_profile.models.vwap import VWAPData


class VWAPEngine:
    """Incremental VWAP computation with standard deviation bands.

    VWAP = Σ(price × volume) / Σ(volume)

    Standard deviation bands use a volume-weighted Welford's algorithm:
        For each trade (price, volume):
            cumulative_pv += price × volume
            cumulative_vol += volume
            vwap = cumulative_pv / cumulative_vol
            # Welford's for volume-weighted variance:
            delta = price - old_vwap
            new_vwap = cumulative_pv / cumulative_vol
            delta2 = price - new_vwap
            m2 += volume × delta × delta2

    Bands:
        Upper 1σ = VWAP + sqrt(M2 / cumulative_vol)
        Lower 1σ = VWAP - sqrt(M2 / cumulative_vol)

    Complexity:
        update: O(1)
        get: O(1)

    References:
        Welford, B.P. (1962). "Note on a Method for Calculating
        Corrected Sums of Squares and Products."
    """

    def __init__(self) -> None:
        """Initialize the VWAP engine."""
        self._cumulative_pv: float = 0.0  # Σ(price × volume)
        self._cumulative_vol: float = 0.0  # Σ(volume)
        self._m2: float = 0.0  # Volume-weighted sum of squared deviations
        self._vwap: float = 0.0
        self._update_count: int = 0

    def update(self, price: Decimal, volume: float) -> None:
        """Update VWAP with a new trade.

        Args:
            price: Trade price.
            volume: Trade volume.

        Complexity: O(1).

        Edge Cases:
            - Zero volume: silently ignored.
            - First update: VWAP equals trade price.
        """
        if volume <= 0:
            return

        price_float = float(price)

        # Old VWAP (before update)
        old_vwap = self._vwap

        # Update cumulative values
        self._cumulative_pv += price_float * volume
        self._cumulative_vol += volume
        self._update_count += 1

        # New VWAP
        self._vwap = self._cumulative_pv / self._cumulative_vol

        # Welford's update for volume-weighted variance
        # delta = price - old_mean
        # delta2 = price - new_mean
        # M2 += weight * delta * delta2
        delta = price_float - old_vwap
        delta2 = price_float - self._vwap
        self._m2 += volume * delta * delta2

    def get(self, poc_price: Optional[Decimal] = None) -> VWAPData:
        """Get the current VWAP data with bands.

        Args:
            poc_price: Optional POC price for distance computation.

        Returns:
            VWAPData with VWAP, σ bands, and metadata.

        Complexity: O(1).
        """
        if self._cumulative_vol <= 0:
            return VWAPData()

        vwap = Decimal(str(round(self._vwap, 10)))

        # Compute standard deviation from M2
        variance = self._m2 / self._cumulative_vol if self._cumulative_vol > 0 else 0.0
        std_dev_float = math.sqrt(variance) if variance > 0 else 0.0
        std_dev = Decimal(str(round(std_dev_float, 10)))

        # Distance from POC
        distance = Decimal("0")
        if poc_price is not None:
            distance = vwap - poc_price

        return VWAPData(
            vwap=vwap,
            upper_band_1=vwap + std_dev,
            lower_band_1=vwap - std_dev,
            upper_band_2=vwap + std_dev * 2,
            lower_band_2=vwap - std_dev * 2,
            std_dev=std_dev,
            distance_from_poc=distance,
            cumulative_volume=self._cumulative_vol,
        )

    @property
    def vwap(self) -> float:
        """Current VWAP value as float."""
        return self._vwap

    @property
    def cumulative_volume(self) -> float:
        """Total volume processed."""
        return self._cumulative_vol

    def reset(self) -> None:
        """Reset for a new session."""
        self._cumulative_pv = 0.0
        self._cumulative_vol = 0.0
        self._m2 = 0.0
        self._vwap = 0.0
        self._update_count = 0

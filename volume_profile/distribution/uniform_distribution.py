"""
Model 2: Uniform Distribution.

Distributes volume equally across all tick-level prices
between High and Low (inclusive).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict

from volume_profile.distribution.base import VolumeDistribution
from volume_profile.models.candle import Candle
from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class UniformDistribution(VolumeDistribution):
    """Distributes volume uniformly across the candle range.

    vol_per_level = total_volume / num_levels

    Confidence: 0.4 — accounts for the full range but assumes
    equal probability at every level.
    """

    def distribute(
        self, candle: Candle, bucket_engine: PriceBucketEngine
    ) -> Dict[Decimal, float]:
        if candle.volume <= 0:
            return {}

        prices = bucket_engine.range(candle.low, candle.high)
        if not prices:
            close_q = bucket_engine.quantize(candle.close)
            return {close_q: candle.volume}

        vol_per_level = candle.volume / len(prices)
        return {p: vol_per_level for p in prices}

    @property
    def confidence(self) -> float:
        return 0.4

    @property
    def name(self) -> str:
        return "uniform"

"""
Model 1: Close Price Allocation.

Assigns entire candle volume to the Close price bucket.
Fastest and simplest model, but lowest accuracy.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict

from volume_profile.distribution.base import VolumeDistribution
from volume_profile.models.candle import Candle
from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class CloseDistribution(VolumeDistribution):
    """Allocates all volume to the close price.

    Confidence: 0.2 (lowest — single price approximation).
    Use case: Fast estimation when accuracy isn't critical.
    """

    def distribute(
        self, candle: Candle, bucket_engine: PriceBucketEngine
    ) -> Dict[Decimal, float]:
        if candle.volume <= 0:
            return {}
        close_q = bucket_engine.quantize(candle.close)
        return {close_q: candle.volume}

    @property
    def confidence(self) -> float:
        return 0.2

    @property
    def name(self) -> str:
        return "close"

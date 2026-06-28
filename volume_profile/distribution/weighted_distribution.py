"""
Model 3: Weighted Four-Price Distribution.

Distributes volume weighted across Open, High, Low, Close,
Typical Price, and Median Price.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict

from volume_profile.distribution.base import VolumeDistribution
from volume_profile.models.candle import Candle
from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class WeightedDistribution(VolumeDistribution):
    """Weighted distribution across key price levels.

    Weights (normalized to sum to 1.0):
        Open:    1.0 / 7.0 ≈ 0.143
        Close:   2.0 / 7.0 ≈ 0.286
        Typical: 2.0 / 7.0 ≈ 0.286
        Median:  1.0 / 7.0 ≈ 0.143
        High:    0.5 / 7.0 ≈ 0.071
        Low:     0.5 / 7.0 ≈ 0.071

    Confidence: 0.5 — uses structural price information but
    concentrates volume at only 6 points.
    """

    # Raw weights
    _RAW_WEIGHTS = {
        "open": 1.0,
        "close": 2.0,
        "typical": 2.0,
        "median": 1.0,
        "high": 0.5,
        "low": 0.5,
    }
    _TOTAL_WEIGHT = sum(_RAW_WEIGHTS.values())  # 7.0

    def distribute(
        self, candle: Candle, bucket_engine: PriceBucketEngine
    ) -> Dict[Decimal, float]:
        if candle.volume <= 0:
            return {}

        # Quantize all key prices
        prices = {
            "open": bucket_engine.quantize(candle.open),
            "close": bucket_engine.quantize(candle.close),
            "typical": bucket_engine.quantize(candle.typical_price),
            "median": bucket_engine.quantize(candle.median_price),
            "high": bucket_engine.quantize(candle.high),
            "low": bucket_engine.quantize(candle.low),
        }

        # Distribute volume
        result: Dict[Decimal, float] = {}
        for key, raw_weight in self._RAW_WEIGHTS.items():
            price = prices[key]
            vol = candle.volume * (raw_weight / self._TOTAL_WEIGHT)
            result[price] = result.get(price, 0.0) + vol

        return result

    @property
    def confidence(self) -> float:
        return 0.5

    @property
    def name(self) -> str:
        return "weighted"

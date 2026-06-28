"""
Model 4: Body/Wick Distribution.

Allocates volume differently between the candle body and wicks:
    - 60% of volume uniformly across the body range.
    - 20% to the upper wick.
    - 20% to the lower wick.
    - Doji (zero body): 100% uniformly across full range.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict

from volume_profile.distribution.base import VolumeDistribution
from volume_profile.models.candle import Candle
from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class BodyWickDistribution(VolumeDistribution):
    """Body/Wick weighted distribution.

    Rationale: Most volume occurs within the candle body (between
    Open and Close) because that's where price spent the most time.
    Wicks represent brief excursions with less volume.

    Allocations:
        Body:       60% of volume (uniform across body range)
        Upper wick: 20% of volume (uniform across wick range)
        Lower wick: 20% of volume (uniform across wick range)
        Doji:       100% uniform across full range

    Confidence: 0.6 — good structural approximation.
    """

    BODY_WEIGHT = 0.60
    UPPER_WICK_WEIGHT = 0.20
    LOWER_WICK_WEIGHT = 0.20

    def distribute(
        self, candle: Candle, bucket_engine: PriceBucketEngine
    ) -> Dict[Decimal, float]:
        if candle.volume <= 0:
            return {}

        result: Dict[Decimal, float] = {}

        # Handle doji (zero body)
        if candle.is_doji or candle.body_size == 0:
            prices = bucket_engine.range(candle.low, candle.high)
            if not prices:
                return {bucket_engine.quantize(candle.close): candle.volume}
            vol_per = candle.volume / len(prices)
            return {p: vol_per for p in prices}

        # Body range: [min(O, C), max(O, C)]
        body_prices = bucket_engine.range(candle.body_low, candle.body_high)

        # Upper wick: (body_high, High]
        upper_wick_low = candle.body_high + bucket_engine.tick_size
        upper_prices = bucket_engine.range(upper_wick_low, candle.high) if upper_wick_low <= candle.high else []

        # Lower wick: [Low, body_low)
        lower_wick_high = candle.body_low - bucket_engine.tick_size
        lower_prices = bucket_engine.range(candle.low, lower_wick_high) if lower_wick_high >= candle.low else []

        # Distribute body volume
        total_body_vol = candle.volume * self.BODY_WEIGHT
        if body_prices:
            vol_per = total_body_vol / len(body_prices)
            for p in body_prices:
                result[p] = result.get(p, 0.0) + vol_per
        else:
            # Fallback: assign to close
            close_q = bucket_engine.quantize(candle.close)
            result[close_q] = result.get(close_q, 0.0) + total_body_vol

        # Distribute upper wick volume
        total_upper_vol = candle.volume * self.UPPER_WICK_WEIGHT
        if upper_prices:
            vol_per = total_upper_vol / len(upper_prices)
            for p in upper_prices:
                result[p] = result.get(p, 0.0) + vol_per
        else:
            # No upper wick: redistribute to body
            if body_prices:
                vol_per = total_upper_vol / len(body_prices)
                for p in body_prices:
                    result[p] = result.get(p, 0.0) + vol_per

        # Distribute lower wick volume
        total_lower_vol = candle.volume * self.LOWER_WICK_WEIGHT
        if lower_prices:
            vol_per = total_lower_vol / len(lower_prices)
            for p in lower_prices:
                result[p] = result.get(p, 0.0) + vol_per
        else:
            # No lower wick: redistribute to body
            if body_prices:
                vol_per = total_lower_vol / len(body_prices)
                for p in body_prices:
                    result[p] = result.get(p, 0.0) + vol_per

        return result

    @property
    def confidence(self) -> float:
        return 0.6

    @property
    def name(self) -> str:
        return "body_wick"

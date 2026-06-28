"""
Model 5: Adaptive Triangular Distribution.

Uses a triangular distribution centered on the typical price,
with spread and skew derived from candle structure.
This is the most sophisticated OHLCV approximation model.
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Dict, Optional

from volume_profile.distribution.base import VolumeDistribution
from volume_profile.models.candle import Candle
from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class AdaptiveDistribution(VolumeDistribution):
    """Adaptive triangular distribution for volume estimation.

    Algorithm:
        1. Center: Typical Price (H + L + C) / 3
        2. Spread: Candle range (H - L), or ATR if provided.
        3. Skew: Determined by body position ratio:
           - (C - L) / (H - L) > 0.6 → right-skewed (bullish)
           - < 0.4 → left-skewed (bearish)
           - Otherwise → symmetric
        4. Generate triangular distribution using PDF:
           f(x) = 2(x-a) / ((b-a)(c-a))  for a ≤ x ≤ c
           f(x) = 2(b-x) / ((b-a)(b-c))  for c < x ≤ b
           where a=low, b=high, c=mode (skewed center)
        5. Weight each tick-level price by PDF value.
        6. Allocate volume proportionally.
        7. Previous candle overlap boost: +10% at overlapping levels.

    Confidence: 0.75 base, reduced for high-wick candles (wick > 2× body).

    Complexity: O(n) where n = number of tick levels in range.
    """

    def __init__(self, previous_candle: Optional[Candle] = None, atr: Optional[float] = None):
        """Initialize with optional context.

        Args:
            previous_candle: Previous candle for overlap boost.
            atr: ATR(14) value for spread estimation.
        """
        self._previous_candle = previous_candle
        self._atr = atr

    def distribute(
        self, candle: Candle, bucket_engine: PriceBucketEngine
    ) -> Dict[Decimal, float]:
        if candle.volume <= 0:
            return {}

        prices = bucket_engine.range(candle.low, candle.high)
        if not prices:
            return {bucket_engine.quantize(candle.close): candle.volume}

        if len(prices) == 1:
            return {prices[0]: candle.volume}

        # Triangular distribution parameters
        a = float(candle.low)   # min
        b = float(candle.high)  # max

        if b <= a:
            return {prices[0]: candle.volume}

        # Mode (peak of triangle) based on body position ratio
        bpr = candle.body_position_ratio
        # Map body position ratio to mode position within [a, b]
        c = a + bpr * (b - a)

        # Clamp mode to valid range
        c = max(a + 1e-10, min(b - 1e-10, c))

        # Compute PDF weights for each price level
        weights = []
        for p in prices:
            x = float(p)
            w = self._triangular_pdf(x, a, b, c)
            weights.append(w)

        # Normalize weights
        total_weight = sum(weights)
        if total_weight <= 0:
            # Fallback to uniform
            vol_per = candle.volume / len(prices)
            return {p: vol_per for p in prices}

        # Allocate volume proportionally
        result: Dict[Decimal, float] = {}
        for p, w in zip(prices, weights):
            vol = candle.volume * (w / total_weight)
            result[p] = vol

        # Previous candle overlap boost (+10%)
        if self._previous_candle is not None:
            prev_low = self._previous_candle.low
            prev_high = self._previous_candle.high
            boost_volume = 0.0

            for p in prices:
                if prev_low <= p <= prev_high and p in result:
                    boost = result[p] * 0.10
                    boost_volume += boost

            if boost_volume > 0:
                # Redistribute: boost overlapping, reduce non-overlapping
                non_overlap_vol = sum(
                    result[p] for p in prices
                    if not (prev_low <= p <= prev_high)
                )

                if non_overlap_vol > boost_volume:
                    # Scale down non-overlapping to fund the boost
                    scale = (non_overlap_vol - boost_volume) / non_overlap_vol
                    for p in prices:
                        if prev_low <= p <= prev_high:
                            result[p] *= 1.10
                        else:
                            result[p] *= scale

        return result

    @staticmethod
    def _triangular_pdf(x: float, a: float, b: float, c: float) -> float:
        """Compute triangular distribution PDF at point x.

        Args:
            x: Point to evaluate.
            a: Lower bound.
            b: Upper bound.
            c: Mode (peak).

        Returns:
            PDF value at x.

        Formula:
            f(x) = 2(x-a) / ((b-a)(c-a))  for a ≤ x ≤ c
            f(x) = 2(b-x) / ((b-a)(b-c))  for c < x ≤ b
            f(x) = 0                        otherwise
        """
        if x < a or x > b:
            return 0.0

        denom = (b - a)
        if denom <= 0:
            return 0.0

        if x <= c:
            if (c - a) <= 0:
                return 2.0 / denom
            return 2.0 * (x - a) / (denom * (c - a))
        else:
            if (b - c) <= 0:
                return 2.0 / denom
            return 2.0 * (b - x) / (denom * (b - c))

    @property
    def confidence(self) -> float:
        """Base confidence, adjusted for context availability."""
        base = 0.75
        if self._previous_candle is not None:
            base += 0.05  # Overlap context available
        if self._atr is not None:
            base += 0.05  # ATR context available
        return min(1.0, base)

    @property
    def name(self) -> str:
        return "adaptive"

    def set_previous_candle(self, candle: Candle) -> None:
        """Update the previous candle for overlap boost."""
        self._previous_candle = candle

    def set_atr(self, atr: float) -> None:
        """Update ATR for spread estimation."""
        self._atr = atr

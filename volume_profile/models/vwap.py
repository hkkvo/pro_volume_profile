"""
VWAP (Volume Weighted Average Price) data model.

Tracks session VWAP with standard deviation bands,
computed incrementally using Welford's algorithm.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(slots=True)
class VWAPData:
    """Session VWAP with standard deviation bands.

    VWAP is computed incrementally: cumulative(price × volume) / cumulative(volume).
    Standard deviation bands use Welford's online algorithm for variance.

    Attributes:
        vwap: Current VWAP value.
        upper_band_1: VWAP + 1 standard deviation.
        lower_band_1: VWAP - 1 standard deviation.
        upper_band_2: VWAP + 2 standard deviations.
        lower_band_2: VWAP - 2 standard deviations.
        std_dev: Current standard deviation of price around VWAP.
        distance_from_poc: VWAP - POC (positive means VWAP is above POC).
        cumulative_volume: Total volume used in VWAP computation.
    """

    vwap: Decimal = Decimal("0")
    upper_band_1: Decimal = Decimal("0")
    lower_band_1: Decimal = Decimal("0")
    upper_band_2: Decimal = Decimal("0")
    lower_band_2: Decimal = Decimal("0")
    std_dev: Decimal = Decimal("0")
    distance_from_poc: Decimal = Decimal("0")
    cumulative_volume: float = 0.0

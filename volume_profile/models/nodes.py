"""
High Volume Node (HVN) and Low Volume Node (LVN) data models.

HVNs represent price levels with concentrated trading activity (local maxima).
LVNs represent thin areas where price moved quickly (local minima).
Both are key support/resistance indicators in volume profile analysis.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(slots=True)
class HVN:
    """A High Volume Node — a local maximum in the volume histogram.

    Attributes:
        price: Price level of the HVN peak.
        volume: Volume at the peak level.
        strength: Ratio of HVN volume to POC volume (0.0 to 1.0+).
        width: Number of contiguous levels above threshold around this peak.
        persistence: How many recomputation cycles this HVN has existed.
        distance_from_poc: Distance from POC in tick units.
    """

    price: Decimal
    volume: float
    strength: float = 0.0
    width: int = 1
    persistence: int = 0
    distance_from_poc: int = 0


@dataclass(slots=True)
class LVN:
    """A Low Volume Node — a local minimum in the volume histogram.

    LVNs often act as areas of rapid price movement (low acceptance)
    and can serve as support/resistance zones.

    Attributes:
        price: Price level of the LVN valley.
        volume: Volume at the valley level.
        depth: Significance measure: 1.0 - (volume / avg_volume). Deeper = more significant.
        width: Number of contiguous low-volume levels.
        distance_from_poc: Distance from POC in tick units.
        between_hvns: True if this LVN sits between two HVN peaks.
    """

    price: Decimal
    volume: float
    depth: float = 0.0
    width: int = 1
    distance_from_poc: int = 0
    between_hvns: bool = False

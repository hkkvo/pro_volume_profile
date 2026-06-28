"""
Auction metrics data model.

Captures the market microstructure state derived from the volume profile,
including acceptance/rejection, value migration, and balance metrics.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(slots=True)
class AuctionMetrics:
    """Market auction state metrics derived from the volume profile.

    These metrics quantify the balance between buyers and sellers,
    the direction of value migration, and the efficiency of price discovery.

    Attributes:
        acceptance: Percentage of total volume within the Value Area (0.0–1.0).
        rejection: Percentage of total volume outside the Value Area (0.0–1.0).
        value_migration: Today's POC minus yesterday's POC (signed, in price units).
        volume_concentration: POC volume / total volume — higher = more concentrated.
        auction_imbalance: (volume_above_poc - volume_below_poc) / total_volume.
        balance_index: 1.0 - abs(auction_imbalance) — 1.0 = perfectly balanced.
        trend_strength: abs(value_migration) / ATR — normalized migration.
        rotation_factor: Count of direction changes in developing POC.
        profile_overlap: Percentage overlap between today's VA and yesterday's VA.
        ib_overlap: Percentage overlap between IB and previous session's VA.
        delta_at_poc: Net delta at the POC price level (if delta available).
        cumulative_delta: Total session delta (if delta available).
    """

    acceptance: float = 0.0
    rejection: float = 0.0
    value_migration: Decimal = Decimal("0")
    volume_concentration: float = 0.0
    auction_imbalance: float = 0.0
    balance_index: float = 1.0
    trend_strength: float = 0.0
    rotation_factor: int = 0
    profile_overlap: float = 0.0
    ib_overlap: float = 0.0
    delta_at_poc: float = 0.0
    cumulative_delta: float = 0.0

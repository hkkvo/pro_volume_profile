"""
Configuration dataclasses for the Volume Profile Engine.

Contains all configurable parameters with sensible defaults.
Every engine component reads from these configs rather than accepting
raw parameters, ensuring consistency across the entire pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Dict, Optional, Tuple


class TickDataMode(Enum):
    """Controls how bid/ask quote data is converted to a single trade price.

    MID: Use midpoint of bid and ask prices; average of bid and ask volumes.
    BID: Use bid price and bid volume (represents demand/buying side).
    ASK: Use ask price and ask volume (represents supply/selling side).
    """

    MID = "mid"
    BID = "bid"
    ASK = "ask"


class DistributionModel(Enum):
    """OHLCV volume distribution model selection.

    CLOSE: Model 1 — all volume assigned to close price.
    UNIFORM: Model 2 — equal distribution across range.
    WEIGHTED: Model 3 — weighted across O/H/L/C/Typical/Median.
    BODY_WICK: Model 4 — 60% body, 20% each wick.
    ADAPTIVE: Model 5 — triangular distribution with candle-derived parameters.
    """

    CLOSE = "close"
    UNIFORM = "uniform"
    WEIGHTED = "weighted"
    BODY_WICK = "body_wick"
    ADAPTIVE = "adaptive"


class SessionType(Enum):
    """Supported session types for profile segmentation."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"
    ASIAN = "asian"
    LONDON = "london"
    NEW_YORK = "new_york"
    RTH = "rth"
    EXTENDED = "extended"
    CUSTOM = "custom"


class ProfileShape(Enum):
    """Volume profile shape classifications.

    P_SHAPE: Short covering rally — POC in upper range, positive skew.
    B_SHAPE_LOWER: Long liquidation break — POC in lower range, negative skew.
    D_SHAPE: Balanced/normal distribution.
    B_SHAPE: Double distribution — two distinct HVN clusters.
    TREND_DAY: POC at extreme, wide VA.
    DOUBLE_DISTRIBUTION: Two or more distinct volume clusters.
    NEUTRAL_DAY: IB ≈ session range, balanced.
    UNKNOWN: Cannot classify with confidence.
    """

    P_SHAPE = "P"
    B_SHAPE_LOWER = "b"
    D_SHAPE = "D"
    B_SHAPE = "B"
    TREND_DAY = "trend"
    DOUBLE_DISTRIBUTION = "double_distribution"
    NEUTRAL_DAY = "neutral"
    UNKNOWN = "unknown"


class NakedPOCStatus(Enum):
    """Status of a Naked/Virgin POC."""

    ACTIVE = "active"
    TESTED = "tested"
    BROKEN = "broken"


# ---------------------------------------------------------------------------
# Session time definitions: (start_hour, start_minute, end_hour, end_minute)
# All in UTC unless otherwise specified.
# ---------------------------------------------------------------------------
DEFAULT_SESSION_TIMES: Dict[SessionType, Tuple[int, int, int, int]] = {
    SessionType.ASIAN: (0, 0, 8, 0),
    SessionType.LONDON: (8, 0, 16, 0),
    SessionType.NEW_YORK: (13, 0, 21, 0),
}


@dataclass(frozen=True)
class InstrumentConfig:
    """Instrument-specific metadata.

    Attributes:
        symbol: Instrument symbol (e.g., "EURUSD", "ES", "NIFTY").
        tick_size: Minimum price increment. Use Decimal for precision.
        price_precision: Number of decimal places for price display.
        volume_precision: Number of decimal places for volume (typically 0).
        session_times: Named sessions mapped to (start_time, end_time, timezone).
                       Key is session name, value is (start_hhmm, end_hhmm, tz_name).
        initial_balance_minutes: Duration of initial balance period (default 60).
        currency: Settlement currency (e.g., "USD", "INR").
    """

    symbol: str = "EURUSD"
    tick_size: Decimal = Decimal("0.00001")
    price_precision: int = 5
    volume_precision: int = 0
    session_times: Dict[str, Tuple[str, str, str]] = field(default_factory=lambda: {
        "rth": ("00:00", "23:59", "UTC"),
    })
    initial_balance_minutes: int = 60
    currency: str = "USD"


@dataclass
class VolumeProfileConfig:
    """Master configuration for the Volume Profile Engine.

    All engine components read from this single config object.
    Defaults are tuned for forex (EURUSD) with tick data.

    Attributes:
        instrument: Instrument-specific settings.
        tick_data_mode: How to convert bid/ask data to trade data.
        value_area_pct: Target value area percentage (0.0–1.0).
        distribution_model: OHLCV fallback distribution model.
        session_type: Session segmentation type.
        composite_length: Number of sessions for composite profiles.
        ib_minutes: Initial balance period in minutes.
        tpo_period_minutes: TPO letter period in minutes.
        hvn_min_prominence: Min prominence as fraction of POC volume.
        hvn_min_distance: Min ticks between HVN peaks.
        hvn_merge_distance: Ticks within which to merge nearby HVNs.
        hvn_min_volume_pct: Min volume as fraction of POC volume for HVN.
        lvn_max_volume_pct: Max volume as fraction of POC volume for LVN.
        lvn_min_distance: Min ticks between LVN valleys.
        hvn_lvn_recompute_interval: Recompute HVN/LVN every N updates.
        auto_detect_tick_size: Auto-detect tick size from data if True.
        auto_detect_sample_size: Number of data points for tick size detection.
        enable_delta: Compute delta profile from bid/ask data.
        enable_tpo: Compute TPO (time-price-opportunity) profile.
        enable_events: Fire event callbacks on threshold crossings.
        serialization_format: "json" or "msgpack".
    """

    instrument: InstrumentConfig = field(default_factory=InstrumentConfig)
    tick_data_mode: TickDataMode = TickDataMode.MID
    value_area_pct: float = 0.70
    distribution_model: DistributionModel = DistributionModel.BODY_WICK
    session_type: SessionType = SessionType.DAILY
    composite_length: int = 5
    ib_minutes: int = 60
    tpo_period_minutes: int = 30
    hvn_min_prominence: float = 0.15
    hvn_min_distance: int = 5
    hvn_merge_distance: int = 3
    hvn_min_volume_pct: float = 0.40
    lvn_max_volume_pct: float = 0.20
    lvn_min_distance: int = 5
    hvn_lvn_recompute_interval: int = 100
    auto_detect_tick_size: bool = True
    auto_detect_sample_size: int = 1000
    enable_delta: bool = True
    enable_tpo: bool = True
    enable_events: bool = True
    serialization_format: str = "json"

    @property
    def tick_size(self) -> Decimal:
        """Convenience accessor for instrument tick size."""
        return self.instrument.tick_size

    @property
    def price_precision(self) -> int:
        """Convenience accessor for instrument price precision."""
        return self.instrument.price_precision

"""
Master Volume Profile result model.

This is the top-level output object returned by the VolumeProfileEngine.
It aggregates all computed components into a single queryable result.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from volume_profile.config import VolumeProfileConfig
from volume_profile.models.auction import AuctionMetrics
from volume_profile.models.nodes import HVN, LVN
from volume_profile.models.poc import NakedPOC, POCData
from volume_profile.models.quality import DataQuality
from volume_profile.models.session import SessionInfo
from volume_profile.models.statistics import ProfileStatistics, ShapeClassification
from volume_profile.models.value_area import InitialBalance, ValueArea
from volume_profile.models.vwap import VWAPData
from volume_profile.models.tpo import TPOData


@dataclass
class CompositeInfo:
    """Metadata for a composite (multi-session merged) profile.

    Attributes:
        sessions_included: Number of sessions merged.
        date_range: (earliest_start, latest_end) of merged sessions.
        session_dates: List of individual session dates included.
    """

    sessions_included: int = 0
    date_range: Optional[Tuple[datetime, datetime]] = None
    session_dates: List[str] = field(default_factory=list)


@dataclass
class VolumeProfileResult:
    """Complete output of the Volume Profile Engine.

    This is the master result object containing every computed component.
    All fields are populated progressively as the profile develops;
    accessing any field at any time yields a valid (possibly partial) state.

    Attributes:
        histogram: Price → volume mapping (sorted by price).
        delta_histogram: Price → net delta mapping (if delta enabled).
        poc: Current Point of Control data with history.
        value_area: Value Area boundaries and metrics.
        vwap: Session VWAP with standard deviation bands.
        initial_balance: Initial Balance range and extensions.
        hvns: Detected High Volume Nodes.
        lvns: Detected Low Volume Nodes.
        tpo: TPO data per price level.
        total_volume: Total volume across all price levels.
        statistics: Descriptive statistics of the volume distribution.
        shape_classification: Automated profile shape identification.
        session_info: Current session boundaries and state.
        composite_info: Composite merge metadata (if composite profile).
        auction_metrics: Market auction state metrics.
        naked_pocs: Prior session POCs not yet revisited.
        virgin_pocs: Prior session POCs never touched.
        data_quality: Data source and confidence metadata.
        config: Configuration used to generate this profile.
        timestamp: When this result snapshot was generated.
    """

    # Core histogram
    histogram: Dict[Decimal, float] = field(default_factory=dict)
    delta_histogram: Dict[Decimal, float] = field(default_factory=dict)

    # Key levels
    poc: POCData = field(default_factory=POCData)
    value_area: Optional[ValueArea] = None
    vwap: VWAPData = field(default_factory=VWAPData)
    initial_balance: InitialBalance = field(default_factory=InitialBalance)

    # Detected nodes
    hvns: List[HVN] = field(default_factory=list)
    lvns: List[LVN] = field(default_factory=list)

    # TPO
    tpo: Dict[Decimal, TPOData] = field(default_factory=dict)

    # Aggregate metrics
    total_volume: float = 0.0
    statistics: ProfileStatistics = field(default_factory=ProfileStatistics)
    shape_classification: ShapeClassification = field(default_factory=ShapeClassification)

    # Session context
    session_info: SessionInfo = field(default_factory=SessionInfo)
    composite_info: Optional[CompositeInfo] = None
    auction_metrics: AuctionMetrics = field(default_factory=AuctionMetrics)

    # Cross-session POC tracking
    naked_pocs: List[NakedPOC] = field(default_factory=list)
    virgin_pocs: List[NakedPOC] = field(default_factory=list)

    # Metadata
    data_quality: DataQuality = field(default_factory=DataQuality)
    config: Optional[VolumeProfileConfig] = None
    timestamp: Optional[datetime] = None

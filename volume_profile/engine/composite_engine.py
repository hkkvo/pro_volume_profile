"""
Composite Profile Engine for the Volume Profile Engine.

Merges N session histograms into a single composite profile
by summing volumes at each price level, then recomputing
POC, VA, HVN, LVN, and statistics from the merged histogram.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from sortedcontainers import SortedDict

from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.engine.value_area_engine import ValueAreaEngine
from volume_profile.engine.hvn_engine import HVNEngine
from volume_profile.engine.lvn_engine import LVNEngine
from volume_profile.engine.statistics_engine import StatisticsEngine
from volume_profile.models.profile import CompositeInfo, VolumeProfileResult
from volume_profile.models.nodes import HVN, LVN
from volume_profile.models.value_area import ValueArea
from volume_profile.models.statistics import ProfileStatistics


class CompositeEngine:
    """Merges multiple session profiles into a composite profile.

    Algorithm:
        1. Collect histograms from last N sessions.
        2. Sum volumes at each price level across all sessions.
        3. Build a temporary VolumeAggregator with merged data.
        4. Recompute POC, VA, HVN, LVN, statistics from merged histogram.

    Complexity: O(N × M) where N = sessions, M = avg levels per session.
    """

    def __init__(
        self,
        bucket_engine: PriceBucketEngine,
        value_area_pct: float = 0.70,
    ) -> None:
        self._bucket_engine = bucket_engine
        self._va_pct = value_area_pct

    def merge(
        self,
        session_histograms: List[SortedDict],
        composite_length: int = 5,
    ) -> Optional[VolumeProfileResult]:
        """Merge session histograms into a composite profile.

        Args:
            session_histograms: List of SortedDict[Decimal, float] histograms.
            composite_length: Number of sessions to include (uses last N).

        Returns:
            VolumeProfileResult for the composite profile, or None if empty.
        """
        if not session_histograms:
            return None

        # Use last N sessions
        sessions = session_histograms[-composite_length:]

        # Build merged aggregator
        merged_agg = VolumeAggregator(self._bucket_engine)

        for histogram in sessions:
            for price, volume in histogram.items():
                merged_agg.add(price, volume)

        if merged_agg.is_empty:
            return None

        # Compute POC from merged
        poc_price = merged_agg.max_volume_price
        poc_vol = merged_agg.max_volume

        # Compute Value Area
        va_engine = ValueAreaEngine(self._va_pct)
        value_area = va_engine.compute(merged_agg, poc_price)

        # Compute HVN/LVN
        hvn_engine = HVNEngine()
        lvn_engine = LVNEngine()
        hvns = hvn_engine.detect(merged_agg, self._bucket_engine, poc_price)
        lvns = lvn_engine.detect(merged_agg, self._bucket_engine, poc_price, hvns)

        # Compute statistics
        stats_engine = StatisticsEngine()
        statistics = stats_engine.compute_full(merged_agg, poc_price)

        # Build result
        from volume_profile.models.poc import POCData

        result = VolumeProfileResult()
        result.histogram = dict(merged_agg.snapshot())
        result.poc = POCData(
            price=poc_price or Decimal("0"),
            volume=poc_vol,
        )
        result.value_area = value_area
        result.hvns = hvns
        result.lvns = lvns
        result.total_volume = merged_agg.total_volume
        result.statistics = statistics
        result.composite_info = CompositeInfo(
            sessions_included=len(sessions),
        )

        return result

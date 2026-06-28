"""
Volume Profile Engine — Main Orchestrator.

Wires all engine components together into a single entry point.
Processes ticks or candles and maintains the developing profile.

Usage:
    from volume_profile import VolumeProfileEngine, VolumeProfileConfig

    config = VolumeProfileConfig()
    engine = VolumeProfileEngine(config)

    for tick in data_source:
        engine.process_tick(tick)

    result = engine.get_profile()
"""

from __future__ import annotations

import threading
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional

from volume_profile.config import (
    VolumeProfileConfig,
    DistributionModel,
    TickDataMode,
)
from volume_profile.models.tick import TradeTick, QuoteTick
from volume_profile.models.candle import Candle
from volume_profile.models.profile import VolumeProfileResult
from volume_profile.models.quality import DataQuality
from volume_profile.models.session import SessionInfo

from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.engine.poc_engine import POCEngine
from volume_profile.engine.value_area_engine import ValueAreaEngine
from volume_profile.engine.vwap_engine import VWAPEngine
from volume_profile.engine.ib_engine import IBEngine
from volume_profile.engine.hvn_engine import HVNEngine
from volume_profile.engine.lvn_engine import LVNEngine
from volume_profile.engine.tpo_engine import TPOEngine
from volume_profile.engine.delta_engine import DeltaEngine
from volume_profile.engine.statistics_engine import StatisticsEngine
from volume_profile.engine.shape_classifier import ShapeClassifier
from volume_profile.engine.session_engine import SessionEngine
from volume_profile.engine.composite_engine import CompositeEngine
from volume_profile.engine.naked_poc_tracker import NakedPOCTracker

from volume_profile.distribution.base import VolumeDistribution
from volume_profile.distribution.close_distribution import CloseDistribution
from volume_profile.distribution.uniform_distribution import UniformDistribution
from volume_profile.distribution.weighted_distribution import WeightedDistribution
from volume_profile.distribution.body_wick_distribution import BodyWickDistribution
from volume_profile.distribution.adaptive_distribution import AdaptiveDistribution

from volume_profile.events.event_system import EventSystem, EventType


# Map distribution model enum to class
_DISTRIBUTION_MAP: Dict[DistributionModel, type] = {
    DistributionModel.CLOSE: CloseDistribution,
    DistributionModel.UNIFORM: UniformDistribution,
    DistributionModel.WEIGHTED: WeightedDistribution,
    DistributionModel.BODY_WICK: BodyWickDistribution,
    DistributionModel.ADAPTIVE: AdaptiveDistribution,
}


class VolumeProfileEngine:
    """Main orchestrator — single entry point for the Volume Profile Engine.

    Wires together all sub-engines and manages the data flow:
        Tick/Candle → Bucket → Aggregator → POC/VA/VWAP/IB → HVN/LVN → Stats → Shape → Result

    Thread Safety:
        Write operations (process_tick, process_candle) are serialized with RLock.
        Read operations (get_profile) return snapshot copies.

    Example:
        >>> engine = VolumeProfileEngine(VolumeProfileConfig())
        >>> engine.process_tick(TradeTick(timestamp=..., price=Decimal("1.10"), volume=100))
        >>> result = engine.get_profile()
        >>> print(result.poc.price, result.value_area.vah)
    """

    def __init__(self, config: VolumeProfileConfig) -> None:
        """Initialize all sub-engines from config.

        Args:
            config: Master configuration for all components.
        """
        self._config = config
        self._lock = threading.RLock()

        # Core engines
        self._bucket_engine = PriceBucketEngine(config.tick_size)
        self._aggregator = VolumeAggregator(self._bucket_engine)
        self._poc_engine = POCEngine(self._aggregator, self._bucket_engine)
        self._va_engine = ValueAreaEngine(config.value_area_pct)
        self._vwap_engine = VWAPEngine()
        self._ib_engine = IBEngine(config.ib_minutes)

        # Detection engines
        self._hvn_engine = HVNEngine(
            min_prominence=config.hvn_min_prominence,
            min_distance=config.hvn_min_distance,
            merge_distance=config.hvn_merge_distance,
            min_volume_pct=config.hvn_min_volume_pct,
        )
        self._lvn_engine = LVNEngine(
            max_volume_pct=config.lvn_max_volume_pct,
            min_distance=config.lvn_min_distance,
        )
        self._stats_engine = StatisticsEngine()
        self._shape_classifier = ShapeClassifier()

        # Optional engines
        self._tpo_engine = TPOEngine(self._bucket_engine, config.tpo_period_minutes) if config.enable_tpo else None
        self._delta_engine = DeltaEngine(self._bucket_engine) if config.enable_delta else None

        # Session management
        self._session_engine = SessionEngine(config)
        self._composite_engine = CompositeEngine(self._bucket_engine, config.value_area_pct)
        self._naked_poc_tracker = NakedPOCTracker(self._bucket_engine)

        # Events
        self._events = EventSystem(enabled=config.enable_events)

        # Distribution model for OHLCV fallback
        dist_class = _DISTRIBUTION_MAP.get(config.distribution_model, BodyWickDistribution)
        self._distribution: VolumeDistribution = dist_class()

        # State tracking
        self._tick_count: int = 0
        self._update_count: int = 0
        self._session_started: bool = False
        self._session_high: Optional[Decimal] = None
        self._session_low: Optional[Decimal] = None
        self._last_va_inside: Optional[bool] = None

        # Cached results (updated periodically)
        self._cached_hvns = []
        self._cached_lvns = []
        self._cached_stats = None
        self._cached_shape = None

    @property
    def events(self) -> EventSystem:
        """Access the event system to register callbacks."""
        return self._events

    def process_tick(self, tick: TradeTick) -> None:
        """Process a single normalized trade tick.

        This is the main data ingestion method for tick data.

        Args:
            tick: A TradeTick with timestamp, price, volume, and optional side.

        Complexity: O(log n) per tick (SortedDict insert + O(1) POC/VWAP updates).
        """
        with self._lock:
            self._tick_count += 1
            self._update_count += 1

            # Session boundary check
            if not self._session_started or self._session_engine.check_boundary(tick.timestamp):
                self._handle_session_transition(tick.timestamp)

            # 1. Update histogram (O(log n))
            self._aggregator.add(tick.price, tick.volume, tick.side)

            # 2. Update POC (O(1))
            poc_shifted = self._poc_engine.update(tick.timestamp)
            if poc_shifted and self._events._enabled:
                self._events.emit(
                    EventType.POC_SHIFT,
                    old_poc=self._poc_engine._previous_price,
                    new_poc=self._poc_engine.current_price,
                    timestamp=tick.timestamp,
                )

            # 3. Update VWAP (O(1))
            self._vwap_engine.update(tick.price, tick.volume)

            # 4. Update IB (O(1))
            self._ib_engine.update(tick.price, tick.volume, tick.timestamp)

            # 5. Update TPO (O(1))
            if self._tpo_engine is not None:
                self._tpo_engine.update(tick.price, tick.timestamp)

            # 6. Update delta (O(1))
            if self._delta_engine is not None and tick.side is not None:
                self._delta_engine.update_from_trade(tick.price, tick.volume, tick.side)

            # 7. Update session high/low and emit events
            self._update_session_range(tick.price, tick.timestamp)

            # 8. Check naked POCs
            if self._naked_poc_tracker.active_naked_pocs:
                changed = self._naked_poc_tracker.update(tick.price, tick.timestamp.date())
                for poc in changed:
                    self._events.emit(
                        EventType.NAKED_POC_TEST,
                        naked_poc=poc,
                        price=tick.price,
                        timestamp=tick.timestamp,
                    )

            # 9. Value Area breach detection
            self._check_va_breach(tick.price, tick.timestamp)

            # 10. Periodic recomputation (HVN/LVN/Stats/Shape)
            if self._update_count % self._config.hvn_lvn_recompute_interval == 0:
                self._recompute_periodic()

    def process_quote_tick(self, quote: QuoteTick) -> None:
        """Process a raw quote tick (bid/ask format).

        Converts to TradeTick using configured mode and processes.
        Also updates delta engine with bid/ask data.

        Args:
            quote: A QuoteTick with ask/bid prices and volumes.
        """
        # Update delta from raw quote data
        if self._delta_engine is not None:
            self._delta_engine.update_from_quote(
                quote.ask_price, quote.bid_price,
                quote.ask_volume, quote.bid_volume,
            )

        # Convert and process as trade tick
        trade = quote.to_trade_tick(mode=self._config.tick_data_mode.value)
        self.process_tick(trade)

    def process_candle(self, candle: Candle) -> None:
        """Process a single OHLCV candle through the distribution model.

        Uses the configured distribution model to spread the candle's
        volume across price levels, then updates all engines.

        Args:
            candle: An OHLCV Candle object.
        """
        with self._lock:
            # Distribute volume across price levels
            distribution = self._distribution.distribute(candle, self._bucket_engine)

            # Session boundary check
            if not self._session_started or self._session_engine.check_boundary(candle.timestamp):
                self._handle_session_transition(candle.timestamp)

            # Add each distributed price/volume pair to the aggregator
            for price, volume in distribution.items():
                self._aggregator.add(price, volume)
                self._tick_count += 1

            self._update_count += 1

            # Update POC
            self._poc_engine.update(candle.timestamp)

            # Update VWAP (use typical price as representative)
            self._vwap_engine.update(candle.typical_price, candle.volume)

            # Update IB
            self._ib_engine.update(candle.high, candle.volume / 2, candle.timestamp)
            self._ib_engine.update(candle.low, candle.volume / 2, candle.timestamp)

            # Update session range
            self._update_session_range(candle.high, candle.timestamp)
            self._update_session_range(candle.low, candle.timestamp)

            # Update adaptive distribution context
            if isinstance(self._distribution, AdaptiveDistribution):
                self._distribution.set_previous_candle(candle)

            # Periodic recomputation
            if self._update_count % self._config.hvn_lvn_recompute_interval == 0:
                self._recompute_periodic()

    def get_profile(self) -> VolumeProfileResult:
        """Get a snapshot of the current volume profile.

        Returns:
            VolumeProfileResult with all computed components.

        Complexity: O(k) for Value Area recomputation, O(1) for cached components.
        """
        with self._lock:
            result = VolumeProfileResult()

            # Histogram
            result.histogram = dict(self._aggregator.snapshot())
            if self._delta_engine:
                result.delta_histogram = dict(self._aggregator.delta_snapshot())

            # POC
            result.poc = self._poc_engine.get_poc_data()

            # Value Area (recompute for freshness)
            poc_price = self._poc_engine.current_price
            result.value_area = self._va_engine.compute(self._aggregator, poc_price)

            # VWAP
            result.vwap = self._vwap_engine.get(poc_price)

            # Initial Balance
            result.initial_balance = self._ib_engine.get()

            # HVN/LVN (from cache — updated periodically)
            result.hvns = list(self._cached_hvns)
            result.lvns = list(self._cached_lvns)

            # TPO
            if self._tpo_engine:
                result.tpo = self._tpo_engine.get_all_tpo()

            # Total volume
            result.total_volume = self._aggregator.total_volume

            # Statistics (from cache)
            if self._cached_stats:
                result.statistics = self._cached_stats

            # Shape classification (from cache)
            if self._cached_shape:
                result.shape_classification = self._cached_shape

            # Session info
            session = self._session_engine.current_session
            if session:
                result.session_info = session

            # Auction metrics
            result.auction_metrics = self._compute_auction_metrics(result)

            # Naked/Virgin POCs
            result.naked_pocs = self._naked_poc_tracker.active_naked_pocs
            result.virgin_pocs = self._naked_poc_tracker.virgin_pocs

            # Data quality
            result.data_quality = DataQuality(
                source_type="tick",
                distribution_model="none",
                confidence=1.0,
                tick_count=self._tick_count,
            )

            # Metadata
            result.config = self._config
            result.timestamp = datetime.utcnow()

            return result

    def get_composite_profile(self, lookback: Optional[int] = None) -> Optional[VolumeProfileResult]:
        """Get a composite profile merged from the last N sessions.

        Args:
            lookback: Number of sessions to merge. Uses config default if None.

        Returns:
            Composite VolumeProfileResult, or None if insufficient sessions.
        """
        n = lookback or self._config.composite_length
        sessions = self._session_engine.get_last_n_sessions(n)

        if not sessions:
            return None

        histograms = [s.histogram for s in sessions]
        return self._composite_engine.merge(histograms, n)

    def reset_session(self) -> None:
        """Manually reset the current session.

        Preserves completed session data for composite/Naked POC.
        """
        with self._lock:
            self._finalize_current_session()
            self._reset_session_engines()

    # ---- Internal Methods ----

    def _handle_session_transition(self, timestamp: datetime) -> None:
        """Handle session boundary crossing."""
        if self._session_started:
            # End previous session
            self._finalize_current_session()
            self._reset_session_engines()

        # Start new session
        session_info = self._session_engine.start_session(timestamp)
        self._ib_engine.start_session(timestamp)
        if self._tpo_engine:
            self._tpo_engine.start_session(timestamp)
        self._session_started = True

        self._events.emit(EventType.SESSION_START, session_info=session_info, timestamp=timestamp)

    def _finalize_current_session(self) -> None:
        """Save current session data before reset."""
        if self._aggregator.is_empty:
            return

        poc_price = self._poc_engine.current_price or Decimal("0")
        poc_vol = self._aggregator.max_volume

        va = self._va_engine.compute(self._aggregator, poc_price)
        vah = va.vah if va else Decimal("0")
        val = va.val if va else Decimal("0")

        # Store completed session
        self._session_engine.end_session(
            histogram=self._aggregator.snapshot(),
            poc_price=poc_price,
            poc_volume=poc_vol,
            vah=vah,
            val=val,
            total_volume=self._aggregator.total_volume,
        )

        # Add POC to naked tracker
        if poc_price != Decimal("0"):
            now = datetime.utcnow()
            self._naked_poc_tracker.add_session_poc(
                poc_price, now.date(), now,
            )

        # Check which naked POCs got broken in this session
        if self._session_high and self._session_low:
            self._naked_poc_tracker.check_broken(self._session_low, self._session_high)

        self._events.emit(EventType.SESSION_END, timestamp=datetime.utcnow())

    def _reset_session_engines(self) -> None:
        """Reset all session-scoped engines."""
        self._aggregator.reset()
        self._poc_engine.reset()
        self._vwap_engine.reset()
        self._ib_engine.reset()
        self._hvn_engine.reset()
        self._lvn_engine.reset()
        self._stats_engine.reset()
        if self._tpo_engine:
            self._tpo_engine.reset()
        if self._delta_engine:
            self._delta_engine.reset()

        self._update_count = 0
        self._tick_count = 0
        self._session_high = None
        self._session_low = None
        self._last_va_inside = None
        self._cached_hvns = []
        self._cached_lvns = []
        self._cached_stats = None
        self._cached_shape = None

    def _recompute_periodic(self) -> None:
        """Periodic recomputation of HVN/LVN/Stats/Shape (O(n))."""
        poc_price = self._poc_engine.current_price

        # HVN/LVN
        self._cached_hvns = self._hvn_engine.detect(
            self._aggregator, self._bucket_engine, poc_price
        )
        self._cached_lvns = self._lvn_engine.detect(
            self._aggregator, self._bucket_engine, poc_price, self._cached_hvns
        )

        # Statistics
        self._cached_stats = self._stats_engine.compute_full(
            self._aggregator, poc_price
        )

        # Shape classification
        va = self._va_engine.compute(self._aggregator, poc_price)
        ib = self._ib_engine.get()
        price_range = self._aggregator.price_range
        volumes = list(self._aggregator.histogram_values())

        self._cached_shape = self._shape_classifier.classify(
            statistics=self._cached_stats,
            hvns=self._cached_hvns,
            lvns=self._cached_lvns,
            value_area=va,
            initial_balance=ib,
            price_range=price_range,
            histogram_values=volumes,
        )

    def _update_session_range(self, price: Decimal, timestamp: datetime) -> None:
        """Update session high/low and emit events."""
        session = self._session_engine.current_session
        if session:
            old_high = session.session_high
            old_low = session.session_low
            session.update_price(price)

            if session.session_high > old_high and old_high > Decimal("0"):
                self._events.emit(EventType.NEW_HIGH, price=price, timestamp=timestamp)
            if session.session_low < old_low and old_low < Decimal("999999"):
                self._events.emit(EventType.NEW_LOW, price=price, timestamp=timestamp)

        if self._session_high is None or price > self._session_high:
            self._session_high = price
        if self._session_low is None or price < self._session_low:
            self._session_low = price

    def _check_va_breach(self, price: Decimal, timestamp: datetime) -> None:
        """Check if price has breached or returned to the Value Area."""
        va = self._va_engine.compute(self._aggregator)
        if va is None:
            return

        inside = va.val <= price <= va.vah

        if self._last_va_inside is not None:
            if self._last_va_inside and not inside:
                direction = "above" if price > va.vah else "below"
                self._events.emit(
                    EventType.VA_BREACH,
                    direction=direction,
                    price=price,
                    timestamp=timestamp,
                )
            elif not self._last_va_inside and inside:
                direction = "from_above" if price <= va.vah else "from_below"
                self._events.emit(
                    EventType.VA_RETURN,
                    direction=direction,
                    price=price,
                    timestamp=timestamp,
                )

        self._last_va_inside = inside

    def _compute_auction_metrics(self, profile: VolumeProfileResult):
        """Compute auction metrics from the current profile state."""
        from volume_profile.models.auction import AuctionMetrics

        metrics = AuctionMetrics()

        if profile.value_area and profile.total_volume > 0:
            metrics.acceptance = profile.value_area.va_percentage
            metrics.rejection = 1.0 - profile.value_area.va_percentage
            metrics.volume_concentration = (
                self._aggregator.max_volume / profile.total_volume
            )

        # Auction imbalance
        poc_price = self._poc_engine.current_price
        if poc_price and profile.total_volume > 0:
            vol_above = self._aggregator.volume_above(poc_price)
            vol_below = self._aggregator.volume_below(poc_price)
            metrics.auction_imbalance = (
                (vol_above - vol_below) / profile.total_volume
            )
            metrics.balance_index = 1.0 - abs(metrics.auction_imbalance)

        # Value migration
        prev = self._session_engine.get_previous_session()
        if prev and poc_price:
            metrics.value_migration = poc_price - prev.poc_price

        # Rotation factor
        metrics.rotation_factor = self._poc_engine.rotation_factor

        # Profile overlap
        if prev and profile.value_area:
            from volume_profile.models.value_area import ValueArea as VA
            prev_va = VA(
                vah=prev.vah, val=prev.val,
                va_width=prev.vah - prev.val,
                va_volume=0, va_percentage=0, target_percentage=0,
            )
            metrics.profile_overlap = ValueAreaEngine.compute_overlap(
                profile.value_area, prev_va
            )

        # Delta
        if self._delta_engine:
            metrics.cumulative_delta = self._delta_engine.cumulative_delta
            if poc_price:
                metrics.delta_at_poc = self._delta_engine.get_delta_at_poc(poc_price)

        return metrics

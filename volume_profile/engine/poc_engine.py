"""
POC (Point of Control) Engine for the Volume Profile Engine.

Wraps the VolumeAggregator's incremental max-volume tracking
with developing POC history, migration, velocity, and persistence metrics.

The POC is always O(1) to query — it's tracked incrementally
by the VolumeAggregator, not by scanning the histogram.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple

from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.models.poc import POCData


class POCEngine:
    """Tracks the Point of Control with developing history.

    The POC is the price level with the highest accumulated volume.
    This engine adds temporal tracking on top of the VolumeAggregator's
    raw max-volume price.

    Features:
        - Developing POC: time series of POC values [(timestamp, price), ...]
        - POC Migration: net movement from initial POC position
        - POC Velocity: rate of change (ticks per minute)
        - POC Persistence: how long POC has stayed at current level
        - Shift detection: fires when POC moves to a new price level

    Complexity:
        update: O(1) (reads VolumeAggregator's max_volume_price)
        get_poc_data: O(1) for current POC, O(n) for full history

    Example:
        >>> poc_engine = POCEngine(aggregator, bucket_engine)
        >>> poc_engine.update(timestamp)
        >>> poc_data = poc_engine.get_poc_data()
        >>> print(poc_data.price, poc_data.persistence)
    """

    def __init__(
        self,
        aggregator: VolumeAggregator,
        bucket_engine: PriceBucketEngine,
    ) -> None:
        """Initialize the POC Engine.

        Args:
            aggregator: The VolumeAggregator to read POC from.
            bucket_engine: For distance computation in ticks.
        """
        self._aggregator = aggregator
        self._bucket_engine = bucket_engine

        # Developing POC history
        self._history: List[Tuple[datetime, Decimal]] = []

        # Current state
        self._current_price: Optional[Decimal] = None
        self._previous_price: Optional[Decimal] = None
        self._initial_price: Optional[Decimal] = None
        self._persistence: int = 0  # Updates at current level
        self._update_count: int = 0
        self._last_shift_time: Optional[datetime] = None

    def update(self, timestamp: datetime) -> bool:
        """Update the developing POC with the current aggregator state.

        Call this after each tick/update to record the developing POC.

        Args:
            timestamp: Timestamp of the current update.

        Returns:
            True if the POC shifted to a new price level, False otherwise.

        Complexity: O(1).
        """
        current_poc = self._aggregator.max_volume_price
        if current_poc is None:
            return False

        self._update_count += 1
        poc_shifted = False

        if self._current_price is None:
            # First POC
            self._current_price = current_poc
            self._initial_price = current_poc
            self._persistence = 1
        elif current_poc != self._current_price:
            # POC shifted
            self._previous_price = self._current_price
            self._current_price = current_poc
            self._persistence = 1
            self._last_shift_time = timestamp
            poc_shifted = True
        else:
            # POC unchanged
            self._persistence += 1

        # Record in history
        self._history.append((timestamp, current_poc))

        return poc_shifted

    def get_poc_data(self) -> POCData:
        """Get the current POC data with all metrics.

        Returns:
            POCData with current price, volume, history, migration, etc.

        Complexity: O(1) for current data, history is referenced (not copied).
        """
        poc_data = POCData(
            price=self._current_price or Decimal("0"),
            volume=self._aggregator.max_volume if self._current_price else 0.0,
            history=self._history,
            persistence=self._persistence,
            previous_price=self._previous_price,
        )

        # Compute migration
        if self._initial_price is not None and self._current_price is not None:
            poc_data.migration = self._current_price - self._initial_price

        # Compute velocity (ticks per minute)
        poc_data.velocity = self._compute_velocity()

        return poc_data

    @property
    def current_price(self) -> Optional[Decimal]:
        """Current POC price level."""
        return self._current_price

    @property
    def current_volume(self) -> float:
        """Current POC volume."""
        return self._aggregator.max_volume

    @property
    def has_shifted(self) -> bool:
        """True if POC has moved from its initial position."""
        return (
            self._initial_price is not None
            and self._current_price is not None
            and self._current_price != self._initial_price
        )

    @property
    def shift_count(self) -> int:
        """Number of times the POC has changed price levels."""
        if len(self._history) < 2:
            return 0
        count = 0
        for i in range(1, len(self._history)):
            if self._history[i][1] != self._history[i - 1][1]:
                count += 1
        return count

    @property
    def rotation_factor(self) -> int:
        """Count of direction changes in POC movement.

        A direction change occurs when the POC reverses from
        moving up to moving down, or vice versa.
        """
        if len(self._history) < 3:
            return 0

        rotations = 0
        prev_direction = None

        for i in range(1, len(self._history)):
            diff = self._history[i][1] - self._history[i - 1][1]
            if diff == 0:
                continue

            direction = 1 if diff > 0 else -1
            if prev_direction is not None and direction != prev_direction:
                rotations += 1
            prev_direction = direction

        return rotations

    def _compute_velocity(self) -> float:
        """Compute POC velocity in ticks per minute.

        Uses the last 10 POC shifts to estimate velocity.

        Returns:
            POC velocity (ticks per minute). 0.0 if insufficient data.
        """
        if len(self._history) < 2:
            return 0.0

        # Find recent shifts
        shifts = []
        for i in range(1, len(self._history)):
            if self._history[i][1] != self._history[i - 1][1]:
                shifts.append(i)

        if len(shifts) < 2:
            return 0.0

        # Use last 10 shifts
        recent = shifts[-10:]
        first_idx = recent[0]
        last_idx = recent[-1]

        time_span = (
            self._history[last_idx][0] - self._history[first_idx][0]
        ).total_seconds()

        if time_span <= 0:
            return 0.0

        price_moved = abs(
            self._history[last_idx][1] - self._history[first_idx][1]
        )
        ticks_moved = abs(
            self._bucket_engine.distance(
                self._history[first_idx][1], self._history[last_idx][1]
            )
        )

        minutes = time_span / 60.0
        return ticks_moved / minutes if minutes > 0 else 0.0

    def reset(self) -> None:
        """Reset for a new session."""
        self._history.clear()
        self._current_price = None
        self._previous_price = None
        self._initial_price = None
        self._persistence = 0
        self._update_count = 0
        self._last_shift_time = None

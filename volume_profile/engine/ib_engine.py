"""
Initial Balance (IB) Engine for the Volume Profile Engine.

Tracks the price range established during the first N minutes
of a trading session. After the IB period ends, tracks price
extensions beyond the IB boundaries.

The Initial Balance is a key Market Profile concept used to
gauge the session type (trend day, range day, neutral day).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from volume_profile.models.value_area import InitialBalance


class IBEngine:
    """Tracks the Initial Balance and post-IB extensions.

    The Initial Balance (IB) is the price range of the first N minutes
    of a session (default: 60 minutes). After IB completion:
        - Extensions above IB High are counted.
        - Extensions below IB Low are counted.
        - Current IB ratio = session range / IB range.

    Complexity:
        update: O(1)
        get: O(1)

    Example:
        >>> ib_engine = IBEngine(ib_minutes=60)
        >>> ib_engine.start_session(session_start_time)
        >>> ib_engine.update(price, volume, timestamp)
        >>> ib = ib_engine.get()
        >>> print(ib.ib_high, ib.ib_low, ib.extensions_above)
    """

    def __init__(self, ib_minutes: int = 60) -> None:
        """Initialize the IB Engine.

        Args:
            ib_minutes: Duration of the initial balance period in minutes.
        """
        self._ib_minutes = ib_minutes
        self._session_start: Optional[datetime] = None
        self._ib_end_time: Optional[datetime] = None

        # IB tracking
        self._ib_high: Optional[Decimal] = None
        self._ib_low: Optional[Decimal] = None
        self._ib_volume: float = 0.0
        self._ib_complete: bool = False

        # Post-IB extension tracking
        self._extensions_above: int = 0
        self._extensions_below: int = 0
        self._was_above: bool = False
        self._was_below: bool = False

        # Session range tracking (for IB ratio)
        self._session_high: Optional[Decimal] = None
        self._session_low: Optional[Decimal] = None

    def start_session(self, session_start: datetime) -> None:
        """Mark the start of a new session.

        Args:
            session_start: The session's start timestamp.
        """
        self._session_start = session_start
        self._ib_end_time = session_start + timedelta(minutes=self._ib_minutes)
        self._ib_high = None
        self._ib_low = None
        self._ib_volume = 0.0
        self._ib_complete = False
        self._extensions_above = 0
        self._extensions_below = 0
        self._was_above = False
        self._was_below = False
        self._session_high = None
        self._session_low = None

    def update(self, price: Decimal, volume: float, timestamp: datetime) -> None:
        """Update IB tracking with a new trade.

        Args:
            price: Trade price.
            volume: Trade volume.
            timestamp: Trade timestamp.

        Complexity: O(1).
        """
        # Update session range
        if self._session_high is None or price > self._session_high:
            self._session_high = price
        if self._session_low is None or price < self._session_low:
            self._session_low = price

        if not self._ib_complete:
            # Still in IB period
            if self._ib_end_time is not None and timestamp >= self._ib_end_time:
                # IB period just ended
                self._ib_complete = True
                # Fall through to post-IB tracking
            else:
                # Update IB range
                if self._ib_high is None or price > self._ib_high:
                    self._ib_high = price
                if self._ib_low is None or price < self._ib_low:
                    self._ib_low = price
                self._ib_volume += volume
                return

        # Post-IB extension tracking
        if self._ib_high is not None and price > self._ib_high:
            if not self._was_above:
                self._extensions_above += 1
                self._was_above = True
            self._was_below = False
        elif self._ib_low is not None and price < self._ib_low:
            if not self._was_below:
                self._extensions_below += 1
                self._was_below = True
            self._was_above = False
        else:
            # Price back inside IB
            self._was_above = False
            self._was_below = False

    def get(self) -> InitialBalance:
        """Get the current Initial Balance data.

        Returns:
            InitialBalance with range, volume, extensions, and ratio.

        Complexity: O(1).
        """
        ib = InitialBalance(ib_minutes=self._ib_minutes)

        if self._ib_high is not None and self._ib_low is not None:
            ib.ib_high = self._ib_high
            ib.ib_low = self._ib_low
            ib.ib_range = self._ib_high - self._ib_low
            ib.ib_mid = (self._ib_high + self._ib_low) / 2
            ib.ib_volume = self._ib_volume
            ib.is_complete = self._ib_complete
            ib.extensions_above = self._extensions_above
            ib.extensions_below = self._extensions_below

            # Compute IB ratio
            if ib.ib_range > 0 and self._session_high and self._session_low:
                session_range = self._session_high - self._session_low
                ib.current_ib_ratio = float(session_range / ib.ib_range)

        return ib

    @property
    def is_complete(self) -> bool:
        """True once the IB period has ended."""
        return self._ib_complete

    def reset(self) -> None:
        """Reset for a new session."""
        self._session_start = None
        self._ib_end_time = None
        self._ib_high = None
        self._ib_low = None
        self._ib_volume = 0.0
        self._ib_complete = False
        self._extensions_above = 0
        self._extensions_below = 0
        self._was_above = False
        self._was_below = False
        self._session_high = None
        self._session_low = None

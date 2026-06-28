"""
Session information data model.

Tracks session boundaries, type, and state for the Volume Profile Engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Optional

from volume_profile.config import SessionType


@dataclass
class SessionInfo:
    """Information about the current or completed trading session.

    Attributes:
        session_type: Type of session (daily, weekly, Asian, etc.).
        start_time: Session start timestamp (UTC-aware).
        end_time: Session end timestamp (UTC-aware). None if still active.
        timezone: Timezone name used for this session.
        is_active: True if the session is currently in progress.
        session_high: Highest price seen in this session.
        session_low: Lowest price seen in this session.
        tick_count: Number of ticks processed in this session.
        session_index: Sequential session number (for composite tracking).
    """

    session_type: SessionType = SessionType.DAILY
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    timezone: str = "UTC"
    is_active: bool = False
    session_high: Decimal = Decimal("0")
    session_low: Decimal = Decimal("999999")
    tick_count: int = 0
    session_index: int = 0

    @property
    def session_range(self) -> Decimal:
        """Full session price range (high - low)."""
        if self.session_high == Decimal("0") or self.session_low == Decimal("999999"):
            return Decimal("0")
        return self.session_high - self.session_low

    def update_price(self, price: Decimal) -> None:
        """Update session high/low with a new price.

        Args:
            price: The new trade price to incorporate.
        """
        if price > self.session_high:
            self.session_high = price
        if price < self.session_low:
            self.session_low = price
        self.tick_count += 1

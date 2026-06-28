"""
TPO (Time Price Opportunity) Engine for the Volume Profile Engine.

Tracks time-at-price using letter-labeled periods (A–Z, a–z).
This is the classic Market Profile concept complementing volume-at-price.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict, Optional

from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.models.tpo import TPOData
from volume_profile.utils.time_utils import get_tpo_label


class TPOEngine:
    """Tracks Time Price Opportunity per price level.

    Each configurable time period (default 30 minutes) is assigned
    a letter label (A, B, C, ...). When price visits a level during
    a period, that period's label is recorded.

    Complexity:
        update: O(1)
        get_tpo: O(1) per level

    Example:
        Prices visited during period A (09:30–10:00):
            1.10000, 1.10001, 1.10002
        Prices visited during period B (10:00–10:30):
            1.10001, 1.10002, 1.10003

        Result:
            1.10000 → TPO count=1, periods=["A"]
            1.10001 → TPO count=2, periods=["A", "B"]
            1.10002 → TPO count=2, periods=["A", "B"]
            1.10003 → TPO count=1, periods=["B"]
    """

    def __init__(
        self,
        bucket_engine: PriceBucketEngine,
        period_minutes: int = 30,
    ) -> None:
        """Initialize the TPO Engine.

        Args:
            bucket_engine: For price quantization.
            period_minutes: Duration of each TPO period in minutes.
        """
        self._bucket_engine = bucket_engine
        self._period_minutes = period_minutes
        self._tpo_data: Dict[Decimal, TPOData] = {}
        self._session_start: Optional[datetime] = None
        self._current_period: Optional[str] = None

    def start_session(self, session_start: datetime) -> None:
        """Mark the start of a new session for TPO labeling.

        Args:
            session_start: Session start timestamp.
        """
        self._session_start = session_start

    def update(self, price: Decimal, timestamp: datetime) -> None:
        """Record a price visit at the given timestamp.

        Args:
            price: Trade price (will be quantized).
            timestamp: Trade timestamp.

        Complexity: O(1).
        """
        if self._session_start is None:
            self._session_start = timestamp

        quantized = self._bucket_engine.quantize(price)

        # Determine TPO period label
        label = get_tpo_label(timestamp, self._session_start, self._period_minutes)

        # Get or create TPO data for this price level
        if quantized not in self._tpo_data:
            self._tpo_data[quantized] = TPOData(
                price=quantized,
                first_visit=timestamp,
            )

        tpo = self._tpo_data[quantized]

        # Add the period label if not already present
        if label not in tpo.time_periods:
            tpo.time_periods.append(label)
            tpo.tpo_count += 1

        # Update last visit
        tpo.last_visit = timestamp

    def get_tpo(self, price: Decimal) -> Optional[TPOData]:
        """Get TPO data for a specific price level.

        Args:
            price: The price level (will be quantized).

        Returns:
            TPOData for the level, or None if never visited.
        """
        quantized = self._bucket_engine.quantize(price)
        return self._tpo_data.get(quantized)

    def get_all_tpo(self) -> Dict[Decimal, TPOData]:
        """Get all TPO data.

        Returns:
            Dictionary of price → TPOData.
        """
        return dict(self._tpo_data)

    @property
    def max_tpo_count(self) -> int:
        """Maximum TPO count across all levels."""
        if not self._tpo_data:
            return 0
        return max(t.tpo_count for t in self._tpo_data.values())

    @property
    def max_tpo_price(self) -> Optional[Decimal]:
        """Price level with the highest TPO count (time-based POC)."""
        if not self._tpo_data:
            return None
        return max(self._tpo_data.values(), key=lambda t: t.tpo_count).price

    def reset(self) -> None:
        """Reset for a new session."""
        self._tpo_data.clear()
        self._session_start = None
        self._current_period = None

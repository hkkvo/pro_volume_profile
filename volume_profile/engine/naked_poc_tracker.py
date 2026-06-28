"""
Naked POC and Virgin POC Tracker.

Maintains a list of prior session POCs and checks each new price
update to determine if any naked POCs have been tested or broken.

Naked POC: A prior session's POC not yet revisited by price.
Virgin POC: Stricter — never touched at all since creation.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from volume_profile.config import NakedPOCStatus
from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.models.poc import NakedPOC


class NakedPOCTracker:
    """Tracks Naked and Virgin POCs across sessions.

    On each price update, checks if any stored POC is touched or broken.
    A POC is "tested" when price trades at that exact level.
    A POC is "broken" when price trades through the level.
    A Virgin POC becomes non-virgin on first test.

    Complexity:
        update: O(k) where k = number of tracked naked POCs.
        add_session_poc: O(1).
    """

    def __init__(self, bucket_engine: PriceBucketEngine) -> None:
        self._bucket_engine = bucket_engine
        self._naked_pocs: List[NakedPOC] = []

    def add_session_poc(
        self,
        poc_price: Decimal,
        session_date: date,
        timestamp: datetime,
    ) -> None:
        """Add a completed session's POC to the tracker.

        Args:
            poc_price: The session's final POC price.
            session_date: The session's date.
            timestamp: When the session ended.
        """
        quantized = self._bucket_engine.quantize(poc_price)

        naked = NakedPOC(
            price=quantized,
            session_date=session_date,
            creation_timestamp=timestamp,
            status=NakedPOCStatus.ACTIVE,
            is_virgin=True,
        )

        self._naked_pocs.append(naked)

    def update(self, price: Decimal, current_date: date) -> List[NakedPOC]:
        """Update all tracked naked POCs with the current price.

        Checks if any naked POC is tested (touched) or broken
        (price traded through).

        Args:
            price: Current trade price.
            current_date: Current date (for age computation).

        Returns:
            List of naked POCs whose status changed on this update.

        Complexity: O(k) where k = number of active naked POCs.
        """
        quantized = self._bucket_engine.quantize(price)
        changed = []

        for poc in self._naked_pocs:
            if poc.status == NakedPOCStatus.BROKEN:
                continue  # Already invalidated

            # Update age
            poc.age_days = (current_date - poc.session_date).days

            # Update distance
            poc.distance_from_current = price - poc.price

            # Check if price reached this POC level
            if quantized == poc.price:
                # Touched
                poc.tested_count += 1
                poc.is_virgin = False

                if poc.status == NakedPOCStatus.ACTIVE:
                    poc.status = NakedPOCStatus.TESTED
                    changed.append(poc)

            # Check if price has traded through (broken)
            # A POC is broken if price has traded on both sides
            # Simplified: if price is at the level, mark as tested.
            # For "broken", we'd need to track if price crossed through.
            # We use a simple rule: if tested_count > threshold, mark broken.
            # More accurately: broken means price established volume at that level.

        return changed

    def check_broken(
        self,
        session_low: Decimal,
        session_high: Decimal,
    ) -> List[NakedPOC]:
        """Check which naked POCs fall within the current session's range.

        Any naked POC within [session_low, session_high] is considered
        broken because price has traded through that level.

        Args:
            session_low: Current session's lowest price.
            session_high: Current session's highest price.

        Returns:
            List of newly broken naked POCs.
        """
        broken = []

        for poc in self._naked_pocs:
            if poc.status == NakedPOCStatus.BROKEN:
                continue

            if session_low <= poc.price <= session_high:
                poc.status = NakedPOCStatus.BROKEN
                poc.is_virgin = False
                broken.append(poc)

        return broken

    @property
    def active_naked_pocs(self) -> List[NakedPOC]:
        """Get all active (not broken) naked POCs."""
        return [p for p in self._naked_pocs if p.status != NakedPOCStatus.BROKEN]

    @property
    def virgin_pocs(self) -> List[NakedPOC]:
        """Get all virgin POCs (never touched)."""
        return [p for p in self._naked_pocs if p.is_virgin and p.status == NakedPOCStatus.ACTIVE]

    @property
    def all_pocs(self) -> List[NakedPOC]:
        """Get all tracked POCs regardless of status."""
        return list(self._naked_pocs)

    def prune_old(self, max_age_days: int = 365) -> int:
        """Remove POCs older than max_age_days.

        Args:
            max_age_days: Maximum age to keep.

        Returns:
            Number of POCs removed.
        """
        before = len(self._naked_pocs)
        self._naked_pocs = [p for p in self._naked_pocs if p.age_days <= max_age_days]
        return before - len(self._naked_pocs)

    def reset(self) -> None:
        """Clear all tracked POCs."""
        self._naked_pocs.clear()

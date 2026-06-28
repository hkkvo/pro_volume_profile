"""
Session Engine for the Volume Profile Engine.

Manages session boundaries, detects session transitions,
triggers profile resets, and preserves completed sessions
for composite profile merging and Naked POC tracking.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from sortedcontainers import SortedDict

from volume_profile.config import SessionType, VolumeProfileConfig
from volume_profile.models.session import SessionInfo
from volume_profile.utils.time_utils import get_session_boundaries, get_session_date_key


class CompletedSession:
    """Stores the essential data from a completed session for composite merging."""

    __slots__ = ("session_key", "histogram", "poc_price", "poc_volume",
                 "vah", "val", "total_volume", "session_info")

    def __init__(
        self,
        session_key: str,
        histogram: SortedDict,
        poc_price: Decimal,
        poc_volume: float,
        vah: Decimal,
        val: Decimal,
        total_volume: float,
        session_info: SessionInfo,
    ):
        self.session_key = session_key
        self.histogram = histogram
        self.poc_price = poc_price
        self.poc_volume = poc_volume
        self.vah = vah
        self.val = val
        self.total_volume = total_volume
        self.session_info = session_info


class SessionEngine:
    """Manages session lifecycle and boundary detection.

    Responsibilities:
        - Detect when a tick crosses a session boundary.
        - Trigger session reset (new profile).
        - Store completed session data for composite/Naked POC.
        - Track session count for composite lookback.

    Complexity:
        check_boundary: O(1)
        store_session: O(n) for histogram copy
    """

    def __init__(self, config: VolumeProfileConfig) -> None:
        self._config = config
        self._session_type = config.session_type
        self._current_session: Optional[SessionInfo] = None
        self._current_boundaries: Optional[Tuple[datetime, datetime]] = None
        self._completed_sessions: List[CompletedSession] = []
        self._session_index: int = 0

    def check_boundary(self, timestamp: datetime) -> bool:
        """Check if a timestamp crosses the current session boundary.

        Args:
            timestamp: The tick's timestamp.

        Returns:
            True if a new session should start (boundary crossed).
        """
        if self._current_boundaries is None:
            return True  # No session started yet

        _, end = self._current_boundaries
        return timestamp > end

    def start_session(self, timestamp: datetime) -> SessionInfo:
        """Start a new session at the given timestamp.

        Args:
            timestamp: The first tick's timestamp of the new session.

        Returns:
            New SessionInfo for the started session.
        """
        start, end = get_session_boundaries(timestamp, self._session_type)
        self._current_boundaries = (start, end)
        self._session_index += 1

        self._current_session = SessionInfo(
            session_type=self._session_type,
            start_time=start,
            end_time=end,
            timezone="UTC",
            is_active=True,
            session_index=self._session_index,
        )

        return self._current_session

    def end_session(
        self,
        histogram: SortedDict,
        poc_price: Decimal,
        poc_volume: float,
        vah: Decimal,
        val: Decimal,
        total_volume: float,
    ) -> CompletedSession:
        """End the current session and store it for composite/Naked POC.

        Args:
            histogram: The session's final histogram (will be copied).
            poc_price: Final POC price.
            poc_volume: Volume at POC.
            vah: Final Value Area High.
            val: Final Value Area Low.
            total_volume: Total session volume.

        Returns:
            The CompletedSession record.
        """
        if self._current_session is not None:
            self._current_session.is_active = False

        session_key = ""
        if self._current_boundaries:
            session_key = f"{self._current_boundaries[0].date().isoformat()}_{self._session_type.value}"

        completed = CompletedSession(
            session_key=session_key,
            histogram=SortedDict(histogram),
            poc_price=poc_price,
            poc_volume=poc_volume,
            vah=vah,
            val=val,
            total_volume=total_volume,
            session_info=self._current_session or SessionInfo(),
        )

        self._completed_sessions.append(completed)

        return completed

    @property
    def current_session(self) -> Optional[SessionInfo]:
        return self._current_session

    @property
    def completed_sessions(self) -> List[CompletedSession]:
        return self._completed_sessions

    def get_previous_session(self) -> Optional[CompletedSession]:
        """Get the most recently completed session."""
        if self._completed_sessions:
            return self._completed_sessions[-1]
        return None

    def get_last_n_sessions(self, n: int) -> List[CompletedSession]:
        """Get the last N completed sessions for composite merging."""
        return self._completed_sessions[-n:]

    def reset(self) -> None:
        """Full reset (clears completed sessions too)."""
        self._current_session = None
        self._current_boundaries = None
        self._completed_sessions.clear()
        self._session_index = 0

"""
Time and session boundary utilities for the Volume Profile Engine.

Handles:
    - Epoch millisecond → datetime conversion.
    - Session boundary computation for all supported session types.
    - TPO letter labeling (A–Z, a–z for 30-minute periods).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone, time
from decimal import Decimal
from typing import Optional, Tuple

from volume_profile.config import SessionType, DEFAULT_SESSION_TIMES


def ms_to_datetime(timestamp_ms: int) -> datetime:
    """Convert Unix epoch milliseconds to a UTC-aware datetime.

    Args:
        timestamp_ms: Unix timestamp in milliseconds.

    Returns:
        UTC-aware datetime object.

    Example:
        >>> ms_to_datetime(1738533607171)
        datetime.datetime(2025, 2, 3, 1, 0, 7, 171000, tzinfo=datetime.timezone.utc)
    """
    return datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc)


def datetime_to_ms(dt: datetime) -> int:
    """Convert a datetime to Unix epoch milliseconds.

    Args:
        dt: A datetime object (timezone-aware recommended).

    Returns:
        Unix timestamp in milliseconds.
    """
    return int(dt.timestamp() * 1000)


def get_session_boundaries(
    dt: datetime,
    session_type: SessionType,
    custom_start: Optional[time] = None,
    custom_end: Optional[time] = None,
) -> Tuple[datetime, datetime]:
    """Compute session start and end times for a given datetime.

    Args:
        dt: The reference datetime (UTC-aware).
        session_type: The type of session.
        custom_start: Start time for CUSTOM session type.
        custom_end: End time for CUSTOM session type.

    Returns:
        (session_start, session_end) as UTC-aware datetimes.

    Edge Cases:
        - For DAILY, uses the calendar day in UTC.
        - For WEEKLY, Monday 00:00 to Friday 23:59:59.
        - For named sessions (Asian, London, NY), uses DEFAULT_SESSION_TIMES.
    """
    tz = timezone.utc
    date = dt.date()

    if session_type == SessionType.DAILY:
        start = datetime.combine(date, time(0, 0), tzinfo=tz)
        end = datetime.combine(date, time(23, 59, 59, 999999), tzinfo=tz)
        return (start, end)

    elif session_type == SessionType.WEEKLY:
        # Monday of the current week
        monday = date - timedelta(days=date.weekday())
        friday = monday + timedelta(days=4)
        start = datetime.combine(monday, time(0, 0), tzinfo=tz)
        end = datetime.combine(friday, time(23, 59, 59, 999999), tzinfo=tz)
        return (start, end)

    elif session_type == SessionType.MONTHLY:
        first_day = date.replace(day=1)
        # Last day of month
        if date.month == 12:
            last_day = date.replace(year=date.year + 1, month=1, day=1) - timedelta(
                days=1
            )
        else:
            last_day = date.replace(month=date.month + 1, day=1) - timedelta(days=1)
        start = datetime.combine(first_day, time(0, 0), tzinfo=tz)
        end = datetime.combine(last_day, time(23, 59, 59, 999999), tzinfo=tz)
        return (start, end)

    elif session_type == SessionType.QUARTERLY:
        quarter_start_month = ((date.month - 1) // 3) * 3 + 1
        first_day = date.replace(month=quarter_start_month, day=1)
        # End of quarter
        quarter_end_month = quarter_start_month + 2
        if quarter_end_month == 12:
            last_day = date.replace(year=date.year + 1, month=1, day=1) - timedelta(
                days=1
            )
        else:
            last_day = date.replace(month=quarter_end_month + 1, day=1) - timedelta(
                days=1
            )
        start = datetime.combine(first_day, time(0, 0), tzinfo=tz)
        end = datetime.combine(last_day, time(23, 59, 59, 999999), tzinfo=tz)
        return (start, end)

    elif session_type == SessionType.YEARLY:
        start = datetime.combine(date.replace(month=1, day=1), time(0, 0), tzinfo=tz)
        end = datetime.combine(
            date.replace(month=12, day=31), time(23, 59, 59, 999999), tzinfo=tz
        )
        return (start, end)

    elif session_type in DEFAULT_SESSION_TIMES:
        sh, sm, eh, em = DEFAULT_SESSION_TIMES[session_type]
        start = datetime.combine(date, time(sh, sm), tzinfo=tz)
        end = datetime.combine(date, time(eh, em), tzinfo=tz)
        # Handle overnight sessions (end < start)
        if end <= start:
            end += timedelta(days=1)
        return (start, end)

    elif session_type == SessionType.CUSTOM:
        if custom_start is None or custom_end is None:
            raise ValueError(
                "custom_start and custom_end must be provided for CUSTOM session type."
            )
        start = datetime.combine(date, custom_start, tzinfo=tz)
        end = datetime.combine(date, custom_end, tzinfo=tz)
        if end <= start:
            end += timedelta(days=1)
        return (start, end)

    elif session_type == SessionType.RTH:
        # Default RTH: 09:30–16:00 ET (14:30–21:00 UTC)
        # This should be overridden by instrument config
        start = datetime.combine(date, time(14, 30), tzinfo=tz)
        end = datetime.combine(date, time(21, 0), tzinfo=tz)
        return (start, end)

    elif session_type == SessionType.EXTENDED:
        # Extended = complement of RTH (overnight)
        rth_start, rth_end = get_session_boundaries(dt, SessionType.RTH)
        # Previous day's RTH end to today's RTH start
        start = rth_end - timedelta(days=1)
        end = rth_start
        return (start, end)

    else:
        # Fallback to daily
        start = datetime.combine(date, time(0, 0), tzinfo=tz)
        end = datetime.combine(date, time(23, 59, 59, 999999), tzinfo=tz)
        return (start, end)


def is_in_session(
    dt: datetime,
    session_type: SessionType,
    custom_start: Optional[time] = None,
    custom_end: Optional[time] = None,
) -> bool:
    """Check if a datetime falls within a session.

    Args:
        dt: The datetime to check.
        session_type: The session type.
        custom_start: Custom session start (for CUSTOM type).
        custom_end: Custom session end (for CUSTOM type).

    Returns:
        True if dt is within the session boundaries.
    """
    start, end = get_session_boundaries(dt, session_type, custom_start, custom_end)
    return start <= dt <= end


# TPO label generation
# Standard Market Profile uses 30-minute periods:
# A=first period, B=second, ..., Z=26th, a=27th, ..., z=52nd
_TPO_LABELS = (
    [chr(i) for i in range(ord("A"), ord("Z") + 1)]
    + [chr(i) for i in range(ord("a"), ord("z") + 1)]
)


def get_tpo_label(
    dt: datetime,
    session_start: datetime,
    period_minutes: int = 30,
) -> str:
    """Get the TPO period label for a given timestamp.

    Labels are assigned sequentially from session start:
    A, B, C, ..., Z, a, b, ..., z (up to 52 periods).

    Args:
        dt: The timestamp of the trade.
        session_start: The session start time.
        period_minutes: Duration of each TPO period in minutes (default 30).

    Returns:
        A single-character label (e.g., "A", "B", "z").
        Returns "?" if the period index exceeds 52.

    Example:
        For a session starting at 09:30 with 30-min periods:
        - 09:30–09:59 → "A"
        - 10:00–10:29 → "B"
        - 10:30–10:59 → "C"
    """
    elapsed = (dt - session_start).total_seconds()
    if elapsed < 0:
        return "?"

    period_index = int(elapsed / (period_minutes * 60))

    if period_index < len(_TPO_LABELS):
        return _TPO_LABELS[period_index]
    return "?"


def get_session_date_key(dt: datetime, session_type: SessionType) -> str:
    """Generate a string key for session identification.

    Args:
        dt: Datetime within the session.
        session_type: Session type.

    Returns:
        A string key like "2025-02-03_daily" for session lookup.
    """
    start, _ = get_session_boundaries(dt, session_type)
    return f"{start.date().isoformat()}_{session_type.value}"

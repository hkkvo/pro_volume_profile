"""
Auto-detect data format from CSV header columns.

Determines whether a file contains tick data (bid/ask quotes)
or OHLCV candle data, and returns the appropriate data type string.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

from volume_profile.exceptions import DataFormatError


# Column signatures for each data type
_TICK_SIGNATURES = [
    {"timestamp", "askprice", "bidprice", "askvolume", "bidvolume"},
    {"timestamp", "ask_price", "bid_price", "ask_volume", "bid_volume"},
    {"timestamp", "ask", "bid", "askvol", "bidvol"},
]

_OHLCV_REQUIRED = {"open", "high", "low", "close", "volume"}
_OHLCV_TIMESTAMP_COLS = {"timestamp", "date", "time", "datetime"}


def detect_data_type(filepath: str | Path) -> str:
    """Auto-detect the data format of a CSV file from its header.

    Args:
        filepath: Path to the CSV file.

    Returns:
        "tick" if the file contains bid/ask tick data.
        "ohlcv" if the file contains OHLCV candle data.

    Raises:
        DataFormatError: If the format cannot be determined.
        FileNotFoundError: If the file doesn't exist.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"File not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)

    if header is None:
        raise DataFormatError(f"Empty file: {filepath}")

    header_clean = {col.strip().lower() for col in header}

    # Check tick format first (more specific)
    for sig in _TICK_SIGNATURES:
        if sig.issubset(header_clean):
            return "tick"

    # Check OHLCV format
    # Need at least the OHLCV columns plus some timestamp column
    has_ohlcv = _OHLCV_REQUIRED.issubset(header_clean) or {
        "o", "h", "l", "c", "v"
    }.issubset(header_clean)
    has_timestamp = bool(header_clean & _OHLCV_TIMESTAMP_COLS)

    if has_ohlcv and has_timestamp:
        return "ohlcv"

    raise DataFormatError(
        f"Cannot determine data format from header: {header}. "
        f"Expected tick data (askPrice, bidPrice, ...) or OHLCV (open, high, low, close, volume)."
    )


def detect_ohlcv_timeframe(filepath: str | Path, sample_rows: int = 10) -> str:
    """Attempt to detect the timeframe of an OHLCV file.

    Examines the time difference between consecutive rows to estimate
    whether data is 1-second, 1-minute, 5-minute, 15-minute, daily, or weekly.

    Args:
        filepath: Path to the OHLCV CSV file.
        sample_rows: Number of consecutive rows to sample.

    Returns:
        One of: "1s", "1m", "5m", "15m", "1h", "4h", "1d", "1w", "unknown".
    """
    from volume_profile.data.ohlcv_parser import parse_ohlcv_csv

    timestamps = []
    for i, candle in enumerate(parse_ohlcv_csv(filepath)):
        timestamps.append(candle.timestamp)
        if i >= sample_rows:
            break

    if len(timestamps) < 2:
        return "unknown"

    # Compute median time difference
    diffs = []
    for i in range(1, len(timestamps)):
        diff_seconds = (timestamps[i] - timestamps[i - 1]).total_seconds()
        if diff_seconds > 0:
            diffs.append(diff_seconds)

    if not diffs:
        return "unknown"

    diffs.sort()
    median_diff = diffs[len(diffs) // 2]

    # Classify
    if median_diff <= 2:
        return "1s"
    elif median_diff <= 90:
        return "1m"
    elif median_diff <= 450:
        return "5m"
    elif median_diff <= 1200:
        return "15m"
    elif median_diff <= 5400:
        return "1h"
    elif median_diff <= 21600:
        return "4h"
    elif median_diff <= 172800:
        return "1d"
    elif median_diff <= 864000:
        return "1w"
    else:
        return "unknown"

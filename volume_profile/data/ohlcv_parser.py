"""
OHLCV data parser for the Volume Profile Engine.

Parses CSV files with columns: timestamp, open, high, low, close, volume.
Yields Candle objects for use with distribution models.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Generator, Optional, Tuple

from volume_profile.models.candle import Candle
from volume_profile.exceptions import DataFormatError


def parse_ohlcv_csv(
    filepath: str | Path,
    date_range: Optional[Tuple[datetime, datetime]] = None,
) -> Generator[Candle, None, None]:
    """Parse an OHLCV CSV file and yield Candle objects.

    Supports timestamp formats:
        - ISO 8601 (e.g., "2025-02-03 00:00:00+00:00")
        - Unix epoch seconds (e.g., "1738533600")
        - Unix epoch milliseconds (e.g., "1738533600000")

    Args:
        filepath: Path to the CSV file.
        date_range: Optional (start, end) datetime filter (inclusive).

    Yields:
        Candle objects in chronological order.

    Raises:
        DataFormatError: If the CSV header is unrecognized.
        FileNotFoundError: If filepath doesn't exist.

    Complexity: O(n) where n = number of rows. Memory: O(1) (streaming).
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"OHLCV file not found: {filepath}")

    with open(filepath, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)

        header = next(reader, None)
        if header is None:
            raise DataFormatError(f"Empty file: {filepath}")

        header_clean = [col.strip().lower() for col in header]

        # Map column indices
        col_map = {}
        for i, col in enumerate(header_clean):
            if col in ("timestamp", "date", "time", "datetime"):
                col_map["timestamp"] = i
            elif col in ("open", "o"):
                col_map["open"] = i
            elif col in ("high", "h"):
                col_map["high"] = i
            elif col in ("low", "l"):
                col_map["low"] = i
            elif col in ("close", "c"):
                col_map["close"] = i
            elif col in ("volume", "vol", "v"):
                col_map["volume"] = i

        required = {"timestamp", "open", "high", "low", "close", "volume"}
        if not required.issubset(col_map.keys()):
            missing = required - col_map.keys()
            raise DataFormatError(
                f"Missing required columns: {missing}. Header: {header}"
            )

        for row in reader:
            try:
                # Parse timestamp
                ts_raw = row[col_map["timestamp"]].strip()
                ts = _parse_timestamp(ts_raw)

                if ts is None:
                    continue

                # Apply date range filter
                if date_range is not None:
                    if ts < date_range[0] or ts > date_range[1]:
                        continue

                candle = Candle(
                    timestamp=ts,
                    open=Decimal(row[col_map["open"]]),
                    high=Decimal(row[col_map["high"]]),
                    low=Decimal(row[col_map["low"]]),
                    close=Decimal(row[col_map["close"]]),
                    volume=float(row[col_map["volume"]]),
                )

                # Basic validation
                if candle.high < candle.low:
                    continue
                if candle.volume < 0:
                    continue

                yield candle

            except (ValueError, InvalidOperation, IndexError, KeyError):
                continue


def _parse_timestamp(ts_raw: str) -> Optional[datetime]:
    """Parse a timestamp string into a UTC-aware datetime.

    Supports:
        - ISO 8601: "2025-02-03 00:00:00+00:00"
        - ISO 8601 without tz: "2025-02-03 00:00:00" (assumes UTC)
        - Date only: "2025-02-03" (assumes UTC midnight)
        - Unix epoch seconds: "1738533600"
        - Unix epoch ms: "1738533600000"

    Args:
        ts_raw: Raw timestamp string.

    Returns:
        UTC-aware datetime, or None if parsing fails.
    """
    # Try ISO format first
    try:
        dt = datetime.fromisoformat(ts_raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        pass

    # Try numeric (epoch)
    try:
        epoch = float(ts_raw)
        # If > 1e12, assume milliseconds
        if epoch > 1e12:
            epoch = epoch / 1000.0
        return datetime.fromtimestamp(epoch, tz=timezone.utc)
    except (ValueError, TypeError, OverflowError, OSError):
        pass

    return None

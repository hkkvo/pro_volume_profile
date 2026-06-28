"""
Tick data parser for the Volume Profile Engine.

Parses the specific EURUSD bid/ask tick CSV format:
    timestamp,askPrice,bidPrice,askVolume,bidVolume

Where:
    - timestamp: Unix epoch milliseconds (int)
    - askPrice/bidPrice: Decimal prices
    - askVolume/bidVolume: Float volumes (with float32 artifacts → rounded to int)

Yields QuoteTick objects in streaming fashion (generator) to handle
files with millions of rows without loading everything into memory.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Generator, Optional, Tuple

from volume_profile.models.tick import QuoteTick, TradeTick
from volume_profile.config import TickDataMode
from volume_profile.exceptions import DataFormatError


def parse_tick_csv(
    filepath: str | Path,
    mode: TickDataMode = TickDataMode.MID,
    date_range: Optional[Tuple[datetime, datetime]] = None,
    round_volume: bool = True,
) -> Generator[TradeTick, None, None]:
    """Parse a tick data CSV file and yield normalized TradeTick objects.

    Reads the bid/ask quote format and converts to single-price TradeTick
    based on the specified TickDataMode.

    Args:
        filepath: Path to the CSV file.
        mode: How to convert bid/ask to single price ("mid", "bid", "ask").
        date_range: Optional (start, end) datetime filter. Only ticks within
                    this range are yielded. Both bounds are inclusive.
        round_volume: If True, round volumes to nearest integer to fix
                      float32 serialization artifacts (e.g., 899.999... → 900).

    Yields:
        TradeTick objects in chronological order.

    Raises:
        DataFormatError: If the CSV header doesn't match expected format.
        FileNotFoundError: If filepath doesn't exist.

    Example:
        >>> for tick in parse_tick_csv("data/eurusd/tickdata/file.csv"):
        ...     engine.process_tick(tick)

    Complexity: O(n) where n = number of rows. Memory: O(1) (streaming).
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Tick data file not found: {filepath}")

    mode_str = mode.value  # "mid", "bid", "ask"

    with open(filepath, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)

        # Validate header
        header = next(reader, None)
        if header is None:
            raise DataFormatError(f"Empty file: {filepath}")

        # Normalize header (strip whitespace, lowercase)
        header_clean = [col.strip().lower() for col in header]

        expected_headers = [
            ["timestamp", "askprice", "bidprice", "askvolume", "bidvolume"],
            ["timestamp", "ask_price", "bid_price", "ask_volume", "bid_volume"],
            ["timestamp", "ask", "bid", "askvol", "bidvol"],
        ]

        if header_clean not in expected_headers:
            # Try to be flexible — check for key columns
            if "timestamp" not in header_clean:
                raise DataFormatError(
                    f"Unrecognized tick data header: {header}. "
                    f"Expected columns: timestamp, askPrice, bidPrice, askVolume, bidVolume"
                )

        # Parse rows
        for row_num, row in enumerate(reader, start=2):
            try:
                if len(row) < 5:
                    continue  # Skip malformed rows

                timestamp_ms = int(row[0])

                # Apply date range filter early (before Decimal conversion)
                if date_range is not None:
                    ts_seconds = timestamp_ms / 1000.0
                    if ts_seconds < date_range[0].timestamp():
                        continue
                    if ts_seconds > date_range[1].timestamp():
                        continue

                ask_price = Decimal(row[1])
                bid_price = Decimal(row[2])
                ask_volume = float(row[3])
                bid_volume = float(row[4])

                # Round volumes to fix float32 artifacts
                if round_volume:
                    ask_volume = round(ask_volume)
                    bid_volume = round(bid_volume)

                # Skip invalid data
                if ask_price <= 0 or bid_price <= 0:
                    continue
                if ask_volume < 0 or bid_volume < 0:
                    continue
                if bid_price > ask_price:
                    continue  # Crossed market — bad tick

                quote = QuoteTick(
                    timestamp_ms=timestamp_ms,
                    ask_price=ask_price,
                    bid_price=bid_price,
                    ask_volume=ask_volume,
                    bid_volume=bid_volume,
                )

                yield quote.to_trade_tick(mode=mode_str)

            except (ValueError, InvalidOperation, IndexError):
                # Skip malformed rows silently
                continue


def parse_quote_ticks(
    filepath: str | Path,
    date_range: Optional[Tuple[datetime, datetime]] = None,
    round_volume: bool = True,
) -> Generator[QuoteTick, None, None]:
    """Parse a tick data CSV and yield raw QuoteTick objects (no conversion).

    Use this when you need access to both bid and ask sides simultaneously,
    e.g., for delta engine computation.

    Args:
        filepath: Path to the CSV file.
        date_range: Optional (start, end) datetime filter.
        round_volume: If True, round volumes to nearest integer.

    Yields:
        QuoteTick objects in chronological order.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"Tick data file not found: {filepath}")

    with open(filepath, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)  # Skip header

        for row in reader:
            try:
                if len(row) < 5:
                    continue

                timestamp_ms = int(row[0])

                if date_range is not None:
                    ts_seconds = timestamp_ms / 1000.0
                    if ts_seconds < date_range[0].timestamp():
                        continue
                    if ts_seconds > date_range[1].timestamp():
                        continue

                ask_price = Decimal(row[1])
                bid_price = Decimal(row[2])
                ask_volume = float(row[3])
                bid_volume = float(row[4])

                if round_volume:
                    ask_volume = round(ask_volume)
                    bid_volume = round(bid_volume)

                if ask_price <= 0 or bid_price <= 0:
                    continue
                if bid_price > ask_price:
                    continue

                yield QuoteTick(
                    timestamp_ms=timestamp_ms,
                    ask_price=ask_price,
                    bid_price=bid_price,
                    ask_volume=ask_volume,
                    bid_volume=bid_volume,
                )

            except (ValueError, InvalidOperation, IndexError):
                continue


def count_ticks(filepath: str | Path) -> int:
    """Count the number of data rows in a tick CSV file (excluding header).

    Args:
        filepath: Path to the CSV file.

    Returns:
        Number of data rows.

    Complexity: O(n) but memory-efficient (streaming).
    """
    filepath = Path(filepath)
    with open(filepath, "r", encoding="utf-8") as f:
        next(f, None)  # Skip header
        return sum(1 for _ in f)

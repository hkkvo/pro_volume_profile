"""
Unified data loader for the Volume Profile Engine.

Provides a single entry point that auto-detects the data format
and returns normalized data through the appropriate parser.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Generator, List, Optional, Tuple, Union

from volume_profile.config import TickDataMode
from volume_profile.data.detector import detect_data_type, detect_ohlcv_timeframe
from volume_profile.data.tick_parser import parse_tick_csv
from volume_profile.data.ohlcv_parser import parse_ohlcv_csv
from volume_profile.models.tick import TradeTick
from volume_profile.models.candle import Candle
from volume_profile.models.quality import DataQuality
from volume_profile.exceptions import DataFormatError


class DataLoader:
    """Unified data loader with auto-detection and quality tracking.

    Wraps tick and OHLCV parsers behind a single interface.
    Auto-detects file format from headers and selects the right parser.

    Usage:
        loader = DataLoader(mode=TickDataMode.MID)
        for tick in loader.load_ticks("path/to/data.csv"):
            engine.process_tick(tick)
        quality = loader.data_quality
    """

    def __init__(self, mode: TickDataMode = TickDataMode.MID):
        """Initialize the data loader.

        Args:
            mode: TickDataMode for bid/ask → trade conversion.
        """
        self.mode = mode
        self._data_type: Optional[str] = None
        self._timeframe: Optional[str] = None
        self._tick_count: int = 0

    @property
    def data_quality(self) -> DataQuality:
        """Get the data quality metadata for the loaded data."""
        source = self._data_type or "unknown"
        if source == "ohlcv" and self._timeframe:
            source = self._timeframe

        confidence = 1.0
        if source == "tick":
            confidence = 1.0
        elif source == "1s":
            confidence = 0.95
        elif source == "1m":
            confidence = 0.85
        elif source == "5m":
            confidence = 0.7
        elif source == "15m":
            confidence = 0.55
        else:
            confidence = 0.5

        return DataQuality(
            source_type=source,
            distribution_model="none" if source == "tick" else "pending",
            confidence=confidence,
            tick_count=self._tick_count,
        )

    def detect(self, filepath: str | Path) -> str:
        """Detect the data format of a file.

        Args:
            filepath: Path to the data file.

        Returns:
            "tick" or "ohlcv".
        """
        self._data_type = detect_data_type(filepath)
        if self._data_type == "ohlcv":
            self._timeframe = detect_ohlcv_timeframe(filepath)
        return self._data_type

    def load_ticks(
        self,
        filepath: str | Path,
        date_range: Optional[Tuple[datetime, datetime]] = None,
    ) -> Generator[TradeTick, None, None]:
        """Load data as TradeTick objects, auto-detecting format.

        For tick data: directly yields TradeTick via tick_parser.
        For OHLCV data: raises DataFormatError (use load_candles instead,
        and process through a distribution model).

        Args:
            filepath: Path to the data file.
            date_range: Optional (start, end) datetime filter.

        Yields:
            TradeTick objects.

        Raises:
            DataFormatError: If file is OHLCV (must use load_candles + distribution).
        """
        data_type = self.detect(filepath)

        if data_type == "tick":
            for tick in parse_tick_csv(filepath, mode=self.mode, date_range=date_range):
                self._tick_count += 1
                yield tick
        else:
            raise DataFormatError(
                f"File '{filepath}' is OHLCV data, not tick data. "
                f"Use load_candles() and process through a distribution model."
            )

    def load_candles(
        self,
        filepath: str | Path,
        date_range: Optional[Tuple[datetime, datetime]] = None,
    ) -> Generator[Candle, None, None]:
        """Load OHLCV data as Candle objects.

        Args:
            filepath: Path to the OHLCV CSV file.
            date_range: Optional (start, end) datetime filter.

        Yields:
            Candle objects.

        Raises:
            DataFormatError: If file is tick data (use load_ticks instead).
        """
        data_type = self.detect(filepath)

        if data_type == "ohlcv":
            for candle in parse_ohlcv_csv(filepath, date_range=date_range):
                self._tick_count += 1
                yield candle
        else:
            raise DataFormatError(
                f"File '{filepath}' is tick data, not OHLCV. Use load_ticks()."
            )

    def load_directory(
        self,
        directory: str | Path,
        date_range: Optional[Tuple[datetime, datetime]] = None,
        pattern: str = "*.csv",
    ) -> Generator[TradeTick, None, None]:
        """Load all tick data files from a directory in sorted order.

        Files are sorted by name (which, for your naming convention,
        gives chronological order).

        Args:
            directory: Path to the directory containing CSV files.
            date_range: Optional (start, end) datetime filter.
            pattern: Glob pattern for file matching (default "*.csv").

        Yields:
            TradeTick objects from all files in chronological order.
        """
        directory = Path(directory)
        if not directory.is_dir():
            raise FileNotFoundError(f"Directory not found: {directory}")

        files = sorted(directory.glob(pattern))
        if not files:
            raise DataFormatError(f"No {pattern} files found in {directory}")

        for filepath in files:
            try:
                for tick in parse_tick_csv(
                    filepath, mode=self.mode, date_range=date_range
                ):
                    self._tick_count += 1
                    yield tick
            except DataFormatError:
                continue  # Skip non-tick files in mixed directories

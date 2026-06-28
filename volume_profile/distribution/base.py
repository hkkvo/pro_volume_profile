"""
Abstract base class for OHLCV volume distribution models.

All distribution models must implement the `distribute` method,
which takes a Candle and returns a Dict[Decimal, float] mapping
price levels to allocated volumes. The output must sum to the
candle's total volume.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Dict

from volume_profile.models.candle import Candle
from volume_profile.engine.price_bucket_engine import PriceBucketEngine


class VolumeDistribution(ABC):
    """Abstract base for volume distribution models.

    Subclasses implement different strategies for distributing
    a candle's volume across price levels when tick data is unavailable.

    Contract:
        - Output Dict values must sum to candle.volume (within float tolerance).
        - All keys must be on tick boundaries.
        - Empty distributions are allowed (zero-volume candles).
    """

    @abstractmethod
    def distribute(
        self,
        candle: Candle,
        bucket_engine: PriceBucketEngine,
    ) -> Dict[Decimal, float]:
        """Distribute a candle's volume across price levels.

        Args:
            candle: The OHLCV candle to distribute.
            bucket_engine: For price quantization to tick boundaries.

        Returns:
            Dict mapping price (Decimal) to allocated volume (float).
            Sum of values equals candle.volume.
        """
        ...

    @property
    @abstractmethod
    def confidence(self) -> float:
        """Base confidence score for this distribution model (0.0–1.0)."""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of this distribution model."""
        ...

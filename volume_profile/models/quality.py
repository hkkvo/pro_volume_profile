"""
Data quality metadata model.

Every volume profile output includes a DataQuality tag indicating
the source data type, distribution model used, and confidence level.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class DataQuality:
    """Metadata about the data source and quality of the volume profile.

    Attributes:
        source_type: Data source used: "tick", "1s", "1m", "5m", "15m".
        distribution_model: Which OHLCV distribution model was used (if applicable).
                            "none" if tick data was used directly.
        confidence: Confidence score (0.0 to 1.0).
                    1.0 for tick data, lower for OHLCV approximations.
        tick_count: Number of raw data points consumed to build this profile.
    """

    source_type: str = "tick"
    distribution_model: str = "none"
    confidence: float = 1.0
    tick_count: int = 0

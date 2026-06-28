"""
JSON serializer for Volume Profile data.

Handles Decimal, datetime, and SortedDict serialization
with round-trip precision preservation.
"""

from __future__ import annotations

import json
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict

from volume_profile.exceptions import SerializationError


class DecimalEncoder(json.JSONEncoder):
    """JSON encoder that handles Decimal, datetime, and date objects."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return {"__decimal__": str(obj)}
        if isinstance(obj, datetime):
            return {"__datetime__": obj.isoformat()}
        if isinstance(obj, date):
            return {"__date__": obj.isoformat()}
        return super().default(obj)


def _decimal_decoder(obj: Dict) -> Any:
    """JSON object hook for decoding Decimal and datetime objects."""
    if "__decimal__" in obj:
        return Decimal(obj["__decimal__"])
    if "__datetime__" in obj:
        return datetime.fromisoformat(obj["__datetime__"])
    if "__date__" in obj:
        return date.fromisoformat(obj["__date__"])
    return obj


def save_json(data: Any, filepath: str | Path) -> None:
    """Save data to a JSON file with Decimal precision.

    Args:
        data: The data to serialize (must be JSON-compatible + Decimal/datetime).
        filepath: Output file path.

    Raises:
        SerializationError: If serialization fails.
    """
    try:
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, cls=DecimalEncoder, indent=2)
    except Exception as e:
        raise SerializationError(f"JSON save failed: {e}") from e


def load_json(filepath: str | Path) -> Any:
    """Load data from a JSON file, restoring Decimal/datetime types.

    Args:
        filepath: Input file path.

    Returns:
        Deserialized data with Decimal and datetime types restored.

    Raises:
        SerializationError: If deserialization fails.
    """
    try:
        filepath = Path(filepath)
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f, object_hook=_decimal_decoder)
    except Exception as e:
        raise SerializationError(f"JSON load failed: {e}") from e


def profile_to_dict(profile) -> Dict[str, Any]:
    """Convert a VolumeProfileResult to a JSON-serializable dict.

    Args:
        profile: VolumeProfileResult object.

    Returns:
        Dictionary suitable for JSON serialization.
    """
    from dataclasses import asdict

    result = {}

    # Histogram (convert Decimal keys to strings for JSON)
    result["histogram"] = {str(k): v for k, v in profile.histogram.items()}

    # POC
    result["poc"] = {
        "price": profile.poc.price,
        "volume": profile.poc.volume,
        "migration": profile.poc.migration,
        "persistence": profile.poc.persistence,
    }

    # Value Area
    if profile.value_area:
        result["value_area"] = {
            "vah": profile.value_area.vah,
            "val": profile.value_area.val,
            "va_width": profile.value_area.va_width,
            "va_volume": profile.value_area.va_volume,
            "va_percentage": profile.value_area.va_percentage,
        }

    # VWAP
    result["vwap"] = {
        "vwap": profile.vwap.vwap,
        "std_dev": profile.vwap.std_dev,
        "upper_band_1": profile.vwap.upper_band_1,
        "lower_band_1": profile.vwap.lower_band_1,
    }

    # HVNs
    result["hvns"] = [
        {"price": h.price, "volume": h.volume, "strength": h.strength}
        for h in profile.hvns
    ]

    # LVNs
    result["lvns"] = [
        {"price": l.price, "volume": l.volume, "depth": l.depth}
        for l in profile.lvns
    ]

    # Statistics
    result["statistics"] = {
        "mean": profile.statistics.mean,
        "std_dev": profile.statistics.std_dev,
        "skewness": profile.statistics.skewness,
        "kurtosis": profile.statistics.kurtosis,
        "entropy": profile.statistics.entropy,
        "total_volume": profile.statistics.total_volume,
    }

    # Shape
    result["shape"] = {
        "shape": profile.shape_classification.shape.value,
        "confidence": profile.shape_classification.confidence,
    }

    # Total volume
    result["total_volume"] = profile.total_volume

    # Data quality
    result["data_quality"] = {
        "source_type": profile.data_quality.source_type,
        "confidence": profile.data_quality.confidence,
        "tick_count": profile.data_quality.tick_count,
    }

    # Timestamp
    if profile.timestamp:
        result["timestamp"] = profile.timestamp

    return result

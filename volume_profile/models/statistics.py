"""
Profile statistics and shape classification data models.

ProfileStatistics: Descriptive statistics of the volume distribution.
ShapeClassification: Automated profile shape identification (P, b, D, B, etc.).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from volume_profile.config import ProfileShape


@dataclass(slots=True)
class ProfileStatistics:
    """Descriptive statistics of the volume distribution across price levels.

    Computed using Welford's online algorithm for incremental updates
    (mean, variance, std_dev) and periodic batch computation for
    higher-order statistics (skewness, kurtosis, entropy).

    Attributes:
        mean: Mean volume per price level.
        median: Median volume per price level.
        mode: Mode volume (= POC volume, the most common/highest volume).
        mode_price: Price at which the mode occurs (= POC price).
        variance: Population variance of volume across levels.
        std_dev: Population standard deviation of volume.
        skewness: Fisher skewness of the volume distribution.
                  Positive = right-skewed (more volume at higher prices).
                  Negative = left-skewed (more volume at lower prices).
        kurtosis: Excess kurtosis (Fisher). > 0 = leptokurtic (peaked),
                  < 0 = platykurtic (flat).
        entropy: Shannon entropy (base 2) of the volume distribution.
                 Higher = more evenly distributed.
        coefficient_of_variation: std_dev / mean. Higher = more dispersed.
        volume_concentration_ratio: POC volume / total volume.
                                    Higher = more concentrated at POC.
        poc_distance_ratio: POC distance from price midpoint / total range.
                            0.0 = POC at center, ±0.5 = POC at extreme.
        total_volume: Sum of all volume across all levels.
        level_count: Number of price levels with non-zero volume.
    """

    mean: float = 0.0
    median: float = 0.0
    mode: float = 0.0
    mode_price: Decimal = Decimal("0")
    variance: float = 0.0
    std_dev: float = 0.0
    skewness: float = 0.0
    kurtosis: float = 0.0
    entropy: float = 0.0
    coefficient_of_variation: float = 0.0
    volume_concentration_ratio: float = 0.0
    poc_distance_ratio: float = 0.0
    total_volume: float = 0.0
    level_count: int = 0


@dataclass(slots=True)
class ShapeClassification:
    """Automated profile shape classification result.

    Uses volume distribution statistics, HVN/LVN positions, and POC
    location to classify the profile into standard Market Profile shapes.

    Classification Rules:
        P Shape: Skewness > +0.5 AND POC in upper 30% of range.
        b Shape: Skewness < -0.5 AND POC in lower 30% of range.
        D Shape: abs(Skewness) < 0.3 AND Kurtosis < 3.5.
        B Shape: Bimodal — two HVNs with LVN between, LVN depth > 0.5.
        Trend Day: POC at extreme (top/bottom 10%) AND VA width > 80% of range.
        Double Distribution: ≥ 2 HVN clusters separated by LVN with depth > 0.4.
        Neutral Day: IB range ≈ session range (ratio < 1.15) AND abs(Skewness) < 0.2.

    Attributes:
        shape: The classified profile shape.
        confidence: Confidence in the classification (0.0–1.0).
        skewness: The skewness value used in classification.
        kurtosis: The kurtosis value used in classification.
        entropy: Shannon entropy of the distribution.
        gaussian_fit_error: RMSE of single-Gaussian fit vs actual distribution.
        bimodality_coefficient: (skewness² + 1) / kurtosis.
        poc_position_ratio: POC position within range (0.0 = bottom, 1.0 = top).
        va_width_ratio: Value area width / total range.
    """

    shape: ProfileShape = ProfileShape.UNKNOWN
    confidence: float = 0.0
    skewness: float = 0.0
    kurtosis: float = 0.0
    entropy: float = 0.0
    gaussian_fit_error: float = 0.0
    bimodality_coefficient: float = 0.0
    poc_position_ratio: float = 0.5
    va_width_ratio: float = 0.0

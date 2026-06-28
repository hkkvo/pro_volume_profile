"""
Profile Shape Classifier for the Volume Profile Engine.

Automatically classifies volume profile shapes using distribution
statistics, HVN/LVN positions, and POC location relative to the range.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from volume_profile.config import ProfileShape
from volume_profile.models.nodes import HVN, LVN
from volume_profile.models.statistics import ProfileStatistics, ShapeClassification
from volume_profile.models.value_area import InitialBalance, ValueArea
from volume_profile.utils.math_utils import gaussian_fit_rmse


class ShapeClassifier:
    """Classifies the volume profile into standard Market Profile shapes.

    Classification Rules (applied in priority order):
        1. Trend Day: POC at extreme (top/bottom 10%) AND VA width > 80% of range.
        2. B Shape (Double Dist): Two HVNs with LVN between, LVN depth > 0.5.
        3. Double Distribution: ≥ 2 HVN clusters separated by deep LVN.
        4. P Shape: Skewness > +0.5 AND POC in upper 30%.
        5. b Shape: Skewness < -0.5 AND POC in lower 30%.
        6. Neutral Day: IB ≈ session range (ratio < 1.15) AND |skewness| < 0.2.
        7. D Shape: |Skewness| < 0.3 AND Kurtosis < 3.5.
        8. Unknown: fallback.

    Complexity: O(1) — uses pre-computed statistics and HVN/LVN lists.
    """

    def classify(
        self,
        statistics: ProfileStatistics,
        hvns: List[HVN],
        lvns: List[LVN],
        value_area: Optional[ValueArea],
        initial_balance: Optional[InitialBalance] = None,
        price_range: Optional[tuple] = None,
        histogram_values: Optional[list] = None,
    ) -> ShapeClassification:
        """Classify the profile shape.

        Args:
            statistics: Profile statistics (skewness, kurtosis, etc.).
            hvns: Detected HVNs.
            lvns: Detected LVNs.
            value_area: Computed Value Area.
            initial_balance: Initial Balance data (for neutral day detection).
            price_range: (low, high) of the histogram price range.
            histogram_values: Volume values for Gaussian fit RMSE.

        Returns:
            ShapeClassification with shape, confidence, and supporting metrics.
        """
        skew = statistics.skewness
        kurt = statistics.kurtosis
        entropy = statistics.entropy

        # POC position within range (0.0 = bottom, 1.0 = top)
        poc_pos = 0.5
        if price_range and statistics.mode_price:
            low, high = price_range
            total_range = high - low
            if total_range > 0:
                poc_pos = float((statistics.mode_price - low) / total_range)

        # VA width ratio
        va_width_ratio = 0.0
        if value_area and price_range:
            low, high = price_range
            total_range = high - low
            if total_range > 0:
                va_width_ratio = float(value_area.va_width / total_range)

        # IB ratio
        ib_ratio = 0.0
        if initial_balance and initial_balance.is_complete:
            ib_ratio = initial_balance.current_ib_ratio

        # Gaussian fit error
        g_error = 0.0
        if histogram_values:
            g_error = gaussian_fit_rmse(histogram_values)

        # Bimodality coefficient: (skewness² + 1) / kurtosis
        bimodality = 0.0
        if kurt != 0:
            bimodality = (skew ** 2 + 1) / (kurt + 3)  # Use raw kurtosis (+ 3)

        # Check for between-HVN LVNs
        deep_lvn_between = any(
            l.between_hvns and l.depth > 0.5 for l in lvns
        )
        moderate_lvn_between = any(
            l.between_hvns and l.depth > 0.4 for l in lvns
        )

        # --- Classification (priority order) ---

        shape = ProfileShape.UNKNOWN
        confidence = 0.0

        # 1. Trend Day
        if (poc_pos < 0.10 or poc_pos > 0.90) and va_width_ratio > 0.80:
            shape = ProfileShape.TREND_DAY
            confidence = min(0.9, va_width_ratio)

        # 2. B Shape (classic double distribution)
        elif len(hvns) >= 2 and deep_lvn_between:
            shape = ProfileShape.B_SHAPE
            confidence = 0.8

        # 3. Double Distribution (looser than B)
        elif len(hvns) >= 2 and moderate_lvn_between:
            shape = ProfileShape.DOUBLE_DISTRIBUTION
            confidence = 0.7

        # 4. P Shape (short covering rally)
        elif skew > 0.5 and poc_pos > 0.70:
            shape = ProfileShape.P_SHAPE
            confidence = min(0.85, 0.5 + abs(skew) * 0.2)

        # 5. b Shape (long liquidation break)
        elif skew < -0.5 and poc_pos < 0.30:
            shape = ProfileShape.B_SHAPE_LOWER
            confidence = min(0.85, 0.5 + abs(skew) * 0.2)

        # 6. Neutral Day
        elif (
            initial_balance is not None
            and initial_balance.is_complete
            and ib_ratio > 0
            and ib_ratio < 1.15
            and abs(skew) < 0.2
        ):
            shape = ProfileShape.NEUTRAL_DAY
            confidence = 0.7

        # 7. D Shape (normal/balanced)
        elif abs(skew) < 0.3 and kurt < 3.5:
            shape = ProfileShape.D_SHAPE
            confidence = 0.75

        else:
            shape = ProfileShape.UNKNOWN
            confidence = 0.3

        return ShapeClassification(
            shape=shape,
            confidence=confidence,
            skewness=skew,
            kurtosis=kurt,
            entropy=entropy,
            gaussian_fit_error=g_error,
            bimodality_coefficient=bimodality,
            poc_position_ratio=poc_pos,
            va_width_ratio=va_width_ratio,
        )

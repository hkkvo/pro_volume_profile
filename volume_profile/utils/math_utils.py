"""
Mathematical utility functions for the Volume Profile Engine.

Contains:
    - WelfordAccumulator: Online algorithm for mean, variance, std_dev,
      skewness, and kurtosis without storing all data points.
    - Shannon entropy computation.
    - Gaussian fit RMSE.

All implementations are from first principles — no numpy/scipy dependency
for core statistics (scipy only used for HVN/LVN peak detection and
adaptive distribution).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Sequence


@dataclass
class WelfordAccumulator:
    """Welford's online algorithm for computing running statistics.

    Incrementally computes mean, variance, standard deviation,
    skewness, and kurtosis in a single pass over the data.
    Uses O(1) memory regardless of data size.

    Algorithm:
        For each new value x:
            n += 1
            delta = x - mean
            mean += delta / n
            delta2 = x - mean
            M2 += delta * delta2
            M3 += delta * delta2 * (n-1)/n - 2 * M2 * delta / n  (for skewness)
            ... (see Terriberry 2007 for M3, M4 formulas)

    Complexity:
        Time: O(1) per update, O(1) for any statistic query.
        Space: O(1).

    References:
        Welford, B.P. (1962). "Note on a Method for Calculating Corrected
        Sums of Squares and Products".
        Terriberry, T.B. (2007). "Computing Higher-Order Moments Online".
    """

    n: int = 0
    _mean: float = 0.0
    _m2: float = 0.0  # Sum of squared deviations from mean
    _m3: float = 0.0  # For skewness
    _m4: float = 0.0  # For kurtosis
    _min: float = float("inf")
    _max: float = float("-inf")

    def update(self, value: float) -> None:
        """Add a new value to the accumulator.

        Args:
            value: The new data point.

        Complexity: O(1).
        """
        n1 = self.n
        self.n += 1
        n = self.n

        delta = value - self._mean
        delta_n = delta / n
        delta_n2 = delta_n * delta_n
        term1 = delta * delta_n * n1

        self._mean += delta_n

        # Update M4 before M3 and M2 (order matters for correctness)
        self._m4 += (
            term1 * delta_n2 * (n * n - 3 * n + 3)
            + 6 * delta_n2 * self._m2
            - 4 * delta_n * self._m3
        )
        self._m3 += term1 * delta_n * (n - 2) - 3 * delta_n * self._m2
        self._m2 += term1

        # Track min/max
        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value

    @property
    def mean(self) -> float:
        """Population mean."""
        return self._mean if self.n > 0 else 0.0

    @property
    def variance(self) -> float:
        """Population variance."""
        if self.n < 2:
            return 0.0
        return self._m2 / self.n

    @property
    def sample_variance(self) -> float:
        """Sample variance (Bessel's correction)."""
        if self.n < 2:
            return 0.0
        return self._m2 / (self.n - 1)

    @property
    def std_dev(self) -> float:
        """Population standard deviation."""
        return math.sqrt(self.variance) if self.variance > 0 else 0.0

    @property
    def skewness(self) -> float:
        """Fisher skewness (population).

        Positive = right-skewed, Negative = left-skewed.
        """
        if self.n < 3 or self._m2 == 0:
            return 0.0
        return (math.sqrt(self.n) * self._m3) / (self._m2 ** 1.5)

    @property
    def kurtosis(self) -> float:
        """Excess kurtosis (Fisher, population).

        > 0 = leptokurtic (peaked), < 0 = platykurtic (flat).
        Normal distribution has excess kurtosis = 0.
        """
        if self.n < 4 or self._m2 == 0:
            return 0.0
        return (self.n * self._m4) / (self._m2 * self._m2) - 3.0

    @property
    def minimum(self) -> float:
        """Minimum value seen."""
        return self._min if self.n > 0 else 0.0

    @property
    def maximum(self) -> float:
        """Maximum value seen."""
        return self._max if self.n > 0 else 0.0

    @property
    def coefficient_of_variation(self) -> float:
        """Coefficient of variation: std_dev / mean."""
        if self.n == 0 or self._mean == 0:
            return 0.0
        return self.std_dev / abs(self._mean)

    def reset(self) -> None:
        """Reset the accumulator to empty state."""
        self.n = 0
        self._mean = 0.0
        self._m2 = 0.0
        self._m3 = 0.0
        self._m4 = 0.0
        self._min = float("inf")
        self._max = float("-inf")


def shannon_entropy(values: Sequence[float]) -> float:
    """Compute Shannon entropy (base 2) of a distribution.

    The input values are treated as raw counts/volumes and normalized
    to probabilities internally.

    Args:
        values: Non-negative values representing the distribution.
                Zeros are ignored (contribute 0 to entropy).

    Returns:
        Entropy in bits. Higher = more uniform distribution.
        Range: [0, log2(n)] where n = number of non-zero values.

    Formula:
        H = -Σ p(x) * log2(p(x))  where p(x) = value / total

    Complexity: O(n) where n = len(values).
    """
    total = sum(values)
    if total <= 0:
        return 0.0

    entropy = 0.0
    for v in values:
        if v > 0:
            p = v / total
            entropy -= p * math.log2(p)

    return entropy


def gaussian_fit_rmse(values: Sequence[float]) -> float:
    """Compute RMSE of a single-Gaussian fit against actual values.

    Fits a Gaussian with mean and std_dev from the data, then
    computes RMSE between the Gaussian PDF and the normalized data.

    Args:
        values: The volume distribution (indexed by position).

    Returns:
        RMSE between normalized data and best-fit Gaussian.
        Lower = more Gaussian-like distribution.

    Complexity: O(n) where n = len(values).
    """
    n = len(values)
    if n < 3:
        return 0.0

    total = sum(values)
    if total <= 0:
        return 0.0

    # Compute mean and std_dev of the distribution
    # (treating index as x-axis, values as weights)
    weighted_sum = sum(i * v for i, v in enumerate(values))
    mean = weighted_sum / total

    weighted_sq_sum = sum((i - mean) ** 2 * v for i, v in enumerate(values))
    variance = weighted_sq_sum / total
    std_dev = math.sqrt(variance) if variance > 0 else 1.0

    # Compute Gaussian PDF at each position
    rmse_sum = 0.0
    for i, v in enumerate(values):
        actual = v / total
        z = (i - mean) / std_dev
        gaussian = math.exp(-0.5 * z * z) / (std_dev * math.sqrt(2 * math.pi))
        rmse_sum += (actual - gaussian) ** 2

    return math.sqrt(rmse_sum / n)


def compute_median(sorted_values: Sequence[float]) -> float:
    """Compute median of a sorted sequence.

    Args:
        sorted_values: Values sorted in ascending order.

    Returns:
        The median value.

    Complexity: O(1) (assumes pre-sorted input).
    """
    n = len(sorted_values)
    if n == 0:
        return 0.0
    if n % 2 == 1:
        return sorted_values[n // 2]
    return (sorted_values[n // 2 - 1] + sorted_values[n // 2]) / 2.0

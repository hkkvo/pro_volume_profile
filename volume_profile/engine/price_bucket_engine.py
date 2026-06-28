"""
Price Bucket Engine for the Volume Profile Engine.

Provides Decimal-based price quantization to tick boundaries.
All price arithmetic uses Python's Decimal type to avoid
floating-point rounding errors at tick-level precision.

This is the foundation that every other engine depends on
for consistent price-level bucketing.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN, ROUND_UP, ROUND_DOWN
from typing import List

from volume_profile.exceptions import InvalidTickSizeError, PriceBucketError


class PriceBucketEngine:
    """Quantizes prices to tick-level boundaries.

    All engine components use this to ensure prices are always
    on exact tick boundaries before inserting into histograms.

    Attributes:
        tick_size: The instrument's minimum price increment.

    Complexity:
        quantize: O(1)
        range: O(n) where n = number of tick levels
        count: O(1)
        distance: O(1)

    Example:
        >>> engine = PriceBucketEngine(Decimal("0.00001"))
        >>> engine.quantize(Decimal("1.023435"))
        Decimal('1.02344')
        >>> engine.distance(Decimal("1.02340"), Decimal("1.02345"))
        5
    """

    __slots__ = ("tick_size", "_tick_size_inv")

    def __init__(self, tick_size: Decimal) -> None:
        """Initialize with the instrument's tick size.

        Args:
            tick_size: Minimum price increment (must be positive).

        Raises:
            InvalidTickSizeError: If tick_size is zero or negative.
        """
        if not isinstance(tick_size, Decimal):
            tick_size = Decimal(str(tick_size))

        if tick_size <= 0:
            raise InvalidTickSizeError(tick_size)

        self.tick_size = tick_size
        # Pre-compute inverse for fast division
        self._tick_size_inv = Decimal(1) / tick_size

    def quantize(self, price: Decimal, mode: str = "nearest") -> Decimal:
        """Quantize a price to the nearest tick boundary.

        Args:
            price: The price to quantize.
            mode: Rounding mode:
                  "nearest" — round to nearest tick (default).
                  "up" — round up to next tick boundary.
                  "down" — round down to previous tick boundary.
                  "exact" — no rounding; raises PriceBucketError if off-boundary.

        Returns:
            Price on a tick boundary.

        Raises:
            PriceBucketError: If mode is "exact" and price is not on boundary.

        Complexity: O(1).
        """
        if mode == "exact":
            remainder = price % self.tick_size
            if remainder != 0:
                raise PriceBucketError(price, self.tick_size)
            return price

        ticks = price * self._tick_size_inv

        if mode == "up":
            rounded_ticks = ticks.to_integral_value(rounding=ROUND_UP)
        elif mode == "down":
            rounded_ticks = ticks.to_integral_value(rounding=ROUND_DOWN)
        else:  # "nearest"
            rounded_ticks = ticks.to_integral_value(rounding=ROUND_HALF_EVEN)

        return rounded_ticks * self.tick_size

    def range(self, low: Decimal, high: Decimal) -> List[Decimal]:
        """Generate all tick-level prices from low to high (inclusive).

        Args:
            low: Lower bound (will be quantized up to nearest tick).
            high: Upper bound (will be quantized down to nearest tick).

        Returns:
            Sorted list of Decimal prices on tick boundaries.

        Complexity: O(n) where n = number of tick levels.
        """
        low_q = self.quantize(low, mode="up")
        high_q = self.quantize(high, mode="down")

        if low_q > high_q:
            return []

        n = int((high_q - low_q) * self._tick_size_inv) + 1
        return [low_q + self.tick_size * i for i in range(n)]

    def count(self, low: Decimal, high: Decimal) -> int:
        """Count tick levels between two prices (inclusive).

        Args:
            low: Lower price boundary.
            high: Upper price boundary.

        Returns:
            Number of tick levels.

        Complexity: O(1).
        """
        if low > high:
            return 0
        low_q = self.quantize(low, mode="up")
        high_q = self.quantize(high, mode="down")
        if low_q > high_q:
            return 0
        return int((high_q - low_q) * self._tick_size_inv) + 1

    def distance(self, price_a: Decimal, price_b: Decimal) -> int:
        """Compute signed distance between two prices in tick units.

        Args:
            price_a: First price.
            price_b: Second price.

        Returns:
            Signed number of ticks (positive if price_b > price_a).

        Complexity: O(1).
        """
        return int((price_b - price_a) * self._tick_size_inv)

    def is_on_boundary(self, price: Decimal) -> bool:
        """Check if a price is exactly on a tick boundary.

        Args:
            price: The price to check.

        Returns:
            True if price is on a tick boundary.

        Complexity: O(1).
        """
        return (price % self.tick_size) == 0

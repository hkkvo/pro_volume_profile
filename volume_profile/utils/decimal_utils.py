"""
Decimal arithmetic utilities for the Volume Profile Engine.

Provides tick-size-aware price quantization and auto-detection
of tick size from observed price data using GCD computation.

All price arithmetic uses Python's Decimal type to avoid
floating-point rounding errors at tick boundaries.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, ROUND_UP, ROUND_DOWN, ROUND_HALF_EVEN
from typing import List, Sequence

from volume_profile.exceptions import InvalidTickSizeError


def round_to_tick(
    price: Decimal, tick_size: Decimal, mode: str = "nearest"
) -> Decimal:
    """Round a price to the nearest tick boundary.

    Args:
        price: The price to quantize.
        tick_size: The instrument's minimum price increment.
        mode: Rounding mode:
              "nearest" — round to nearest tick (default).
              "up" — round up to next tick.
              "down" — round down to previous tick.
              "exact" — no rounding; raises ValueError if not on boundary.

    Returns:
        The quantized price on a tick boundary.

    Raises:
        ValueError: If mode is "exact" and price is not on a tick boundary.
        InvalidTickSizeError: If tick_size is zero or negative.

    Complexity: O(1).

    Example:
        >>> round_to_tick(Decimal("1.02343"), Decimal("0.00001"), "nearest")
        Decimal('1.02343')
        >>> round_to_tick(Decimal("1.023435"), Decimal("0.00001"), "nearest")
        Decimal('1.02344')
    """
    if tick_size <= 0:
        raise InvalidTickSizeError(tick_size)

    if mode == "exact":
        remainder = price % tick_size
        if remainder != 0:
            raise ValueError(
                f"Price {price} is not on a tick boundary (tick_size={tick_size}). "
                f"Remainder: {remainder}"
            )
        return price
    elif mode == "up":
        return (price / tick_size).to_integral_value(rounding=ROUND_UP) * tick_size
    elif mode == "down":
        return (price / tick_size).to_integral_value(rounding=ROUND_DOWN) * tick_size
    else:  # "nearest"
        return (
            (price / tick_size).to_integral_value(rounding=ROUND_HALF_EVEN) * tick_size
        )


def decimal_range(low: Decimal, high: Decimal, step: Decimal) -> List[Decimal]:
    """Generate a list of Decimal values from low to high (inclusive) by step.

    Args:
        low: Start price (inclusive).
        high: End price (inclusive).
        step: Increment (tick size).

    Returns:
        List of Decimal prices from low to high.

    Complexity: O(n) where n = (high - low) / step.

    Example:
        >>> decimal_range(Decimal("1.00"), Decimal("1.03"), Decimal("0.01"))
        [Decimal('1.00'), Decimal('1.01'), Decimal('1.02'), Decimal('1.03')]
    """
    if step <= 0:
        raise InvalidTickSizeError(step)
    if low > high:
        return []

    result = []
    current = low
    # Use integer multiplication to avoid Decimal accumulation drift
    n_steps = int((high - low) / step)
    for i in range(n_steps + 1):
        result.append(low + step * i)
    return result


def tick_count(low: Decimal, high: Decimal, tick_size: Decimal) -> int:
    """Count the number of tick levels between two prices (inclusive).

    Args:
        low: Lower price boundary.
        high: Upper price boundary.
        tick_size: Instrument tick size.

    Returns:
        Number of tick levels from low to high, inclusive.

    Complexity: O(1).
    """
    if tick_size <= 0:
        raise InvalidTickSizeError(tick_size)
    if low > high:
        return 0
    return int((high - low) / tick_size) + 1


def tick_distance(price_a: Decimal, price_b: Decimal, tick_size: Decimal) -> int:
    """Compute the distance between two prices in tick units.

    Args:
        price_a: First price.
        price_b: Second price.
        tick_size: Instrument tick size.

    Returns:
        Signed distance in ticks (positive if price_b > price_a).

    Complexity: O(1).
    """
    if tick_size <= 0:
        raise InvalidTickSizeError(tick_size)
    return int((price_b - price_a) / tick_size)


def auto_detect_tick_size(
    prices: Sequence[Decimal], sample_size: int = 1000
) -> Decimal:
    """Auto-detect tick size from observed prices using GCD.

    Computes the GCD of all price differences in the sample to find
    the minimum price increment used in the data.

    Args:
        prices: Sequence of observed prices (Decimal).
        sample_size: Maximum number of prices to sample (default 1000).

    Returns:
        Detected tick size as Decimal.

    Raises:
        InvalidTickSizeError: If tick size cannot be determined
                              (e.g., fewer than 2 unique prices).

    Algorithm:
        1. Take first `sample_size` prices.
        2. Compute unique sorted prices.
        3. Compute differences between consecutive prices.
        4. Find GCD of all differences.

    Complexity: O(n log n) for sorting + O(n log m) for GCD,
                where n = sample_size, m = max price difference.
    """
    # Take sample
    sample = list(prices[:sample_size])
    if len(sample) < 2:
        raise InvalidTickSizeError(
            message="Need at least 2 prices to detect tick size."
        )

    # Get unique sorted prices
    unique_prices = sorted(set(sample))
    if len(unique_prices) < 2:
        raise InvalidTickSizeError(
            message="All sampled prices are identical; cannot detect tick size."
        )

    # Compute differences
    diffs = []
    for i in range(1, len(unique_prices)):
        diff = unique_prices[i] - unique_prices[i - 1]
        if diff > 0:
            diffs.append(diff)

    if not diffs:
        raise InvalidTickSizeError(
            message="No positive price differences found in sample."
        )

    # GCD of all differences
    # Convert to integers to use math.gcd, then convert back
    # Find the scale factor (number of decimal places)
    max_precision = max(abs(d.as_tuple().exponent) for d in diffs)
    scale = Decimal(10) ** max_precision

    int_diffs = [int(d * scale) for d in diffs]

    from math import gcd
    from functools import reduce

    result_int = reduce(gcd, int_diffs)
    tick_size = Decimal(result_int) / scale

    if tick_size <= 0:
        raise InvalidTickSizeError(
            message=f"Computed tick size is non-positive: {tick_size}"
        )

    return tick_size.normalize()

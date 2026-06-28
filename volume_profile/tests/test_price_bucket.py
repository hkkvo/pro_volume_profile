"""
Tests for Decimal utilities and Price Bucket Engine.
"""

import pytest
from decimal import Decimal
from volume_profile.utils.decimal_utils import round_to_tick, decimal_range, tick_distance
from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.exceptions import InvalidTickSizeError

def test_round_to_tick_nearest():
    tick_size = Decimal("0.00001")
    assert round_to_tick(Decimal("1.02343"), tick_size) == Decimal("1.02343")
    assert round_to_tick(Decimal("1.023434"), tick_size) == Decimal("1.02343")
    assert round_to_tick(Decimal("1.023436"), tick_size) == Decimal("1.02344")
    # Half-even rounding
    assert round_to_tick(Decimal("1.023435"), tick_size) == Decimal("1.02344")

def test_round_to_tick_up_down():
    tick_size = Decimal("0.25")
    assert round_to_tick(Decimal("100.10"), tick_size, "up") == Decimal("100.25")
    assert round_to_tick(Decimal("100.10"), tick_size, "down") == Decimal("100.00")

def test_decimal_range():
    res = decimal_range(Decimal("1.00"), Decimal("1.03"), Decimal("0.01"))
    expected = [Decimal("1.00"), Decimal("1.01"), Decimal("1.02"), Decimal("1.03")]
    assert res == expected

def test_tick_distance():
    dist = tick_distance(Decimal("1.00000"), Decimal("1.00005"), Decimal("0.00001"))
    assert dist == 5

def test_price_bucket_engine():
    engine = PriceBucketEngine(Decimal("0.25"))
    
    assert engine.quantize(Decimal("10.125")) == Decimal("10.00") # round half even goes down to even here? Wait, 10.125 / 0.25 = 40.5. Half even -> 40.0 * 0.25 = 10.00. Correct.
    
    # Using explicit rounding modes to be safe
    assert engine.quantize(Decimal("10.10"), mode="up") == Decimal("10.25")
    assert engine.quantize(Decimal("10.10"), mode="down") == Decimal("10.00")
    
    assert engine.distance(Decimal("10.00"), Decimal("11.00")) == 4
    
    r = engine.range(Decimal("10.00"), Decimal("10.75"))
    assert len(r) == 4
    assert r == [Decimal("10.00"), Decimal("10.25"), Decimal("10.50"), Decimal("10.75")]

def test_invalid_tick_size():
    with pytest.raises(InvalidTickSizeError):
        PriceBucketEngine(Decimal("-0.01"))
    
    with pytest.raises(InvalidTickSizeError):
        round_to_tick(Decimal("1.0"), Decimal("0.0"))

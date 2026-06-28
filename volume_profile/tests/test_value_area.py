"""
Tests for the Value Area computation algorithm.
"""

from decimal import Decimal
from volume_profile.engine.price_bucket_engine import PriceBucketEngine
from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.engine.value_area_engine import ValueAreaEngine

def test_value_area_70_percent():
    bucket = PriceBucketEngine(Decimal("1.0"))
    agg = VolumeAggregator(bucket)
    va_engine = ValueAreaEngine(target_pct=0.70)
    
    # Normal distribution curve centered at 102
    agg.add(Decimal("100.0"), 10.0)
    agg.add(Decimal("101.0"), 20.0)
    agg.add(Decimal("102.0"), 40.0) # POC
    agg.add(Decimal("103.0"), 20.0)
    agg.add(Decimal("104.0"), 10.0)
    
    # Total volume = 100. Target = 70.
    # Start at POC (102): vol = 40
    # Next step: compare (103,104) vs (101,100).
    # Up side = 30. Down side = 30.
    # Tie-breaker rule: go UP first.
    # Add (103, 104) -> vol = 40 + 30 = 70.
    # Target reached!
    
    va = va_engine.compute(agg)
    assert va is not None
    assert va.val == Decimal("102.0")
    assert va.vah == Decimal("104.0")
    assert va.va_volume == 70.0

def test_value_area_skewed():
    bucket = PriceBucketEngine(Decimal("1.0"))
    agg = VolumeAggregator(bucket)
    va_engine = ValueAreaEngine(target_pct=0.70)
    
    # Skewed downwards
    agg.add(Decimal("100.0"), 40.0) 
    agg.add(Decimal("101.0"), 40.0) # POC (first one technically, or last depending on order? Aggregator keeps first if equal. Actually it only updates if strictly >. So 100 is POC.)
    agg.add(Decimal("102.0"), 15.0)
    agg.add(Decimal("103.0"), 5.0)
    
    # Let's explicitly set POC to 101 to avoid ambiguity
    agg.add(Decimal("101.0"), 1.0) # Now 101 is POC (41.0)
    # Total = 40 + 41 + 15 + 5 = 101. Target = 70.7
    # Start at 101: vol = 41
    # Check up (102, 103) = 20. Check down (100) = 40.
    # Down wins.
    # Add 100 -> vol = 41 + 40 = 81.
    # Target reached!
    
    va = va_engine.compute(agg)
    assert va.val == Decimal("100.0")
    assert va.vah == Decimal("101.0")
    assert va.va_volume == 81.0

def test_value_area_empty():
    bucket = PriceBucketEngine(Decimal("1.0"))
    agg = VolumeAggregator(bucket)
    va_engine = ValueAreaEngine(target_pct=0.70)
    
    assert va_engine.compute(agg) is None

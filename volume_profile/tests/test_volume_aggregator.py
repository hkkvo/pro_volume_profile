"""
Tests for the core Volume Aggregator.
"""

from decimal import Decimal
from volume_profile.engine.volume_aggregator import VolumeAggregator
from volume_profile.engine.price_bucket_engine import PriceBucketEngine

def test_volume_aggregator_basic():
    bucket = PriceBucketEngine(Decimal("1.0"))
    agg = VolumeAggregator(bucket)
    
    assert agg.is_empty
    assert agg.total_volume == 0.0
    
    agg.add(Decimal("100.0"), 50.0)
    agg.add(Decimal("101.0"), 100.0)
    agg.add(Decimal("101.0"), 200.0)
    agg.add(Decimal("102.0"), 20.0)
    
    assert not agg.is_empty
    assert agg.total_volume == 370.0
    assert agg.level_count == 3
    
    # Test POC
    assert agg.max_volume == 300.0
    assert agg.max_volume_price == Decimal("101.0")
    
    # Test individual levels
    assert agg.get(Decimal("100.0")) == 50.0
    assert agg.get(Decimal("101.0")) == 300.0
    assert agg.get(Decimal("103.0")) == 0.0
    
    # Test volume_above / volume_below
    assert agg.volume_above(Decimal("101.0")) == 20.0
    assert agg.volume_below(Decimal("101.0")) == 50.0

def test_volume_aggregator_delta():
    bucket = PriceBucketEngine(Decimal("1.0"))
    agg = VolumeAggregator(bucket)
    
    # Net buying at 100
    agg.add(Decimal("100.0"), 50.0, side="buy")
    agg.add(Decimal("100.0"), 20.0, side="sell")
    
    assert agg.get(Decimal("100.0")) == 70.0
    assert agg.get_delta(Decimal("100.0")) == 30.0
    
    # Net selling at 101
    agg.add(Decimal("101.0"), 100.0, side="sell")
    
    assert agg.get_delta(Decimal("101.0")) == -100.0

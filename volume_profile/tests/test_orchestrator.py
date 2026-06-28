"""
Integration test for the full Volume Profile Engine Orchestrator.
"""

from decimal import Decimal
from datetime import datetime, timezone
from volume_profile.config import VolumeProfileConfig, InstrumentConfig
from volume_profile.orchestrator import VolumeProfileEngine
from volume_profile.models.tick import TradeTick

def test_orchestrator_basic_flow():
    config = VolumeProfileConfig(
        instrument=InstrumentConfig(symbol='TEST', tick_size=Decimal('1.0'), price_precision=1),
        hvn_lvn_recompute_interval=5, # Recompute often for the test
    )
    
    engine = VolumeProfileEngine(config)
    
    base_time = datetime(2025, 1, 1, 10, 0, tzinfo=timezone.utc)
    
    # Create a nice bell curve of ticks
    ticks = [
        TradeTick(base_time, Decimal("100.0"), 10.0),
        TradeTick(base_time, Decimal("101.0"), 30.0),
        TradeTick(base_time, Decimal("102.0"), 60.0), # POC
        TradeTick(base_time, Decimal("103.0"), 30.0),
        TradeTick(base_time, Decimal("104.0"), 10.0),
    ]
    
    for t in ticks:
        engine.process_tick(t)
        
    engine._recompute_periodic()
    
    res = engine.get_profile()
    
    assert res.total_volume == 140.0
    assert res.poc.price == Decimal("102.0")
    assert res.poc.volume == 60.0
    
    assert res.value_area is not None
    assert res.vwap is not None
    
    assert res.statistics.level_count == 5
    assert len(res.hvns) >= 1
    
    assert res.shape_classification is not None

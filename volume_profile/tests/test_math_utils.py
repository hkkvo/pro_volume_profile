"""
Tests for mathematical utilities in the Volume Profile Engine.
"""

import math
from volume_profile.utils.math_utils import WelfordAccumulator, shannon_entropy, compute_median

def test_welford_accumulator_basic():
    acc = WelfordAccumulator()
    values = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
    
    for v in values:
        acc.update(v)
        
    assert acc.n == 8
    assert math.isclose(acc.mean, 5.0)
    assert math.isclose(acc.variance, 4.0)
    assert math.isclose(acc.std_dev, 2.0)
    
def test_welford_accumulator_single_value():
    acc = WelfordAccumulator()
    acc.update(10.0)
    
    assert acc.n == 1
    assert math.isclose(acc.mean, 10.0)
    assert acc.variance == 0.0
    assert acc.std_dev == 0.0
    
def test_welford_accumulator_skewness_kurtosis():
    acc = WelfordAccumulator()
    # A perfectly symmetric distribution
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    for v in values:
        acc.update(v)
        
    assert math.isclose(acc.skewness, 0.0, abs_tol=1e-9)
    # Uniform discrete distribution has negative excess kurtosis
    assert acc.kurtosis < 0.0

def test_shannon_entropy():
    # Uniform distribution (max entropy)
    values_uniform = [10.0, 10.0, 10.0, 10.0]
    ent_uniform = shannon_entropy(values_uniform)
    assert math.isclose(ent_uniform, 2.0)  # log2(4) = 2.0
    
    # Concentrated distribution (zero entropy)
    values_concentrated = [0.0, 40.0, 0.0, 0.0]
    ent_conc = shannon_entropy(values_concentrated)
    assert math.isclose(ent_conc, 0.0)

def test_compute_median():
    assert compute_median([1.0, 3.0, 5.0]) == 3.0
    assert compute_median([1.0, 2.0, 3.0, 4.0]) == 2.5
    assert compute_median([]) == 0.0

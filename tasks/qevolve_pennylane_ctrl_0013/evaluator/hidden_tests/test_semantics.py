import math
from src.program import make_angle, run_probs

def test_zero_angle():
    probs = run_probs(0.0)
    assert abs(probs[0] - 1.0) < 1e-08
    assert abs(probs[1]) < 1e-08

def test_pi_gives_orthogonal_outcome():
    probs = run_probs(math.pi)
    assert abs(probs[0]) < 1e-08
    assert abs(probs[1] - 1.0) < 1e-08

def test_pi_over_two_gives_balanced_distribution():
    probs = run_probs(math.pi / 2)
    assert abs(probs[0] - 0.5) < 1e-08
    assert abs(probs[1] - 0.5) < 1e-08

def test_distribution_is_normalised():
    probs = run_probs(make_angle())
    assert len(probs) == 2
    assert abs(sum(probs) - 1.0) < 1e-08

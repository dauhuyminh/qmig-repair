import math
from src.program import make_angle, run_probs

def test_zero_angle():
    v0 = run_probs(0.0)
    assert abs(v0[0] - 1.0) < 1e-08
    assert abs(v0[1]) < 1e-08

def test_pi_gives_orthogonal_outcome():
    v0 = run_probs(math.pi)
    assert abs(v0[0]) < 1e-08
    assert abs(v0[1] - 1.0) < 1e-08

def test_pi_over_two_gives_balanced_distribution():
    v0 = run_probs(math.pi / 2)
    assert abs(v0[0] - 0.5) < 1e-08
    assert abs(v0[1] - 0.5) < 1e-08

def test_distribution_is_normalised():
    v0 = run_probs(make_angle())
    assert len(v0) == 2
    assert abs(sum(v0) - 1.0) < 1e-08

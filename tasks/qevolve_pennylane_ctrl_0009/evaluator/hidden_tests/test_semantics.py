import math
from src.program import make_rotation_angle, run_circuit

def test_zero_angle_gives_plus_one():
    assert abs(run_circuit(0.0) - 1.0) < 1e-08

def test_pi_over_two_gives_zero():
    assert abs(run_circuit(math.pi / 2)) < 1e-08

def test_pi_gives_minus_one():
    assert abs(run_circuit(math.pi) + 1.0) < 1e-08

def test_default_angle_matches_cosine():
    assert abs(run_circuit() - math.cos(make_rotation_angle())) < 1e-08

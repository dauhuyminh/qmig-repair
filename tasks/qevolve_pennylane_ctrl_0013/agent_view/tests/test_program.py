import math
from src.program import make_angle, run_probs

def test_make_angle_shape():
    v0 = make_angle()
    assert isinstance(v0, float)

def test_run_probs_value():
    v0 = run_probs(0.0)
    assert isinstance(v0, list)
    assert len(v0) == 2
    assert math.isclose(v0[0], 1.0, rel_tol=1e-09, abs_tol=1e-09)
    assert math.isclose(v0[1], 0.0, rel_tol=1e-09, abs_tol=1e-09)

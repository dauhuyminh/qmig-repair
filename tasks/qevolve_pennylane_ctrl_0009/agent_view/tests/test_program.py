import math
from src.program import make_rotation_angle, run_circuit

def test_make_rotation_angle_shape():
    v0 = make_rotation_angle()
    assert isinstance(v0, float)
    assert v0 > 0.0

def test_run_circuit_value():
    v0 = run_circuit(0.0)
    assert isinstance(v0, float)
    assert math.isclose(v0, 1.0, rel_tol=1e-09, abs_tol=1e-09)

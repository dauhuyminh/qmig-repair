import math
from src.program import make_angle, make_tape, run_execute

def test_make_angle_shape():
    v0 = make_angle()
    assert isinstance(v0, float)

def test_make_tape_shape():
    v0 = make_tape(0.0)
    assert len(v0.operations) == 1
    assert len(v0.measurements) == 1
    assert v0.operations[0].name == 'RX'

def test_run_execute_value():
    v0 = run_execute(0.0)
    assert isinstance(v0, float)
    assert math.isclose(v0, 1.0, rel_tol=1e-09, abs_tol=1e-09)

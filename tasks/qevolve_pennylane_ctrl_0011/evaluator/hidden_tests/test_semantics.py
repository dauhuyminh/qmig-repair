import math
from src.program import make_angle, make_tape, run_execute

def test_zero_angle_gives_plus_one():
    assert abs(run_execute(0.0) - 1.0) < 1e-08

def test_pi_over_two_gives_zero():
    assert abs(run_execute(math.pi / 2)) < 1e-08

def test_pi_gives_minus_one():
    assert abs(run_execute(math.pi) + 1.0) < 1e-08

def test_tape_structure_unchanged():
    v0 = make_tape(make_angle())
    assert len(v0.operations) == 1
    assert v0.operations[0].name == 'RX'

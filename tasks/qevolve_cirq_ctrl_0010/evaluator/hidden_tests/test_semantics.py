from src.program import gate_label, run_measurements

def test_gate_label_unchanged():
    assert gate_label() == 'my_x_gate'

def test_all_ones_for_default_repetitions():
    assert run_measurements(repetitions=8) == [1] * 8

def test_single_repetition():
    assert run_measurements(repetitions=1) == [1]

def test_length_matches_repetitions():
    assert len(run_measurements(repetitions=32)) == 32

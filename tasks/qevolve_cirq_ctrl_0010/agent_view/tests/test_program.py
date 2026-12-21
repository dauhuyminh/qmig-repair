from src.program import gate_label, run_measurements

def test_gate_label():
    assert gate_label() == 'my_x_gate'

def test_run_measurements_shape():
    v0 = run_measurements(8)
    assert isinstance(v0, list)
    assert len(v0) == 8
    assert set(v0).issubset({0, 1})
    assert v0 == [1] * 8

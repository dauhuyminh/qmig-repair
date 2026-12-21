from src.program import make_parameterized_circuit, bind_value

def test_make_parameterized_circuit():
    qc, v0 = make_parameterized_circuit()
    assert qc.num_qubits == 1
    assert len(qc.parameters) == 1
    assert v0 in qc.parameters

def test_bind_value_removes_free_parameter():
    v0 = bind_value(0.5)
    assert v0.num_qubits == 1
    assert len(v0.parameters) == 0
    assert v0.count_ops().get('ry', 0) == 1

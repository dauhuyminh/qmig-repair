from src.program import simple_circuit, run_simple_circuit

def test_simple_circuit_shape():
    qc = simple_circuit()
    assert qc.num_qubits == 1
    assert qc.num_clbits == 1
    assert qc.count_ops().get('measure', 0) == 1

def test_run_simple_circuit_counts():
    v0 = 32
    v1 = run_simple_circuit(shots=v0)
    assert isinstance(v1, dict)
    assert v1
    assert set(v1.keys()).issubset({'0', '1'})
    assert sum(v1.values()) == v0

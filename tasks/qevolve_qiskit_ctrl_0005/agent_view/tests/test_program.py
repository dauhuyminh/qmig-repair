from src.program import make_circuit, run_counts

def test_make_circuit_shape():
    qc = make_circuit()
    assert qc.num_qubits == 1
    assert qc.num_clbits == 1
    assert qc.count_ops().get('x', 0) == 1
    assert qc.count_ops().get('measure', 0) == 1

def test_run_counts_shape():
    v0 = 32
    v1 = run_counts(shots=v0)
    assert isinstance(v1, dict)
    assert v1
    assert set(v1.keys()).issubset({'0', '1'})
    assert sum(v1.values()) == v0

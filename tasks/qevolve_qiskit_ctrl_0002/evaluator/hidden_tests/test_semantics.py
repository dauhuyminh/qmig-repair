from src.program import run_simple_circuit, simple_circuit

def test_circuit_prepares_superposition():
    qc = simple_circuit()
    assert qc.num_qubits == 1
    assert qc.num_clbits == 1
    assert qc.count_ops().get('h', 0) == 1
    assert qc.count_ops().get('measure', 0) == 1

def test_counts_total_matches_shots():
    assert sum(run_simple_circuit(shots=128).values()) == 128

def test_superposition_is_actually_sampled():
    counts = run_simple_circuit(shots=256)
    assert set(counts).issubset({'0', '1'})
    assert counts.get('0', 0) > 0
    assert counts.get('1', 0) > 0
    assert 0.3 <= counts.get('0', 0) / 256 <= 0.7

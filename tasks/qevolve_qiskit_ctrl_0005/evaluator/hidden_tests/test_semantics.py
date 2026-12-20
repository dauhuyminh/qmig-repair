from src.program import make_circuit, run_counts

def test_circuit_is_a_bit_flip():
    qc = make_circuit()
    assert qc.num_qubits == 1
    assert qc.count_ops().get('x', 0) == 1

def test_outcome_is_deterministically_one():
    counts = run_counts(shots=64)
    assert set(counts) == {'1'}
    assert sum(counts.values()) == 64

def test_shot_count_is_respected():
    assert sum(run_counts(shots=7).values()) == 7

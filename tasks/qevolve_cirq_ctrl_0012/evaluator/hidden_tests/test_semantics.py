import cirq
from src.program import final_state, make_circuit, optimize_circuit

def test_unitary_preserved_up_to_global_phase():
    cirq.testing.assert_allclose_up_to_global_phase(cirq.unitary(make_circuit()), cirq.unitary(optimize_circuit()), atol=1e-08)

def test_operation_count_not_increased():
    v0 = len(list(make_circuit().all_operations()))
    v1 = len(list(optimize_circuit().all_operations()))
    assert v1 <= v0

def test_final_state_matches_original_circuit():
    v0 = cirq.final_state_vector(make_circuit(), qubit_order=[cirq.LineQubit(0)])
    cirq.testing.assert_allclose_up_to_global_phase(final_state(), v0, atol=1e-08)

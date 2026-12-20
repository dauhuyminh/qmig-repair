import cirq
from src.program import final_state, make_circuit, optimize_circuit

def test_unitary_preserved_up_to_global_phase():
    cirq.testing.assert_allclose_up_to_global_phase(cirq.unitary(make_circuit()), cirq.unitary(optimize_circuit()), atol=1e-08)

def test_operation_count_not_increased():
    before = len(list(make_circuit().all_operations()))
    after = len(list(optimize_circuit().all_operations()))
    assert after <= before

def test_final_state_matches_original_circuit():
    expected = cirq.final_state_vector(make_circuit(), qubit_order=[cirq.LineQubit(0)])
    cirq.testing.assert_allclose_up_to_global_phase(final_state(), expected, atol=1e-08)

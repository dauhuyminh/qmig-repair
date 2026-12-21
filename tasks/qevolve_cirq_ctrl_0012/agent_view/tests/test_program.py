import cirq
import numpy as np
from src.program import make_circuit, optimize_circuit, final_state

def test_make_circuit_shape():
    v0 = make_circuit()
    v1 = list(v0.all_operations())
    assert len(v1) == 3

def test_optimize_circuit_equivalence():
    v0 = make_circuit()
    v1 = optimize_circuit()
    assert len(list(v1.all_operations())) <= len(list(v0.all_operations()))
    v2 = sorted(v0.all_qubits())
    v3 = sorted(v1.all_qubits())
    v4 = cirq.final_state_vector(v0, qubit_order=v2)
    v5 = cirq.final_state_vector(v1, qubit_order=v3)
    cirq.testing.assert_allclose_up_to_global_phase(v4, v5, atol=1e-08)

def test_final_state_shape():
    v0 = final_state()
    assert isinstance(v0, np.ndarray)
    assert v0.shape == (2,)

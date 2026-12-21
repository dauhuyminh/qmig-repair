import numpy as np
from qiskit.quantum_info import Operator
from src.program import bind_value, make_parameterized_circuit

def test_parameter_removed_after_binding():
    assert len(bind_value(0.7).parameters) == 0

def test_unitary_matches_ry_of_bound_value():
    v0 = 0.7
    v1 = np.array([[np.cos(v0 / 2), -np.sin(v0 / 2)], [np.sin(v0 / 2), np.cos(v0 / 2)]])
    np.testing.assert_allclose(Operator(bind_value(v0)).data, v1, atol=1e-12)

def test_binding_zero_is_identity():
    np.testing.assert_allclose(Operator(bind_value(0.0)).data, np.eye(2), atol=1e-12)

def test_source_circuit_stays_parameterised():
    qc, v0 = make_parameterized_circuit()
    assert len(qc.parameters) == 1
    assert v0.name == 'theta'

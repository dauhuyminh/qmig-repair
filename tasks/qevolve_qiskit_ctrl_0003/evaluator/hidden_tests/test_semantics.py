import numpy as np
from qiskit.quantum_info import Operator
from src.program import bind_value, make_parameterized_circuit

def test_parameter_removed_after_binding():
    assert len(bind_value(0.7).parameters) == 0

def test_unitary_matches_ry_of_bound_value():
    value = 0.7
    expected = np.array([[np.cos(value / 2), -np.sin(value / 2)], [np.sin(value / 2), np.cos(value / 2)]])
    np.testing.assert_allclose(Operator(bind_value(value)).data, expected, atol=1e-12)

def test_binding_zero_is_identity():
    np.testing.assert_allclose(Operator(bind_value(0.0)).data, np.eye(2), atol=1e-12)

def test_source_circuit_stays_parameterised():
    qc, theta = make_parameterized_circuit()
    assert len(qc.parameters) == 1
    assert theta.name == 'theta'

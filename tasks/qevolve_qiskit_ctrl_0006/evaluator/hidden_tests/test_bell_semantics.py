from __future__ import annotations
import math
import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
import src.program as program

def test_bell_circuit_prepares_bell_state_up_to_global_phase():
    v0 = program.make_bell_circuit()
    v1 = v0.remove_final_measurements(inplace=False)
    v2 = Statevector.from_instruction(v1).data
    v3 = np.array([1.0, 0.0, 0.0, 1.0], dtype=complex) / math.sqrt(2.0)
    v4 = abs(np.vdot(v3, v2))
    assert math.isclose(v4, 1.0, rel_tol=1e-09, abs_tol=1e-09)

def test_run_counts_preserves_bell_correlations_and_balanced_marginals():
    v0 = 2048
    v1 = program.run_counts(shots=v0)
    assert set(v1).issubset({'00', '11'}), f'Bell measurements should be correlated; observed outcomes: {v1}'
    v2 = int(v1.get('00', 0))
    v3 = int(v1.get('11', 0))
    assert v2 > 0 and v3 > 0, f'Both Bell outcomes should be observed: {v1}'
    assert v2 + v3 == v0
    v4 = v2 / v0
    assert 0.35 <= v4 <= 0.65, f'Bell outcomes are unexpectedly imbalanced: {v1}'

def test_run_counts_executes_the_current_helper_circuit(monkeypatch):

    def prepare_11():
        qc = QuantumCircuit(2, 2)
        qc.x([0, 1])
        qc.measure([0, 1], [0, 1])
        return qc
    monkeypatch.setattr(program, 'make_bell_circuit', prepare_11)
    v0 = 73
    v1 = program.run_counts(shots=v0)
    assert v1 == {'11': v0}

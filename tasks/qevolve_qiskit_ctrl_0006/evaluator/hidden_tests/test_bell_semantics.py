from __future__ import annotations
import math
import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
import src.program as program

def test_bell_circuit_prepares_bell_state_up_to_global_phase():
    measured = program.make_bell_circuit()
    unitary_circuit = measured.remove_final_measurements(inplace=False)
    actual = Statevector.from_instruction(unitary_circuit).data
    expected = np.array([1.0, 0.0, 0.0, 1.0], dtype=complex) / math.sqrt(2.0)
    overlap = abs(np.vdot(expected, actual))
    assert math.isclose(overlap, 1.0, rel_tol=1e-09, abs_tol=1e-09)

def test_run_counts_preserves_bell_correlations_and_balanced_marginals():
    shots = 2048
    counts = program.run_counts(shots=shots)
    assert set(counts).issubset({'00', '11'}), f'Bell measurements should be correlated; observed outcomes: {counts}'
    n00 = int(counts.get('00', 0))
    n11 = int(counts.get('11', 0))
    assert n00 > 0 and n11 > 0, f'Both Bell outcomes should be observed: {counts}'
    assert n00 + n11 == shots
    p00 = n00 / shots
    assert 0.35 <= p00 <= 0.65, f'Bell outcomes are unexpectedly imbalanced: {counts}'

def test_run_counts_executes_the_current_helper_circuit(monkeypatch):

    def prepare_11():
        qc = QuantumCircuit(2, 2)
        qc.x([0, 1])
        qc.measure([0, 1], [0, 1])
        return qc
    monkeypatch.setattr(program, 'make_bell_circuit', prepare_11)
    shots = 73
    counts = program.run_counts(shots=shots)
    assert counts == {'11': shots}

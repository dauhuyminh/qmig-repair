from qiskit import qasm2
from qiskit.quantum_info import Statevector
from src.program import export_qasm

def test_qasm_parses_and_keeps_registers():
    v0 = qasm2.loads(export_qasm())
    assert v0.num_qubits == 1
    assert v0.num_clbits == 1
    v1 = v0.count_ops()
    assert v1.get('h', 0) == 1
    assert v1.get('measure', 0) == 1

def test_parsed_circuit_prepares_h_state():
    v0 = qasm2.loads(export_qasm()).remove_final_measurements(inplace=False)
    v1 = Statevector.from_instruction(v0).data
    assert abs(abs(v1[0]) - 2 ** (-0.5)) < 1e-09
    assert abs(abs(v1[1]) - 2 ** (-0.5)) < 1e-09

def test_measurement_targets_classical_bit_zero():
    v0 = qasm2.loads(export_qasm())
    v1 = [v2 for v2 in v0.data if v2.operation.name == 'measure']
    assert len(v1) == 1
    assert v0.find_bit(v1[0].qubits[0]).index == 0
    assert v0.find_bit(v1[0].clbits[0]).index == 0

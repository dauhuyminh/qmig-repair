from qiskit import qasm2
from qiskit.quantum_info import Statevector
from src.program import export_qasm

def test_qasm_parses_and_keeps_registers():
    parsed = qasm2.loads(export_qasm())
    assert parsed.num_qubits == 1
    assert parsed.num_clbits == 1
    ops = parsed.count_ops()
    assert ops.get('h', 0) == 1
    assert ops.get('measure', 0) == 1

def test_parsed_circuit_prepares_h_state():
    parsed = qasm2.loads(export_qasm()).remove_final_measurements(inplace=False)
    state = Statevector.from_instruction(parsed).data
    assert abs(abs(state[0]) - 2 ** (-0.5)) < 1e-09
    assert abs(abs(state[1]) - 2 ** (-0.5)) < 1e-09

def test_measurement_targets_classical_bit_zero():
    parsed = qasm2.loads(export_qasm())
    measurements = [inst for inst in parsed.data if inst.operation.name == 'measure']
    assert len(measurements) == 1
    assert parsed.find_bit(measurements[0].qubits[0]).index == 0
    assert parsed.find_bit(measurements[0].clbits[0]).index == 0

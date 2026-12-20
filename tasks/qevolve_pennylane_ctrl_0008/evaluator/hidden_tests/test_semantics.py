import numpy as np
from src.program import export_qasm, make_script
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
CX = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]], dtype=complex)
GATES_1Q = {'h': H, 'x': np.array([[0, 1], [1, 0]], dtype=complex)}

def parse_program(text):
    n_qubits = 0
    gates = []
    for raw in text.splitlines():
        line = raw.strip().rstrip(';')
        if not line or line.startswith(('OPENQASM', 'include', 'creg', 'measure')):
            continue
        if line.startswith('qreg'):
            n_qubits = int(line.split('[')[1].split(']')[0])
            continue
        parts = line.split()
        name = parts[0]
        qubits = [int(q.strip()[2:-1]) for q in parts[1].split(',')]
        gates.append((name, qubits))
    return (n_qubits, gates)

def apply_1q(state, matrix, qubit, n):
    tensor = state.reshape([2] * n)
    tensor = np.tensordot(matrix, tensor, axes=([1], [qubit]))
    tensor = np.moveaxis(tensor, 0, qubit)
    return tensor.reshape(-1)

def apply_2q(state, matrix, q1, q2, n):
    tensor = state.reshape([2] * n)
    moved = np.moveaxis(tensor, [q1, q2], [0, 1])
    shape = moved.shape
    out = matrix @ moved.reshape(4, -1)
    out = out.reshape(shape)
    out = np.moveaxis(out, [0, 1], [q1, q2])
    return out.reshape(-1)

def simulate(text):
    n, gates = parse_program(text)
    state = np.zeros(2 ** n, dtype=complex)
    state[0] = 1.0
    for name, qubits in gates:
        if name in GATES_1Q:
            state = apply_1q(state, GATES_1Q[name], qubits[0], n)
        elif name == 'cx':
            state = apply_2q(state, CX, qubits[0], qubits[1], n)
        else:
            raise AssertionError(f'unexpected gate in export: {name}')
    return (n, state)

def test_header_and_registers():
    text = export_qasm()
    assert 'OPENQASM 2.0' in text
    assert 'qreg q[2]' in text

def test_bell_gates_present():
    text = export_qasm()
    assert 'h q[0]' in text
    assert 'cx q[0],q[1]' in text

def test_parsed_program_prepares_bell_state():
    n, state = simulate(export_qasm())
    assert n == 2
    expected = np.array([2 ** (-0.5), 0, 0, 2 ** (-0.5)], dtype=complex)
    assert abs(abs(np.vdot(state, expected)) - 1) < 1e-09

def test_script_has_two_wires():
    assert make_script().wires.tolist() == [0, 1]

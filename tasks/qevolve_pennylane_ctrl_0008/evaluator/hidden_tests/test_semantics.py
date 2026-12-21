import numpy as np
from src.program import export_qasm, make_script
H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)
CX = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 1, 0]], dtype=complex)
GATES_1Q = {'h': H, 'x': np.array([[0, 1], [1, 0]], dtype=complex)}

def parse_program(text):
    v0 = 0
    v1 = []
    for v2 in text.splitlines():
        v3 = v2.strip().rstrip(';')
        if not v3 or v3.startswith(('OPENQASM', 'include', 'creg', 'measure')):
            continue
        if v3.startswith('qreg'):
            v0 = int(v3.split('[')[1].split(']')[0])
            continue
        v4 = v3.split()
        v5 = v4[0]
        v6 = [int(q.strip()[2:-1]) for q in v4[1].split(',')]
        v1.append((v5, v6))
    return (v0, v1)

def apply_1q(state, matrix, qubit, n):
    v0 = state.reshape([2] * n)
    v0 = np.tensordot(matrix, v0, axes=([1], [qubit]))
    v0 = np.moveaxis(v0, 0, qubit)
    return v0.reshape(-1)

def apply_2q(state, matrix, q1, q2, n):
    v0 = state.reshape([2] * n)
    v1 = np.moveaxis(v0, [q1, q2], [0, 1])
    v2 = v1.shape
    v3 = matrix @ v1.reshape(4, -1)
    v3 = v3.reshape(v2)
    v3 = np.moveaxis(v3, [0, 1], [q1, q2])
    return v3.reshape(-1)

def simulate(text):
    n, v1 = parse_program(text)
    v0 = np.zeros(2 ** n, dtype=complex)
    v0[0] = 1.0
    for v2, v3 in v1:
        if v2 in GATES_1Q:
            v0 = apply_1q(v0, GATES_1Q[v2], v3[0], n)
        elif v2 == 'cx':
            v0 = apply_2q(v0, CX, v3[0], v3[1], n)
        else:
            raise AssertionError(f'unexpected gate in export: {v2}')
    return (n, v0)

def test_header_and_registers():
    v0 = export_qasm()
    assert 'OPENQASM 2.0' in v0
    assert 'qreg q[2]' in v0

def test_bell_gates_present():
    v0 = export_qasm()
    assert 'h q[0]' in v0
    assert 'cx q[0],q[1]' in v0

def test_parsed_program_prepares_bell_state():
    n, v1 = simulate(export_qasm())
    assert n == 2
    v0 = np.array([2 ** (-0.5), 0, 0, 2 ** (-0.5)], dtype=complex)
    assert abs(abs(np.vdot(v1, v0)) - 1) < 1e-09

def test_script_has_two_wires():
    assert make_script().wires.tolist() == [0, 1]

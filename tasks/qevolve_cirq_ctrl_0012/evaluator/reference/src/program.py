import cirq

def make_circuit():
    q = cirq.LineQubit(0)
    return cirq.Circuit(cirq.H(q), cirq.Z(q), cirq.S(q))

def optimize_circuit():
    v0 = make_circuit()
    return cirq.merge_single_qubit_gates_to_phased_x_and_z(v0)

def final_state():
    v0 = optimize_circuit()
    v1 = sorted(v0.all_qubits())
    return cirq.final_state_vector(v0, qubit_order=v1)

import pennylane as qml
from pennylane.tape import QuantumScript

def make_script():
    v0 = [qml.Hadamard(wires=0), qml.CNOT(wires=[0, 1])]
    v1 = [qml.probs(wires=[0, 1])]
    return QuantumScript(v0, v1)

def export_qasm():
    v0 = make_script()
    return qml.to_openqasm(v0)

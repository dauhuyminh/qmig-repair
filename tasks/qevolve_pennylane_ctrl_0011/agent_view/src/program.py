import pennylane as qml
from pennylane.tape import QuantumScript

def make_angle():
    return 0.0

def make_tape(x=None):
    if x is None:
        x = make_angle()
    v0 = [qml.RX(x, wires=0)]
    v1 = [qml.expval(qml.PauliZ(0))]
    return QuantumScript(v0, v1)

def run_execute(x=None):
    v0 = make_tape(x)
    v1 = qml.device('default.qubit', wires=1)
    v2 = qml.execute([v0], v1, max_expansion=10)
    return float(v2[0])

import pennylane as qml

def make_angle():
    return 0.0

def run_probs(x=None):
    if x is None:
        x = make_angle()
    v0 = qml.device('default.qubit.legacy', wires=1)

    @qml.qnode(v0)
    def circuit(angle):
        qml.RY(angle, wires=0)
        return qml.probs(wires=0)
    v1 = circuit(x)
    return [float(v) for v in v1]

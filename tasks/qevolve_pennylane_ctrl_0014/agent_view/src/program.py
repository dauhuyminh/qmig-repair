import pennylane as qml

def make_operator():
    return qml.X(0) @ qml.X(0)

def simplify_matrix():
    op = make_operator()
    v0 = qml.pauli.simplify(op)
    return qml.matrix(v0)

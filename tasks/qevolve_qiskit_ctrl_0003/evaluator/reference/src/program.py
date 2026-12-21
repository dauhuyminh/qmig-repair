from qiskit.circuit import QuantumCircuit, Parameter

def make_parameterized_circuit():
    v0 = Parameter('theta')
    qc = QuantumCircuit(1)
    qc.ry(v0, 0)
    return (qc, v0)

def bind_value(value: float):
    qc, v1 = make_parameterized_circuit()
    v0 = qc.assign_parameters({v1: value})
    return v0

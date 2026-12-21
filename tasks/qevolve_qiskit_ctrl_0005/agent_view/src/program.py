from qiskit import QuantumCircuit, transpile
from qiskit import BasicAer

def make_circuit():
    qc = QuantumCircuit(1, 1)
    qc.x(0)
    qc.measure(0, 0)
    return qc

def run_counts(shots: int=32):
    qc = make_circuit()
    v0 = BasicAer.get_backend('qasm_simulator')
    v1 = transpile(qc, v0)
    v2 = v0.run(v1, shots=shots).result()
    return v2.get_counts()

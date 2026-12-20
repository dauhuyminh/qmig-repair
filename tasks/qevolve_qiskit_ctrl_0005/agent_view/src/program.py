from qiskit import QuantumCircuit, transpile
from qiskit import BasicAer

def make_circuit():
    qc = QuantumCircuit(1, 1)
    qc.x(0)
    qc.measure(0, 0)
    return qc

def run_counts(shots: int=32):
    qc = make_circuit()
    backend = BasicAer.get_backend('qasm_simulator')
    tqc = transpile(qc, backend)
    result = backend.run(tqc, shots=shots).result()
    return result.get_counts()

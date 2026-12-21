from qiskit import QuantumCircuit, transpile
from qiskit.providers.fake_provider import GenericBackendV2

def bell_counts(shots: int=64):
    qc = QuantumCircuit(2, 2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure([0, 1], [0, 1])
    v0 = GenericBackendV2(num_qubits=2)
    v1 = transpile(qc, v0)
    v2 = v0.run(v1, shots=shots)
    v3 = v2.result()
    return v3.get_counts()

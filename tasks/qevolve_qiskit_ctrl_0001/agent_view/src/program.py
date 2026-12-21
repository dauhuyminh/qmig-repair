from qiskit import QuantumCircuit, execute
from qiskit.providers.fake_provider import GenericBackendV2

def bell_counts(shots: int=64):
    qc = QuantumCircuit(2, 2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure([0, 1], [0, 1])
    v0 = GenericBackendV2(num_qubits=2)
    v1 = execute(qc, v0, shots=shots)
    v2 = v1.result()
    return v2.get_counts()

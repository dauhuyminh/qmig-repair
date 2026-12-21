from qiskit import QuantumCircuit, transpile
from qiskit.utils import QuantumInstance
from qiskit.providers.fake_provider import GenericBackendV2

def simple_circuit():
    qc = QuantumCircuit(1, 1)
    qc.h(0)
    qc.measure(0, 0)
    return qc

def run_simple_circuit(shots: int=32):
    v0 = GenericBackendV2(num_qubits=1, basis_gates=['id', 'rz', 'sx', 'x'], seed=42)
    qc = simple_circuit()
    v1 = transpile(qc, v0)
    v2 = QuantumInstance(v0, shots=shots)
    v3 = v2.execute([v1])
    return v3.get_counts()

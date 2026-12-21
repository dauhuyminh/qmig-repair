import importlib.util
import json
import sys
import numpy as np

def load(path: str, name: str):
    v0 = importlib.util.spec_from_file_location(name, path)
    v1 = importlib.util.module_from_spec(v0)
    sys.modules[name] = v1
    v0.loader.exec_module(v1)
    return v1

def main() -> int:
    v1, v2, v3 = sys.argv[1:4]
    v0 = {'task': v1}
    try:
        v4 = load(v2, 'candidate_program')
        v5 = load(v3, 'reference_program')
    except Exception as exc:
        v0['error'] = f'{type(exc).__name__}: {exc}'
        print(json.dumps(v0))
        return 0
    try:
        if v1 == 'qevolve_qiskit_ctrl_0004':
            from qiskit.qasm2 import loads
            v6, v7 = (v4.make_circuit(), v5.make_circuit())
            v0['ops_equal'] = dict(v6.count_ops()) == dict(v7.count_ops())
            v0['regs_equal'] = (v6.num_qubits, v6.num_clbits) == (v7.num_qubits, v7.num_clbits)
            v8, v9 = (v4.export_qasm(), v5.export_qasm())
            v10, v11 = (loads(v8), loads(v9))
            v0['parsed_ops_equal'] = dict(v10.count_ops()) == dict(v11.count_ops())
            v0['text_equal'] = v8.strip() == v9.strip()
            v0['equivalent'] = bool(v0['ops_equal'] and v0['regs_equal'] and v0['parsed_ops_equal'])
        elif v1 == 'qevolve_qiskit_ctrl_0006':
            from qiskit.quantum_info import Statevector
            qc = v4.make_bell_circuit().remove_final_measurements(inplace=False)
            qr = v5.make_bell_circuit().remove_final_measurements(inplace=False)
            v12 = Statevector.from_instruction(qc).data
            v13 = Statevector.from_instruction(qr).data
            v0['statevector_overlap'] = float(abs(np.vdot(v12, v13)))
            v14 = v4.run_counts(shots=4096)
            v15 = v5.run_counts(shots=4096)
            v0['counts_keys_candidate'] = sorted(v14)
            v0['counts_keys_reference'] = sorted(v15)
            v0['support_ok'] = set(v14).issubset({'00', '11'})
            v0['total_ok'] = sum(v14.values()) == 4096
            v0['equivalent'] = bool(v0['statevector_overlap'] > 1 - 1e-08 and v0['support_ok'] and v0['total_ok'])
        elif v1 == 'qevolve_cirq_ctrl_0012':
            import cirq
            v16 = v4.make_circuit()
            v17 = v4.optimize_circuit()
            v18 = v5.optimize_circuit()
            v0['ops_before'] = len(list(v16.all_operations()))
            v0['ops_after'] = len(list(v17.all_operations()))
            v0['unitary_equiv_original'] = bool(cirq.linalg.allclose_up_to_global_phase(cirq.unitary(v16), cirq.unitary(v17), atol=1e-08))
            v0['unitary_equiv_reference'] = bool(cirq.linalg.allclose_up_to_global_phase(cirq.unitary(v17), cirq.unitary(v18), atol=1e-08))
            v12 = v4.final_state()
            v13 = v5.final_state()
            v0['state_equiv_reference'] = bool(cirq.linalg.allclose_up_to_global_phase(v12, v13, atol=1e-08))
            v0['equivalent'] = bool(v0['unitary_equiv_original'] and v0['unitary_equiv_reference'] and v0['state_equiv_reference'])
        else:
            v0['error'] = 'unsupported task'
    except Exception as exc:
        v0['error'] = f'{type(exc).__name__}: {exc}'
    print(json.dumps(v0))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

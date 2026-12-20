import importlib.util
import json
import sys
import numpy as np

def load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def main() -> int:
    task, cand_path, ref_path = sys.argv[1:4]
    out = {'task': task}
    try:
        cand = load(cand_path, 'candidate_program')
        ref = load(ref_path, 'reference_program')
    except Exception as exc:
        out['error'] = f'{type(exc).__name__}: {exc}'
        print(json.dumps(out))
        return 0
    try:
        if task == 'qevolve_qiskit_ctrl_0004':
            from qiskit.qasm2 import loads
            qc_c, qc_r = (cand.make_circuit(), ref.make_circuit())
            out['ops_equal'] = dict(qc_c.count_ops()) == dict(qc_r.count_ops())
            out['regs_equal'] = (qc_c.num_qubits, qc_c.num_clbits) == (qc_r.num_qubits, qc_r.num_clbits)
            text_c, text_r = (cand.export_qasm(), ref.export_qasm())
            parsed_c, parsed_r = (loads(text_c), loads(text_r))
            out['parsed_ops_equal'] = dict(parsed_c.count_ops()) == dict(parsed_r.count_ops())
            out['text_equal'] = text_c.strip() == text_r.strip()
            out['equivalent'] = bool(out['ops_equal'] and out['regs_equal'] and out['parsed_ops_equal'])
        elif task == 'qevolve_qiskit_ctrl_0006':
            from qiskit.quantum_info import Statevector
            qc = cand.make_bell_circuit().remove_final_measurements(inplace=False)
            qr = ref.make_bell_circuit().remove_final_measurements(inplace=False)
            state_c = Statevector.from_instruction(qc).data
            state_r = Statevector.from_instruction(qr).data
            out['statevector_overlap'] = float(abs(np.vdot(state_c, state_r)))
            counts_c = cand.run_counts(shots=4096)
            counts_r = ref.run_counts(shots=4096)
            out['counts_keys_candidate'] = sorted(counts_c)
            out['counts_keys_reference'] = sorted(counts_r)
            out['support_ok'] = set(counts_c).issubset({'00', '11'})
            out['total_ok'] = sum(counts_c.values()) == 4096
            out['equivalent'] = bool(out['statevector_overlap'] > 1 - 1e-08 and out['support_ok'] and out['total_ok'])
        elif task == 'qevolve_cirq_ctrl_0012':
            import cirq
            original_c = cand.make_circuit()
            optimized_c = cand.optimize_circuit()
            optimized_r = ref.optimize_circuit()
            out['ops_before'] = len(list(original_c.all_operations()))
            out['ops_after'] = len(list(optimized_c.all_operations()))
            out['unitary_equiv_original'] = bool(cirq.linalg.allclose_up_to_global_phase(cirq.unitary(original_c), cirq.unitary(optimized_c), atol=1e-08))
            out['unitary_equiv_reference'] = bool(cirq.linalg.allclose_up_to_global_phase(cirq.unitary(optimized_c), cirq.unitary(optimized_r), atol=1e-08))
            state_c = cand.final_state()
            state_r = ref.final_state()
            out['state_equiv_reference'] = bool(cirq.linalg.allclose_up_to_global_phase(state_c, state_r, atol=1e-08))
            out['equivalent'] = bool(out['unitary_equiv_original'] and out['unitary_equiv_reference'] and out['state_equiv_reference'])
        else:
            out['error'] = 'unsupported task'
    except Exception as exc:
        out['error'] = f'{type(exc).__name__}: {exc}'
    print(json.dumps(out))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

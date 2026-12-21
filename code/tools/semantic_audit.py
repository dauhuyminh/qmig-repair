import csv
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import AUDIT_ROOT, BENCH_ROOT, PILOT_ROOT, python_for
STUDY = PILOT_ROOT
BENCH = BENCH_ROOT / 'benchmarks' / 'controlled'
PROBE = Path(__file__).resolve().parent / 'probe_semantics.py'
OUT = AUDIT_ROOT / 'semantic_audit.csv'
TASKS = {'qevolve_qiskit_ctrl_0004': ('qiskit', 'QEVOLVE-004'), 'qevolve_qiskit_ctrl_0006': ('qiskit', 'QEVOLVE-006'), 'qevolve_cirq_ctrl_0012': ('cirq', 'QEVOLVE-012')}

def venv_python(ecosystem: str) -> Path:
    return python_for(ecosystem)

def reference_source(task_id: str, ecosystem: str) -> Path:
    v0 = 'qiskit' if ecosystem == 'qiskit' else 'cirq'
    for v1 in (BENCH / v0 / task_id, BENCH / task_id):
        v2 = v1 / 'src' / 'program.py'
        if v2.exists():
            return v2
    return BENCH / v0 / task_id / 'src' / 'program.py'

def excluded_run_ids() -> set:
    v0 = STUDY / 'prepaper_aggregate' / 'excluded_runs.csv'
    if not v0.exists():
        return set()
    with v0.open(encoding='utf-8-sig') as fh:
        return {v1['run_id'].strip() for v1 in csv.DictReader(fh) if v1.get('run_id')}

def main() -> int:
    v0 = []
    v1 = excluded_run_ids()
    for v4, (v8, v9) in TASKS.items():
        v5 = reference_source(v4, v8)
        py = venv_python(v8)
        if not v5.exists():
            print(f'[skip] missing reference {v5}', file=sys.stderr)
            continue
        for v6 in sorted((STUDY / v9 / 'runs').glob('*/report.json')):
            v10 = json.loads(v6.read_text(encoding='utf-8'))
            if not v10.get('hidden_tests_passed'):
                continue
            if v10['run_id'] in v1:
                continue
            v11 = v6.parent
            v12 = v11 / 'agent_view' / 'src' / 'program.py'
            v13 = subprocess.run([str(py), str(PROBE), v4, str(v12), str(v5)], capture_output=True, text=True, cwd=str(v11), timeout=600)
            v14 = (v13.stdout or '').strip().splitlines()
            try:
                v15 = json.loads(v14[-1]) if v14 else {'error': 'no output'}
            except json.JSONDecodeError:
                v15 = {'error': f'unparsable probe output: {v13.stdout[:200]}'}
            if v13.returncode != 0 and 'error' not in v15:
                v15['error'] = f'probe exit {v13.returncode}: {v13.stderr[-300:]}'
            v0.append({'task_id': v4, 'run_id': v10['run_id'], 'mode': v10['mode'], 'model': v10.get('model', ''), 'hidden_tests_passed': True, 'equivalent': v15.get('equivalent', ''), 'probe_error': v15.get('error', ''), 'detail': json.dumps({k: v for k, v in v15.items() if k not in {'task', 'equivalent', 'error'}}, ensure_ascii=False, sort_keys=True)})
            print(f"{v4} {v10['run_id']} {v10['mode']:<15} equivalent={v15.get('equivalent')} {v15.get('error', '')}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open('w', newline='', encoding='utf-8') as fh:
        v7 = csv.DictWriter(fh, fieldnames=list(v0[0].keys()) if v0 else ['task_id'])
        v7.writeheader()
        v7.writerows(v0)
    v2 = len(v0)
    ok = sum((1 for r in v0 if r['equivalent'] is True))
    v3 = sum((1 for r in v0 if r['probe_error']))
    print(f'\naccepted candidates audited: {v2}; semantically equivalent: {ok}; probe errors: {v3}')
    print(f'written: {OUT}')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

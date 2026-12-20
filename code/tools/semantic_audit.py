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
    sub = 'qiskit' if ecosystem == 'qiskit' else 'cirq'
    for candidate in (BENCH / sub / task_id, BENCH / task_id):
        path = candidate / 'src' / 'program.py'
        if path.exists():
            return path
    return BENCH / sub / task_id / 'src' / 'program.py'

def excluded_run_ids() -> set:
    path = STUDY / 'prepaper_aggregate' / 'excluded_runs.csv'
    if not path.exists():
        return set()
    with path.open(encoding='utf-8-sig') as fh:
        return {row['run_id'].strip() for row in csv.DictReader(fh) if row.get('run_id')}

def main() -> int:
    rows = []
    excluded = excluded_run_ids()
    for task_id, (ecosystem, study_dir) in TASKS.items():
        ref = reference_source(task_id, ecosystem)
        py = venv_python(ecosystem)
        if not ref.exists():
            print(f'[skip] missing reference {ref}', file=sys.stderr)
            continue
        for report_path in sorted((STUDY / study_dir / 'runs').glob('*/report.json')):
            report = json.loads(report_path.read_text(encoding='utf-8'))
            if not report.get('hidden_tests_passed'):
                continue
            if report['run_id'] in excluded:
                continue
            run_dir = report_path.parent
            candidate = run_dir / 'agent_view' / 'src' / 'program.py'
            proc = subprocess.run([str(py), str(PROBE), task_id, str(candidate), str(ref)], capture_output=True, text=True, cwd=str(run_dir), timeout=600)
            line = (proc.stdout or '').strip().splitlines()
            try:
                probe = json.loads(line[-1]) if line else {'error': 'no output'}
            except json.JSONDecodeError:
                probe = {'error': f'unparsable probe output: {proc.stdout[:200]}'}
            if proc.returncode != 0 and 'error' not in probe:
                probe['error'] = f'probe exit {proc.returncode}: {proc.stderr[-300:]}'
            rows.append({'task_id': task_id, 'run_id': report['run_id'], 'mode': report['mode'], 'model': report.get('model', ''), 'hidden_tests_passed': True, 'equivalent': probe.get('equivalent', ''), 'probe_error': probe.get('error', ''), 'detail': json.dumps({k: v for k, v in probe.items() if k not in {'task', 'equivalent', 'error'}}, ensure_ascii=False, sort_keys=True)})
            print(f"{task_id} {report['run_id']} {report['mode']:<15} equivalent={probe.get('equivalent')} {probe.get('error', '')}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open('w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ['task_id'])
        writer.writeheader()
        writer.writerows(rows)
    total = len(rows)
    ok = sum((1 for r in rows if r['equivalent'] is True))
    err = sum((1 for r in rows if r['probe_error']))
    print(f'\naccepted candidates audited: {total}; semantically equivalent: {ok}; probe errors: {err}')
    print(f'written: {OUT}')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

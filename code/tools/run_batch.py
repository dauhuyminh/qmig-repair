import argparse
import csv
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import HARNESS, LOG_ROOT, REPO, RUNS_ROOT, TASKS_ROOT, python_for
MODES = ['one-shot', 'test-guided', 'evidence-gated']

def kill_tree(pid: int) -> None:
    if os.name == 'nt':
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)], capture_output=True, check=False)
        return
    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except Exception:
        pass

def write_manifest(plan: list, runs_root: Path, name: str='batch_manifest.csv') -> Path:
    v0 = runs_root / name
    v0.parent.mkdir(parents=True, exist_ok=True)
    with v0.open('w', newline='', encoding='utf-8') as fh:
        v1 = csv.DictWriter(fh, fieldnames=list(plan[0].keys()))
        v1.writeheader()
        v1.writerows(plan)
    return v0

def read_task_meta(task_dir: Path) -> dict:
    v0 = {}
    for v1 in (task_dir / 'agent_view' / 'task.yaml').read_text(encoding='utf-8').splitlines():
        if ':' in v1:
            v2, v3 = v1.split(':', 1)
            v0[v2.strip()] = v3.strip().strip('\'"')
    return v0

def discover(tasks_filter) -> list:
    v0 = []
    for v1 in sorted(TASKS_ROOT.iterdir()):
        if not (v1 / 'agent_view' / 'task.yaml').exists():
            continue
        if tasks_filter and v1.name not in tasks_filter:
            continue
        v2 = read_task_meta(v1)
        v0.append({'task_id': v1.name, 'dir': v1, 'ecosystem': v2.get('ecosystem', ''), 'category': v2.get('category', '')})
    return v0

def completed_runs(runs_dir: Path, retry_errors: bool=False) -> int:
    if not runs_dir.exists():
        return 0
    v0 = 0
    for v1 in runs_dir.glob('*/report.json'):
        try:
            v2 = json.loads(v1.read_text(encoding='utf-8')).get('status', '')
        except (json.JSONDecodeError, OSError):
            v2 = ''
        if v2 in {'agent_error', 'provider_error', 'error'} and (not retry_errors):
            continue
        v0 += 1
    return v0

def main() -> int:
    v0 = argparse.ArgumentParser(description='Run the QEVOLVE migration-repair experiment in batch.')
    v0.add_argument('--tasks', default='', help='comma separated task ids; empty = all')
    v0.add_argument('--modes', default=','.join(MODES))
    v0.add_argument('--repeats', type=int, default=5)
    v0.add_argument('--provider', default=os.getenv('LLM_PROVIDER', 'gemini'))
    v0.add_argument('--model', default=os.getenv('LLM_MODEL') or os.getenv('GEMINI_MODEL') or '')
    v0.add_argument('--base-url', default=os.getenv('LLM_BASE_URL', ''))
    v0.add_argument('--temperature', type=float, default=0.0)
    v0.add_argument('--rpm', type=float, default=float(os.getenv('LLM_RPM', '0') or 0), help='requests per minute budget enforced inside each run (0 = off)')
    v0.add_argument('--tpm', type=float, default=float(os.getenv('LLM_TPM', '0') or 0), help='input tokens per minute budget enforced inside each run (0 = off)')
    v0.add_argument('--min-interval', type=float, default=0.0, help='seconds to wait between runs')
    v0.add_argument('--thinking-level', default=os.getenv('LLM_THINKING_LEVEL', ''), help='forwarded to the harness; recorded in the manifest. Gemma 4 accepts MINIMAL or HIGH only.')
    v0.add_argument('--max-iterations', type=int, default=4)
    v0.add_argument('--timeout', type=int, default=120)
    v0.add_argument('--run-timeout', type=int, default=3600, help='per-run wall clock guard, seconds')
    v0.add_argument('--manifest', default='batch_manifest.csv', help='manifest file name inside the runs directory')
    v0.add_argument('--keys-file', default=os.getenv('QEVOLVE_KEYS_FILE', ''), help='file with one API key per line; the runner rotates on quota errors')
    v0.add_argument('--retry-errors', action='store_true', help='treat provider-error runs as pending and retry them')
    v0.add_argument('--schema-repair', action='store_true', help='appendix ablation: forward validator messages to the harness so a rejected response is re-asked with the error instead of blindly')
    v0.add_argument('--max-wall-clock', type=float, default=0.0, help='stop starting new runs after this many seconds (chunked mode)')
    v0.add_argument('--dry-run', action='store_true')
    v1 = v0.parse_args()
    v2 = {t.strip() for t in v1.tasks.split(',') if t.strip()}
    v3 = [m.strip() for m in v1.modes.split(',') if m.strip()]
    for v4 in v3:
        if v4 not in MODES:
            v0.error(f'unknown mode: {v4}')
    v5 = discover(v2)
    if not v5:
        v0.error('no tasks found under study/tasks')
    if not v1.dry_run:
        if not (os.getenv('LLM_API_KEY') or os.getenv('GEMINI_API_KEY')):
            v0.error('set LLM_API_KEY (or GEMINI_API_KEY) before running')
        if not v1.model:
            v0.error('set --model or LLM_MODEL/GEMINI_MODEL')
        if not HARNESS.exists():
            v0.error(f'harness not found: {HARNESS}')
    v6 = []
    for v7 in v5:
        v14 = python_for(v7['ecosystem'])
        for v4 in v3:
            v22 = RUNS_ROOT / v7['task_id'] / v4
            v23 = completed_runs(v22, v1.retry_errors)
            for v24 in range(v1.repeats):
                v6.append({'task_id': v7['task_id'], 'ecosystem': v7['ecosystem'], 'mode': v4, 'repeat': v24 + 1, 'state': 'done' if v24 < v23 else 'pending', 'python': str(v14), 'runs_dir': str(v22), 'thinking_level': v1.thinking_level})
    v8 = [v15 for v15 in v6 if v15['state'] == 'pending']
    print(f'tasks={len(v5)} modes={len(v3)} repeats={v1.repeats} planned={len(v6)} pending={len(v8)} already_done={len(v6) - len(v8)}')
    print(f"provider={v1.provider} model={v1.model or '(unset)'} thinking_level={v1.thinking_level or '(provider default)'} rpm={v1.rpm or 'off'} tpm={v1.tpm or 'off'}")
    if v1.dry_run:
        for v15 in v8[:10]:
            print(f"  [dry-run] {v15['task_id']} {v15['mode']} #{v15['repeat']} -> {v15['runs_dir']}")
        if len(v8) > 10:
            print(f'  ... {len(v8) - 10} more')
        return 0
    if not v8:
        print('nothing to do')
        return 0
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    v9: list[str] = []
    if v1.keys_file:
        v9 = [v27.strip() for v27 in Path(v1.keys_file).read_text(encoding='utf-8').splitlines() if v27.strip()]
        print(f'api keys in pool: {len(v9)}')
    write_manifest(v6, RUNS_ROOT, v1.manifest)
    v10 = []
    v11 = []
    v12 = time.monotonic()
    for v16, v15 in enumerate(v8, start=1):
        if v1.max_wall_clock and time.monotonic() - v12 > v1.max_wall_clock:
            v25 = len(v8) - v16 + 1
            print(f'\nwall-clock budget reached: stopping before run {v16} ({v25} still pending)', flush=True)
            break
        v17 = [v15['python'], '-u', str(HARNESS), '--task-root', str(TASKS_ROOT / v15['task_id']), '--mode', v15['mode'], '--provider', v1.provider, '--model', v1.model, '--temperature', str(v1.temperature), '--max-iterations', str(v1.max_iterations), '--timeout', str(v1.timeout), '--runs-dir', v15['runs_dir']]
        if v1.base_url:
            v17 += ['--base-url', v1.base_url]
        if v1.thinking_level:
            v17 += ['--thinking-level', v1.thinking_level]
        if v1.schema_repair:
            v17.append('--schema-repair')
        if v1.min_interval and v16 > 1:
            time.sleep(v1.min_interval)
        v18 = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        v19 = LOG_ROOT / f"{v18}_{v15['task_id']}_{v15['mode']}_r{v15['repeat']}.log"
        print(f"[{v16}/{len(v8)}] {v15['task_id']} {v15['mode']} r{v15['repeat']}", flush=True)
        v20 = {**os.environ}
        if v1.rpm:
            v20['LLM_RPM'] = str(v1.rpm)
        if v1.tpm:
            v20['LLM_TPM'] = str(v1.tpm)
        if v9:
            v20['GEMINI_API_KEYS'] = ','.join(v9)
        v21 = None
        with v19.open('w', encoding='utf-8', errors='replace') as fh:
            fh.write('$ ' + ' '.join(v17) + '\n\n')
            fh.flush()
            v26 = subprocess.Popen(v17, stdout=fh, stderr=subprocess.STDOUT, text=True, cwd=str(REPO), env=v20)
            try:
                v21 = v26.wait(timeout=v1.run_timeout)
            except subprocess.TimeoutExpired:
                kill_tree(v26.pid)
                try:
                    v26.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
                v21 = 'timeout'
        if v21 == 'timeout':
            v10.append({'task_id': v15['task_id'], 'mode': v15['mode'], 'repeat': v15['repeat'], 'returncode': 'timeout'})
            print('    -> timeout (process tree killed)')
        elif v21 == 2:
            v28 = list((Path(v15['runs_dir']) / v15['task_id'] / v15['mode']).glob(f'{v18}_*/report.json'))
            if v28:
                v11.append({'task_id': v15['task_id'], 'mode': v15['mode'], 'repeat': v15['repeat'], 'returncode': v21})
                print('    -> exit 2 (completed, ended without an accepted submission)')
            else:
                v10.append({'task_id': v15['task_id'], 'mode': v15['mode'], 'repeat': v15['repeat'], 'returncode': v21})
                print(f'    -> exit 2 with no report written (see {v19.name})')
        elif v21 != 0:
            v10.append({'task_id': v15['task_id'], 'mode': v15['mode'], 'repeat': v15['repeat'], 'returncode': v21})
            print(f'    -> exit {v21} (see {v19.name})')
    v13 = write_manifest(v6, RUNS_ROOT, v1.manifest)
    print(f'\nfinished: {len(v8) - len(v10) - len(v11)} ok, {len(v11)} completed non-success, {len(v10)} failed')
    if v11:
        print('non-success outcomes (reports written; the analysis reads their own status field):')
        print(json.dumps(v11, indent=1))
    if v10:
        print(json.dumps(v10, indent=1))
    print(f'manifest: {v13}')
    return 0 if not v10 else 1
if __name__ == '__main__':
    raise SystemExit(main())

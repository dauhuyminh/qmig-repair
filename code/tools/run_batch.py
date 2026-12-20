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
    manifest = runs_root / name
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open('w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=list(plan[0].keys()))
        writer.writeheader()
        writer.writerows(plan)
    return manifest

def read_task_meta(task_dir: Path) -> dict:
    meta = {}
    for line in (task_dir / 'agent_view' / 'task.yaml').read_text(encoding='utf-8').splitlines():
        if ':' in line:
            key, value = line.split(':', 1)
            meta[key.strip()] = value.strip().strip('\'"')
    return meta

def discover(tasks_filter) -> list:
    out = []
    for task_dir in sorted(TASKS_ROOT.iterdir()):
        if not (task_dir / 'agent_view' / 'task.yaml').exists():
            continue
        if tasks_filter and task_dir.name not in tasks_filter:
            continue
        meta = read_task_meta(task_dir)
        out.append({'task_id': task_dir.name, 'dir': task_dir, 'ecosystem': meta.get('ecosystem', ''), 'category': meta.get('category', '')})
    return out

def completed_runs(runs_dir: Path, retry_errors: bool=False) -> int:
    if not runs_dir.exists():
        return 0
    done = 0
    for path in runs_dir.glob('*/report.json'):
        try:
            status = json.loads(path.read_text(encoding='utf-8')).get('status', '')
        except (json.JSONDecodeError, OSError):
            status = ''
        if status in {'agent_error', 'provider_error', 'error'} and (not retry_errors):
            continue
        done += 1
    return done

def main() -> int:
    parser = argparse.ArgumentParser(description='Run the QEVOLVE migration-repair experiment in batch.')
    parser.add_argument('--tasks', default='', help='comma separated task ids; empty = all')
    parser.add_argument('--modes', default=','.join(MODES))
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--provider', default=os.getenv('LLM_PROVIDER', 'gemini'))
    parser.add_argument('--model', default=os.getenv('LLM_MODEL') or os.getenv('GEMINI_MODEL') or '')
    parser.add_argument('--base-url', default=os.getenv('LLM_BASE_URL', ''))
    parser.add_argument('--temperature', type=float, default=0.0)
    parser.add_argument('--rpm', type=float, default=float(os.getenv('LLM_RPM', '0') or 0), help='requests per minute budget enforced inside each run (0 = off)')
    parser.add_argument('--tpm', type=float, default=float(os.getenv('LLM_TPM', '0') or 0), help='input tokens per minute budget enforced inside each run (0 = off)')
    parser.add_argument('--min-interval', type=float, default=0.0, help='seconds to wait between runs')
    parser.add_argument('--thinking-level', default=os.getenv('LLM_THINKING_LEVEL', ''), help='forwarded to the harness; recorded in the manifest. Gemma 4 accepts MINIMAL or HIGH only.')
    parser.add_argument('--max-iterations', type=int, default=4)
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--run-timeout', type=int, default=3600, help='per-run wall clock guard, seconds')
    parser.add_argument('--manifest', default='batch_manifest.csv', help='manifest file name inside the runs directory')
    parser.add_argument('--keys-file', default=os.getenv('QEVOLVE_KEYS_FILE', ''), help='file with one API key per line; the runner rotates on quota errors')
    parser.add_argument('--retry-errors', action='store_true', help='treat provider-error runs as pending and retry them')
    parser.add_argument('--schema-repair', action='store_true', help='appendix ablation: forward validator messages to the harness so a rejected response is re-asked with the error instead of blindly')
    parser.add_argument('--max-wall-clock', type=float, default=0.0, help='stop starting new runs after this many seconds (chunked mode)')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    tasks_filter = {t.strip() for t in args.tasks.split(',') if t.strip()}
    modes = [m.strip() for m in args.modes.split(',') if m.strip()]
    for mode in modes:
        if mode not in MODES:
            parser.error(f'unknown mode: {mode}')
    tasks = discover(tasks_filter)
    if not tasks:
        parser.error('no tasks found under study/tasks')
    if not args.dry_run:
        if not (os.getenv('LLM_API_KEY') or os.getenv('GEMINI_API_KEY')):
            parser.error('set LLM_API_KEY (or GEMINI_API_KEY) before running')
        if not args.model:
            parser.error('set --model or LLM_MODEL/GEMINI_MODEL')
        if not HARNESS.exists():
            parser.error(f'harness not found: {HARNESS}')
    plan = []
    for task in tasks:
        python = python_for(task['ecosystem'])
        for mode in modes:
            runs_dir = RUNS_ROOT / task['task_id'] / mode
            done = completed_runs(runs_dir, args.retry_errors)
            for index in range(args.repeats):
                plan.append({'task_id': task['task_id'], 'ecosystem': task['ecosystem'], 'mode': mode, 'repeat': index + 1, 'state': 'done' if index < done else 'pending', 'python': str(python), 'runs_dir': str(runs_dir), 'thinking_level': args.thinking_level})
    pending = [row for row in plan if row['state'] == 'pending']
    print(f'tasks={len(tasks)} modes={len(modes)} repeats={args.repeats} planned={len(plan)} pending={len(pending)} already_done={len(plan) - len(pending)}')
    print(f"provider={args.provider} model={args.model or '(unset)'} thinking_level={args.thinking_level or '(provider default)'} rpm={args.rpm or 'off'} tpm={args.tpm or 'off'}")
    if args.dry_run:
        for row in pending[:10]:
            print(f"  [dry-run] {row['task_id']} {row['mode']} #{row['repeat']} -> {row['runs_dir']}")
        if len(pending) > 10:
            print(f'  ... {len(pending) - 10} more')
        return 0
    if not pending:
        print('nothing to do')
        return 0
    LOG_ROOT.mkdir(parents=True, exist_ok=True)
    keys: list[str] = []
    if args.keys_file:
        keys = [line.strip() for line in Path(args.keys_file).read_text(encoding='utf-8').splitlines() if line.strip()]
        print(f'api keys in pool: {len(keys)}')
    write_manifest(plan, RUNS_ROOT, args.manifest)
    failures = []
    non_success = []
    chunk_started = time.monotonic()
    for number, row in enumerate(pending, start=1):
        if args.max_wall_clock and time.monotonic() - chunk_started > args.max_wall_clock:
            remaining = len(pending) - number + 1
            print(f'\nwall-clock budget reached: stopping before run {number} ({remaining} still pending)', flush=True)
            break
        command = [row['python'], '-u', str(HARNESS), '--task-root', str(TASKS_ROOT / row['task_id']), '--mode', row['mode'], '--provider', args.provider, '--model', args.model, '--temperature', str(args.temperature), '--max-iterations', str(args.max_iterations), '--timeout', str(args.timeout), '--runs-dir', row['runs_dir']]
        if args.base_url:
            command += ['--base-url', args.base_url]
        if args.thinking_level:
            command += ['--thinking-level', args.thinking_level]
        if args.schema_repair:
            command.append('--schema-repair')
        if args.min_interval and number > 1:
            time.sleep(args.min_interval)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        log_path = LOG_ROOT / f"{stamp}_{row['task_id']}_{row['mode']}_r{row['repeat']}.log"
        print(f"[{number}/{len(pending)}] {row['task_id']} {row['mode']} r{row['repeat']}", flush=True)
        child_env = {**os.environ}
        if args.rpm:
            child_env['LLM_RPM'] = str(args.rpm)
        if args.tpm:
            child_env['LLM_TPM'] = str(args.tpm)
        if keys:
            child_env['GEMINI_API_KEYS'] = ','.join(keys)
        code = None
        with log_path.open('w', encoding='utf-8', errors='replace') as fh:
            fh.write('$ ' + ' '.join(command) + '\n\n')
            fh.flush()
            proc = subprocess.Popen(command, stdout=fh, stderr=subprocess.STDOUT, text=True, cwd=str(REPO), env=child_env)
            try:
                code = proc.wait(timeout=args.run_timeout)
            except subprocess.TimeoutExpired:
                kill_tree(proc.pid)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
                code = 'timeout'
        if code == 'timeout':
            failures.append({'task_id': row['task_id'], 'mode': row['mode'], 'repeat': row['repeat'], 'returncode': 'timeout'})
            print('    -> timeout (process tree killed)')
        elif code == 2:
            written = list((Path(row['runs_dir']) / row['task_id'] / row['mode']).glob(f'{stamp}_*/report.json'))
            if written:
                non_success.append({'task_id': row['task_id'], 'mode': row['mode'], 'repeat': row['repeat'], 'returncode': code})
                print('    -> exit 2 (completed, ended without an accepted submission)')
            else:
                failures.append({'task_id': row['task_id'], 'mode': row['mode'], 'repeat': row['repeat'], 'returncode': code})
                print(f'    -> exit 2 with no report written (see {log_path.name})')
        elif code != 0:
            failures.append({'task_id': row['task_id'], 'mode': row['mode'], 'repeat': row['repeat'], 'returncode': code})
            print(f'    -> exit {code} (see {log_path.name})')
    manifest = write_manifest(plan, RUNS_ROOT, args.manifest)
    print(f'\nfinished: {len(pending) - len(failures) - len(non_success)} ok, {len(non_success)} completed non-success, {len(failures)} failed')
    if non_success:
        print('non-success outcomes (reports written; the analysis reads their own status field):')
        print(json.dumps(non_success, indent=1))
    if failures:
        print(json.dumps(failures, indent=1))
    print(f'manifest: {manifest}')
    return 0 if not failures else 1
if __name__ == '__main__':
    raise SystemExit(main())

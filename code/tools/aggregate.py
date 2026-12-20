import csv
import sys
import json
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ANALYSIS_ROOT, RUNS_ROOT
from classify_errors import error_text, is_provider
RUNS = RUNS_ROOT
OUT = ANALYSIS_ROOT
EXCLUDE_FILE = Path(os.environ.get('QEVOLVE_EXCLUDE', str(RUNS.parent / 'excluded_runs.csv')))

def excluded_ids() -> set:
    if not EXCLUDE_FILE.exists():
        return set()
    with EXCLUDE_FILE.open(encoding='utf-8-sig', newline='') as handle:
        return {row['run_id'].strip() for row in csv.DictReader(handle) if row.get('run_id')}
FIELDS = ['task_id', 'mode', 'run_id', 'excluded', 'status', 'submitted', 'public_pass_at_submission', 'public_pass_at_end', 'hidden_pass', 'success', 'hidden_returncode', 'provider_error', 'error_kind', 'abstained', 'patch_iterations_used', 'api_calls', 'prompt_tokens', 'completion_tokens', 'total_tokens', 'elapsed_seconds', 'model', 'provider', 'temperature', 'candidate_sha256', 'initial_source_sha256']

def token_field(usage, *names) -> str:
    if not isinstance(usage, dict):
        return ''
    for name in names:
        value = usage.get(name)
        if isinstance(value, (int, float)):
            return str(value)
    return ''

def flatten(report: dict, mode_dir: str, run_dir: Path) -> dict:
    usage = report.get('token_usage') or {}
    status = str(report.get('status', ''))
    if status in {'agent_error', 'provider_error', 'error'}:
        kind = 'provider' if is_provider(error_text(run_dir)) else 'agent'
    else:
        kind = ''
    return {'task_id': report.get('task_id', ''), 'mode': report.get('mode', mode_dir), 'run_id': report.get('run_id', ''), 'status': status, 'submitted': report.get('submitted', ''), 'public_pass_at_submission': report.get('public_tests_passed_at_submission', ''), 'public_pass_at_end': report.get('public_tests_passed_at_end', ''), 'hidden_pass': report.get('hidden_tests_passed', ''), 'success': bool(report.get('submitted')) and bool(report.get('hidden_tests_passed')), 'hidden_returncode': report.get('hidden_test_returncode', ''), 'provider_error': kind == 'provider', 'error_kind': kind, 'abstained': report.get('agent_final_decision', '') == 'abstain', 'patch_iterations_used': report.get('patch_iterations_used', ''), 'api_calls': usage.get('api_calls', ''), 'prompt_tokens': token_field(usage, 'prompt_tokens', 'input_tokens', 'prompt'), 'completion_tokens': token_field(usage, 'completion_tokens', 'output_tokens', 'completion'), 'total_tokens': token_field(usage, 'total_tokens', 'total'), 'elapsed_seconds': report.get('elapsed_seconds', ''), 'model': report.get('model', ''), 'provider': report.get('provider', ''), 'temperature': report.get('temperature', ''), 'candidate_sha256': report.get('candidate_sha256', ''), 'initial_source_sha256': report.get('initial_source_sha256', '')}

def truthy(value) -> bool:
    return value is True or str(value).lower() == 'true'

def median(values):
    clean = sorted((float(v) for v in values if v not in ('', None)))
    if not clean:
        return ''
    mid = len(clean) // 2
    return f'{(clean[mid] if len(clean) % 2 else (clean[mid - 1] + clean[mid]) / 2):.3f}'
EXCLUDED = set()

def main() -> int:
    global EXCLUDED
    EXCLUDED = excluded_ids()
    rows = []
    for report_path in sorted(RUNS.glob('*/*/*/report.json')):
        report = json.loads(report_path.read_text(encoding='utf-8'))
        row = flatten(report, report_path.parent.parent.name, report_path.parent)
        row['excluded'] = 1 if report_path.parent.name in EXCLUDED else 0
        rows.append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    if not rows:
        print(f'no report.json found under {RUNS}')
        return 1
    with (OUT / 'all_runs.csv').open('w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    modes = sorted({row['mode'] for row in rows})
    condition_rows = []
    for mode in modes:
        subset = [row for row in rows if row['mode'] == mode]
        condition_rows.append({'mode': mode, 'runs': len(subset), 'excluded': sum((1 for row in subset if truthy(row['excluded']))), 'analysed': sum((1 for row in subset if not truthy(row['excluded']))), 'provider_errors': sum((1 for row in subset if truthy(row['provider_error']))), 'submitted': sum((1 for row in subset if truthy(row['submitted']))), 'hidden_pass': sum((1 for row in subset if truthy(row['hidden_pass']))), 'abstained': sum((1 for row in subset if truthy(row['abstained']))), 'median_total_tokens': median([row['total_tokens'] for row in subset]), 'median_elapsed_seconds': median([row['elapsed_seconds'] for row in subset])})
    with (OUT / 'condition_summary.csv').open('w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=list(condition_rows[0].keys()))
        writer.writeheader()
        writer.writerows(condition_rows)
    task_rows = []
    for task_id in sorted({row['task_id'] for row in rows}):
        for mode in modes:
            subset = [row for row in rows if row['task_id'] == task_id and row['mode'] == mode]
            if not subset:
                continue
            task_rows.append({'task_id': task_id, 'mode': mode, 'runs': len(subset), 'provider_errors': sum((1 for row in subset if truthy(row['provider_error']))), 'submitted': sum((1 for row in subset if truthy(row['submitted']))), 'hidden_pass': sum((1 for row in subset if truthy(row['hidden_pass'])))})
    with (OUT / 'task_condition_summary.csv').open('w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=list(task_rows[0].keys()))
        writer.writeheader()
        writer.writerows(task_rows)
    print(f"runs: {len(rows)}  tasks: {len({r['task_id'] for r in rows})}  modes: {len(modes)}")
    for row in condition_rows:
        print(f"  {row['mode']:<15} runs={row['runs']:>3} errors={row['provider_errors']:>3} submitted={row['submitted']:>3} hidden_pass={row['hidden_pass']:>3} tokens_median={row['median_total_tokens']} elapsed_median={row['median_elapsed_seconds']}")
    print(f'written: {OUT}')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

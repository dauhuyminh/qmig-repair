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
    with EXCLUDE_FILE.open(encoding='utf-8-sig', newline='') as v0:
        return {v1['run_id'].strip() for v1 in csv.DictReader(v0) if v1.get('run_id')}
FIELDS = ['task_id', 'mode', 'run_id', 'excluded', 'status', 'submitted', 'public_pass_at_submission', 'public_pass_at_end', 'hidden_pass', 'success', 'hidden_returncode', 'provider_error', 'error_kind', 'abstained', 'patch_iterations_used', 'api_calls', 'prompt_tokens', 'completion_tokens', 'total_tokens', 'elapsed_seconds', 'model', 'provider', 'temperature', 'candidate_sha256', 'initial_source_sha256']

def token_field(usage, *names) -> str:
    if not isinstance(usage, dict):
        return ''
    for v0 in names:
        v1 = usage.get(v0)
        if isinstance(v1, (int, float)):
            return str(v1)
    return ''

def flatten(report: dict, mode_dir: str, run_dir: Path) -> dict:
    v0 = report.get('token_usage') or {}
    v1 = str(report.get('status', ''))
    if v1 in {'agent_error', 'provider_error', 'error'}:
        v2 = 'provider' if is_provider(error_text(run_dir)) else 'agent'
    else:
        v2 = ''
    return {'task_id': report.get('task_id', ''), 'mode': report.get('mode', mode_dir), 'run_id': report.get('run_id', ''), 'status': v1, 'submitted': report.get('submitted', ''), 'public_pass_at_submission': report.get('public_tests_passed_at_submission', ''), 'public_pass_at_end': report.get('public_tests_passed_at_end', ''), 'hidden_pass': report.get('hidden_tests_passed', ''), 'success': bool(report.get('submitted')) and bool(report.get('hidden_tests_passed')), 'hidden_returncode': report.get('hidden_test_returncode', ''), 'provider_error': v2 == 'provider', 'error_kind': v2, 'abstained': report.get('agent_final_decision', '') == 'abstain', 'patch_iterations_used': report.get('patch_iterations_used', ''), 'api_calls': v0.get('api_calls', ''), 'prompt_tokens': token_field(v0, 'prompt_tokens', 'input_tokens', 'prompt'), 'completion_tokens': token_field(v0, 'completion_tokens', 'output_tokens', 'completion'), 'total_tokens': token_field(v0, 'total_tokens', 'total'), 'elapsed_seconds': report.get('elapsed_seconds', ''), 'model': report.get('model', ''), 'provider': report.get('provider', ''), 'temperature': report.get('temperature', ''), 'candidate_sha256': report.get('candidate_sha256', ''), 'initial_source_sha256': report.get('initial_source_sha256', '')}

def truthy(value) -> bool:
    return value is True or str(value).lower() == 'true'

def median(values):
    v0 = sorted((float(v) for v in values if v not in ('', None)))
    if not v0:
        return ''
    v1 = len(v0) // 2
    return f'{(v0[v1] if len(v0) % 2 else (v0[v1 - 1] + v0[v1]) / 2):.3f}'
EXCLUDED = set()

def main() -> int:
    global EXCLUDED
    EXCLUDED = excluded_ids()
    v0 = []
    for v1 in sorted(RUNS.glob('*/*/*/report.json')):
        v8 = json.loads(v1.read_text(encoding='utf-8'))
        v7 = flatten(v8, v1.parent.parent.name, v1.parent)
        v7['excluded'] = 1 if v1.parent.name in EXCLUDED else 0
        v0.append(v7)
    OUT.mkdir(parents=True, exist_ok=True)
    if not v0:
        print(f'no report.json found under {RUNS}')
        return 1
    with (OUT / 'all_runs.csv').open('w', newline='', encoding='utf-8') as fh:
        v9 = csv.DictWriter(fh, fieldnames=FIELDS)
        v9.writeheader()
        v9.writerows(v0)
    v2 = sorted({v7['mode'] for v7 in v0})
    v3 = []
    for v4 in v2:
        v10 = [v7 for v7 in v0 if v7['mode'] == v4]
        v3.append({'mode': v4, 'runs': len(v10), 'excluded': sum((1 for v7 in v10 if truthy(v7['excluded']))), 'analysed': sum((1 for v7 in v10 if not truthy(v7['excluded']))), 'provider_errors': sum((1 for v7 in v10 if truthy(v7['provider_error']))), 'submitted': sum((1 for v7 in v10 if truthy(v7['submitted']))), 'hidden_pass': sum((1 for v7 in v10 if truthy(v7['hidden_pass']))), 'abstained': sum((1 for v7 in v10 if truthy(v7['abstained']))), 'median_total_tokens': median([v7['total_tokens'] for v7 in v10]), 'median_elapsed_seconds': median([v7['elapsed_seconds'] for v7 in v10])})
    with (OUT / 'condition_summary.csv').open('w', newline='', encoding='utf-8') as fh:
        v9 = csv.DictWriter(fh, fieldnames=list(v3[0].keys()))
        v9.writeheader()
        v9.writerows(v3)
    v5 = []
    for v6 in sorted({v7['task_id'] for v7 in v0}):
        for v4 in v2:
            v10 = [v7 for v7 in v0 if v7['task_id'] == v6 and v7['mode'] == v4]
            if not v10:
                continue
            v5.append({'task_id': v6, 'mode': v4, 'runs': len(v10), 'provider_errors': sum((1 for v7 in v10 if truthy(v7['provider_error']))), 'submitted': sum((1 for v7 in v10 if truthy(v7['submitted']))), 'hidden_pass': sum((1 for v7 in v10 if truthy(v7['hidden_pass'])))})
    with (OUT / 'task_condition_summary.csv').open('w', newline='', encoding='utf-8') as fh:
        v9 = csv.DictWriter(fh, fieldnames=list(v5[0].keys()))
        v9.writeheader()
        v9.writerows(v5)
    print(f"runs: {len(v0)}  tasks: {len({r['task_id'] for r in v0})}  modes: {len(v2)}")
    for v7 in v3:
        print(f"  {v7['mode']:<15} runs={v7['runs']:>3} errors={v7['provider_errors']:>3} submitted={v7['submitted']:>3} hidden_pass={v7['hidden_pass']:>3} tokens_median={v7['median_total_tokens']} elapsed_median={v7['median_elapsed_seconds']}")
    print(f'written: {OUT}')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

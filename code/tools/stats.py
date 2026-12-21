import argparse
import csv
import sys
import json
import math
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import ANALYSIS_ROOT
DEFAULT_INPUT = ANALYSIS_ROOT / 'all_runs.csv'
OUT_DIR = ANALYSIS_ROOT
Z = 1.959963984540054

def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return Path(path).name

def wilson(k: int, n: int, z: float=Z):
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n
    v0 = 1 + z * z / n
    v1 = (p + z * z / (2 * n)) / v0
    v2 = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / v0
    return (max(0.0, v1 - v2), min(1.0, v1 + v2))

def newcombe(k1: int, n1: int, k2: int, n2: int):
    p1 = k1 / n1 if n1 else float('nan')
    p2 = k2 / n2 if n2 else float('nan')
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    v0 = p1 - p2
    v1 = v0 - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    v2 = v0 + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return (v0, v1, v2)

def _log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)

def fisher_exact(a: int, b: int, c: int, d: int) -> float:
    n = a + b + c + d
    v2, v3 = (a + b, a + c)

    def prob(x):
        return math.exp(_log_comb(v2, x) + _log_comb(n - v2, v3 - x) - _log_comb(n, v3))
    v0 = prob(a)
    v1 = 0.0
    for x in range(max(0, v3 - (n - v2)), min(v2, v3) + 1):
        p = prob(x)
        if p <= v0 * (1 + 1e-09):
            v1 += p
    return min(1.0, v1)

def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return float('nan')
    v0 = sum((math.comb(n, i) for i in range(0, min(k, n - k) + 1))) / 2 ** n
    return min(1.0, 2 * v0)

def rankdata(values):
    v0 = sorted(range(len(values)), key=lambda i: values[i])
    v1 = [0.0] * len(values)
    i = 0
    while i < len(v0):
        j = i
        while j + 1 < len(v0) and values[v0[j + 1]] == values[v0[i]]:
            j += 1
        v2 = (i + j) / 2 + 1
        for k in range(i, j + 1):
            v1[v0[k]] = v2
        i = j + 1
    return v1

def wilcoxon_signed_rank(diffs):
    v0 = [d for d in diffs if d != 0]
    n = len(v0)
    if n == 0:
        return (float('nan'), float('nan'))
    v1 = rankdata([abs(d) for d in v0])
    v2 = sum((r for r, d in zip(v1, v0) if d > 0))
    v3 = n * (n + 1) / 4
    v4 = defaultdict(int)
    for v5 in [abs(d) for d in v0]:
        v4[v5] += 1
    v6 = sum((t ** 3 - t for t in v4.values()))
    v7 = n * (n + 1) * (2 * n + 1) / 24 - v6 / 48
    if v7 <= 0:
        return (v2, float('nan'))
    z = (v2 - v3 - 0.5 * (1 if v2 > v3 else -1)) / math.sqrt(v7)
    p = math.erfc(abs(z) / math.sqrt(2))
    return (v2, p)

def hodges_lehmann(diffs):
    v0 = sorted(diffs)
    n = len(v0)
    if n == 0:
        return (float('nan'), float('nan'), float('nan'))
    v1 = sorted(((v0[i] + v0[j]) / 2 for i in range(n) for j in range(i, n)))
    v2 = median(v1)
    m = len(v1)
    v3 = m / 2 - Z * math.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    k = max(1, int(math.floor(v3)))
    return (v2, v1[k - 1], v1[m - k])

def median(values):
    v0 = sorted(values)
    if not v0:
        return float('nan')
    v1 = len(v0) // 2
    return v0[v1] if len(v0) % 2 else (v0[v1 - 1] + v0[v1]) / 2

def truthy(value) -> bool:
    return value is True or str(value).strip().lower() in {'true', '1'}

def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def drop_excluded(rows: list) -> list:
    if not rows:
        return rows
    if 'excluded' not in rows[0]:
        return rows
    return [v0 for v0 in rows if str(v0.get('excluded', '0')).strip() not in {'1', 'true', 'True'}]

def load(path: Path):
    v0 = []
    with path.open(encoding='utf-8-sig') as fh:
        for v1 in csv.DictReader(fh):
            v2 = v1.get('hidden_pass', v1.get('hidden_tests_passed', ''))
            v3 = v1.get('submitted', '')
            v4 = v1.get('status', '')
            v0.append({'task_id': v1.get('task_id', ''), 'mode': v1.get('mode', ''), 'run_id': v1.get('run_id', ''), 'excluded': str(v1.get('excluded', '0')).strip(), 'status': v4, 'submitted': truthy(v3), 'hidden_pass': truthy(v2), 'success': truthy(v1.get('success', v2)), 'provider_error': (v1.get('error_kind') or '').strip() == 'provider' or (not (v1.get('error_kind') or '').strip() and v4 in {'agent_error', 'provider_error', 'error'}), 'tokens': None if not as_float(v1.get('api_calls', '1') or 1) else as_float(v1.get('total_tokens', '')), 'elapsed': None if not as_float(v1.get('api_calls', '1') or 1) else as_float(v1.get('elapsed_seconds', ''))})
    return v0

def fmt(value, digits=3):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return 'n/a'
    return f'{value:.{digits}f}'

def main() -> int:
    for v0 in (sys.stdout, sys.stderr):
        try:
            v0.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass
    v1 = argparse.ArgumentParser()
    v1.add_argument('--input', type=Path, default=DEFAULT_INPUT)
    v2 = v1.parse_args()
    if not v2.input.exists():
        print(f'missing input: {v2.input}')
        return 1
    v3 = drop_excluded(load(v2.input))
    v4 = [m for m in ['one-shot', 'test-guided', 'evidence-gated'] if any((r['mode'] == m for r in v3))]
    if not v4:
        v4 = sorted({r['mode'] for r in v3})
    v5 = {v10: [r for r in v3 if r['mode'] == v10] for v10 in v4}
    v6 = {v10: [r for r in v5[v10] if not r['provider_error']] for v10 in v4}
    v7 = len(v3) - sum((len(v) for v in v6.values()))
    v8 = {'input': str(v2.input), 'total_runs': len(v3), 'analysed_runs': len(v3) - v7, 'provider_errors_dropped': v7, 'conditions': {}}
    v9 = ['# Statistical summary', '', f'Input: `{rel(v2.input)}` — {len(v3)} runs, {len(v3) - v7} analysed, {v7} provider errors dropped.', '']
    v9 += ['## 1. Per-condition outcomes', '']
    v9 += ['| condition | runs | provider errors | submitted | success | success rate (Wilson 95% CI) |', '| --- | --- | --- | --- | --- | --- |']
    for v10 in v4:
        v18 = v6[v10]
        n = len(v18)
        v19 = len(v5[v10]) - n
        v20 = sum((1 for r in v18 if r['submitted']))
        v21 = sum((1 for r in v18 if r['success']))
        lo, hi = wilson(v21, n)
        v8['conditions'][v10] = {'runs': n, 'provider_errors': v19, 'submitted': v20, 'hidden_pass': v21, 'rate': v21 / n if n else None, 'wilson_low': lo, 'wilson_high': hi}
        v9.append(f"| {v10} | {n} | {v19} | {v20} | {v21} | {fmt(v21 / n if n else float('nan'))} [{fmt(lo)}, {fmt(hi)}] |")
    v9 += ['', '## 1b. Precision of the acceptance decision', '']
    v9 += ['| condition | submitted | success | precision | correct but withheld |', '| --- | --- | --- | --- | --- |']
    v8['precision'] = {}
    for v10 in v4:
        v18 = v6[v10]
        v20 = sum((1 for r in v18 if r['submitted']))
        v22 = sum((1 for r in v18 if r['success']))
        v23 = sum((1 for r in v18 if r['hidden_pass'] and (not r['submitted'])))
        v24 = v22 / v20 if v20 else None
        v8['precision'][v10] = {'submitted': v20, 'success': v22, 'precision': v24, 'correct_but_withheld': v23}
        v9.append(f'| {v10} | {v20} | {v22} | {fmt(v24)} | {v23} |')
    v9 += ['', 'Precision is the share of submitted patches that survive the hidden semantic test. A correct candidate that was never submitted is not a success of the condition; it is the cost of the gate.', '']
    v9 += ['', '## 2. Unpaired differences (evidence-gated as reference)', '']
    v9 += ['| comparison | risk difference | Newcombe 95% CI | Fisher exact p |', '| --- | --- | --- | --- |']
    v8['differences'] = {}
    v11 = 'evidence-gated' if 'evidence-gated' in v4 else v4[0]
    v12 = v6[v11]
    v13 = sum((1 for r in v12 if r['success']))
    for v10 in v4:
        if v10 == v11:
            continue
        v18 = v6[v10]
        v21 = sum((1 for r in v18 if r['success']))
        v34, lo, hi = newcombe(v13, len(v12), v21, len(v18))
        p = fisher_exact(v13, len(v12) - v13, v21, len(v18) - v21)
        v8['differences'][f'{v11}_vs_{v10}'] = {'risk_difference': v34, 'newcombe_low': lo, 'newcombe_high': hi, 'fisher_p': p}
        v9.append(f'| {v11} − {v10} | {fmt(v34)} | [{fmt(lo)}, {fmt(hi)}] | {fmt(p, 4)} |')
    v9 += ['', '## 3. Paired task-level comparison', '']
    v9 += ['Per-task success counts are paired across conditions because every task is run under every condition.', '', '| comparison | task-level differences | Wilcoxon W+ | p | sign test p |', '| --- | --- | --- | --- | --- |']
    v14 = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for v15 in v3:
        v25 = v14[v15['task_id']][v15['mode']]
        v25[1] += 1
        v25[0] += 1 if v15['success'] else 0
    v8['paired'] = {}
    for v10 in v4:
        if v10 == v11:
            continue
        v26 = []
        for v35, v36 in v14.items():
            if v11 in v36 and v10 in v36:
                a, v41 = v36[v11]
                b, v42 = v36[v10]
                if v41 and v42:
                    v26.append(a / v41 - b / v42)
        v37, v38 = wilcoxon_signed_rank(v26)
        v27 = sum((1 for d in v26 if d > 0))
        v28 = sum((1 for d in v26 if d < 0))
        v29 = binom_two_sided(min(v27, v28), v27 + v28)
        v8['paired'][f'{v11}_vs_{v10}'] = {'tasks': len(v26), 'positive': v27, 'negative': v28, 'wilcoxon_w_plus': v37, 'wilcoxon_p': v38, 'sign_test_p': v29}
        v9.append(f'| {v11} − {v10} | {len(v26)} | {fmt(v37, 1)} | {fmt(v38, 4)} | {fmt(v29, 4)} |')
    v9 += ['', '## 4. Resource use (Hodges-Lehmann shift, evidence-gated as reference)', '']
    v9 += ['| comparison | metric | HL shift | 95% CI | median (ref) | median (other) |', '| --- | --- | --- | --- | --- | --- |']
    v8['resources'] = {}
    for v16 in ['tokens', 'elapsed']:
        v30 = [r[v16] for r in v12 if r[v16] is not None]
        for v10 in v4:
            if v10 == v11:
                continue
            v39 = [r[v16] for r in v6[v10] if r[v16] is not None]
            if not v30 or not v39:
                continue
            v26 = [a - b for a in v30 for b in v39]
            v40, lo, hi = hodges_lehmann(v26)
            v8['resources'][f'{v11}_vs_{v10}_{v16}'] = {'hodges_lehmann': v40, 'ci_low': lo, 'ci_high': hi, 'median_reference': median(v30), 'median_other': median(v39)}
            v9.append(f'| {v11} − {v10} | {v16} | {fmt(v40, 1)} | [{fmt(lo, 1)}, {fmt(hi, 1)}] | {fmt(median(v30), 1)} | {fmt(median(v39), 1)} |')
    v17 = {v10: sum((1 for r in v6[v10] if r['tokens'] is None)) for v10 in v4}
    v8['resource_runs_without_api_calls'] = v17
    v9 += ['', 'Runs that recorded no API call are excluded from the resource statistics: ' + ', '.join((f'{v10} {v43}' for v10, v43 in v17.items())) + '.', '']
    v9 += ['', '## 5. Attrition', '']
    v9 += ['| condition | recorded | provider failures | agent-side failures | analysed |', '| --- | --- | --- | --- | --- |']
    for v10 in v4:
        v31 = len(v5[v10])
        v32 = v31 - len(v6[v10])
        v33 = sum((1 for r in v6[v10] if r['status'] in {'agent_error', 'provider_error', 'error'}))
        v9.append(f'| {v10} | {v31} | {v32} | {v33} | {len(v6[v10])} |')
    v9 += ['', 'The design target is 14 tasks x 5 repetitions = 70 runs per condition. `recorded` is what exists on disk; `analysed` is `recorded` minus provider failures. Agent-side failures stay inside `analysed` because they are outcomes of the condition, not missing data (see `analysis/attrition.md`).']
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / 'stats.json').write_text(json.dumps(v8, indent=2), encoding='utf-8')
    (OUT_DIR / 'stats.md').write_text('\n'.join(v9) + '\n', encoding='utf-8')
    print('\n'.join(v9))
    print(f"\nwritten: {OUT_DIR / 'stats.md'} and stats.json")
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

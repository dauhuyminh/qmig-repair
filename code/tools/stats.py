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
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))

def newcombe(k1: int, n1: int, k2: int, n2: int):
    p1 = k1 / n1 if n1 else float('nan')
    p2 = k2 / n2 if n2 else float('nan')
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    diff = p1 - p2
    lower = diff - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    upper = diff + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return (diff, lower, upper)

def _log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)

def fisher_exact(a: int, b: int, c: int, d: int) -> float:
    n = a + b + c + d
    row1, col1 = (a + b, a + c)

    def prob(x):
        return math.exp(_log_comb(row1, x) + _log_comb(n - row1, col1 - x) - _log_comb(n, col1))
    observed = prob(a)
    total = 0.0
    for x in range(max(0, col1 - (n - row1)), min(row1, col1) + 1):
        p = prob(x)
        if p <= observed * (1 + 1e-09):
            total += p
    return min(1.0, total)

def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return float('nan')
    tail = sum((math.comb(n, i) for i in range(0, min(k, n - k) + 1))) / 2 ** n
    return min(1.0, 2 * tail)

def rankdata(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        average = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = average
        i = j + 1
    return ranks

def wilcoxon_signed_rank(diffs):
    nonzero = [d for d in diffs if d != 0]
    n = len(nonzero)
    if n == 0:
        return (float('nan'), float('nan'))
    ranks = rankdata([abs(d) for d in nonzero])
    w_plus = sum((r for r, d in zip(ranks, nonzero) if d > 0))
    mean = n * (n + 1) / 4
    counts = defaultdict(int)
    for value in [abs(d) for d in nonzero]:
        counts[value] += 1
    tie_term = sum((t ** 3 - t for t in counts.values()))
    var = n * (n + 1) * (2 * n + 1) / 24 - tie_term / 48
    if var <= 0:
        return (w_plus, float('nan'))
    z = (w_plus - mean - 0.5 * (1 if w_plus > mean else -1)) / math.sqrt(var)
    p = math.erfc(abs(z) / math.sqrt(2))
    return (w_plus, p)

def hodges_lehmann(diffs):
    values = sorted(diffs)
    n = len(values)
    if n == 0:
        return (float('nan'), float('nan'), float('nan'))
    walsh = sorted(((values[i] + values[j]) / 2 for i in range(n) for j in range(i, n)))
    estimate = median(walsh)
    m = len(walsh)
    rank = m / 2 - Z * math.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    k = max(1, int(math.floor(rank)))
    return (estimate, walsh[k - 1], walsh[m - k])

def median(values):
    clean = sorted(values)
    if not clean:
        return float('nan')
    mid = len(clean) // 2
    return clean[mid] if len(clean) % 2 else (clean[mid - 1] + clean[mid]) / 2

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
    return [row for row in rows if str(row.get('excluded', '0')).strip() not in {'1', 'true', 'True'}]

def load(path: Path):
    rows = []
    with path.open(encoding='utf-8-sig') as fh:
        for raw in csv.DictReader(fh):
            hidden = raw.get('hidden_pass', raw.get('hidden_tests_passed', ''))
            submitted = raw.get('submitted', '')
            status = raw.get('status', '')
            rows.append({'task_id': raw.get('task_id', ''), 'mode': raw.get('mode', ''), 'run_id': raw.get('run_id', ''), 'excluded': str(raw.get('excluded', '0')).strip(), 'status': status, 'submitted': truthy(submitted), 'hidden_pass': truthy(hidden), 'success': truthy(raw.get('success', hidden)), 'provider_error': (raw.get('error_kind') or '').strip() == 'provider' or (not (raw.get('error_kind') or '').strip() and status in {'agent_error', 'provider_error', 'error'}), 'tokens': None if not as_float(raw.get('api_calls', '1') or 1) else as_float(raw.get('total_tokens', '')), 'elapsed': None if not as_float(raw.get('api_calls', '1') or 1) else as_float(raw.get('elapsed_seconds', ''))})
    return rows

def fmt(value, digits=3):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return 'n/a'
    return f'{value:.{digits}f}'

def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    if not args.input.exists():
        print(f'missing input: {args.input}')
        return 1
    rows = drop_excluded(load(args.input))
    modes = [m for m in ['one-shot', 'test-guided', 'evidence-gated'] if any((r['mode'] == m for r in rows))]
    if not modes:
        modes = sorted({r['mode'] for r in rows})
    by_mode_all = {mode: [r for r in rows if r['mode'] == mode] for mode in modes}
    by_mode = {mode: [r for r in by_mode_all[mode] if not r['provider_error']] for mode in modes}
    dropped = len(rows) - sum((len(v) for v in by_mode.values()))
    report = {'input': str(args.input), 'total_runs': len(rows), 'analysed_runs': len(rows) - dropped, 'provider_errors_dropped': dropped, 'conditions': {}}
    lines = ['# Statistical summary', '', f'Input: `{rel(args.input)}` — {len(rows)} runs, {len(rows) - dropped} analysed, {dropped} provider errors dropped.', '']
    lines += ['## 1. Per-condition outcomes', '']
    lines += ['| condition | runs | provider errors | submitted | success | success rate (Wilson 95% CI) |', '| --- | --- | --- | --- | --- | --- |']
    for mode in modes:
        subset = by_mode[mode]
        n = len(subset)
        errors = len(by_mode_all[mode]) - n
        submitted = sum((1 for r in subset if r['submitted']))
        passed = sum((1 for r in subset if r['success']))
        lo, hi = wilson(passed, n)
        report['conditions'][mode] = {'runs': n, 'provider_errors': errors, 'submitted': submitted, 'hidden_pass': passed, 'rate': passed / n if n else None, 'wilson_low': lo, 'wilson_high': hi}
        lines.append(f"| {mode} | {n} | {errors} | {submitted} | {passed} | {fmt(passed / n if n else float('nan'))} [{fmt(lo)}, {fmt(hi)}] |")
    lines += ['', '## 1b. Precision of the acceptance decision', '']
    lines += ['| condition | submitted | success | precision | correct but withheld |', '| --- | --- | --- | --- | --- |']
    report['precision'] = {}
    for mode in modes:
        subset = by_mode[mode]
        submitted = sum((1 for r in subset if r['submitted']))
        success = sum((1 for r in subset if r['success']))
        withheld = sum((1 for r in subset if r['hidden_pass'] and (not r['submitted'])))
        precision = success / submitted if submitted else None
        report['precision'][mode] = {'submitted': submitted, 'success': success, 'precision': precision, 'correct_but_withheld': withheld}
        lines.append(f'| {mode} | {submitted} | {success} | {fmt(precision)} | {withheld} |')
    lines += ['', 'Precision is the share of submitted patches that survive the hidden semantic test. A correct candidate that was never submitted is not a success of the condition; it is the cost of the gate.', '']
    lines += ['', '## 2. Unpaired differences (evidence-gated as reference)', '']
    lines += ['| comparison | risk difference | Newcombe 95% CI | Fisher exact p |', '| --- | --- | --- | --- |']
    report['differences'] = {}
    reference = 'evidence-gated' if 'evidence-gated' in modes else modes[0]
    ref_rows = by_mode[reference]
    ref_pass = sum((1 for r in ref_rows if r['success']))
    for mode in modes:
        if mode == reference:
            continue
        subset = by_mode[mode]
        passed = sum((1 for r in subset if r['success']))
        diff, lo, hi = newcombe(ref_pass, len(ref_rows), passed, len(subset))
        p = fisher_exact(ref_pass, len(ref_rows) - ref_pass, passed, len(subset) - passed)
        report['differences'][f'{reference}_vs_{mode}'] = {'risk_difference': diff, 'newcombe_low': lo, 'newcombe_high': hi, 'fisher_p': p}
        lines.append(f'| {reference} − {mode} | {fmt(diff)} | [{fmt(lo)}, {fmt(hi)}] | {fmt(p, 4)} |')
    lines += ['', '## 3. Paired task-level comparison', '']
    lines += ['Per-task success counts are paired across conditions because every task is run under every condition.', '', '| comparison | task-level differences | Wilcoxon W+ | p | sign test p |', '| --- | --- | --- | --- | --- |']
    per_task = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for row in rows:
        bucket = per_task[row['task_id']][row['mode']]
        bucket[1] += 1
        bucket[0] += 1 if row['success'] else 0
    report['paired'] = {}
    for mode in modes:
        if mode == reference:
            continue
        diffs = []
        for task_id, modes_map in per_task.items():
            if reference in modes_map and mode in modes_map:
                a, n_a = modes_map[reference]
                b, n_b = modes_map[mode]
                if n_a and n_b:
                    diffs.append(a / n_a - b / n_b)
        w_plus, p_wilcoxon = wilcoxon_signed_rank(diffs)
        positives = sum((1 for d in diffs if d > 0))
        negatives = sum((1 for d in diffs if d < 0))
        p_sign = binom_two_sided(min(positives, negatives), positives + negatives)
        report['paired'][f'{reference}_vs_{mode}'] = {'tasks': len(diffs), 'positive': positives, 'negative': negatives, 'wilcoxon_w_plus': w_plus, 'wilcoxon_p': p_wilcoxon, 'sign_test_p': p_sign}
        lines.append(f'| {reference} − {mode} | {len(diffs)} | {fmt(w_plus, 1)} | {fmt(p_wilcoxon, 4)} | {fmt(p_sign, 4)} |')
    lines += ['', '## 4. Resource use (Hodges-Lehmann shift, evidence-gated as reference)', '']
    lines += ['| comparison | metric | HL shift | 95% CI | median (ref) | median (other) |', '| --- | --- | --- | --- | --- | --- |']
    report['resources'] = {}
    for metric in ['tokens', 'elapsed']:
        ref_values = [r[metric] for r in ref_rows if r[metric] is not None]
        for mode in modes:
            if mode == reference:
                continue
            other_values = [r[metric] for r in by_mode[mode] if r[metric] is not None]
            if not ref_values or not other_values:
                continue
            diffs = [a - b for a in ref_values for b in other_values]
            estimate, lo, hi = hodges_lehmann(diffs)
            report['resources'][f'{reference}_vs_{mode}_{metric}'] = {'hodges_lehmann': estimate, 'ci_low': lo, 'ci_high': hi, 'median_reference': median(ref_values), 'median_other': median(other_values)}
            lines.append(f'| {reference} − {mode} | {metric} | {fmt(estimate, 1)} | [{fmt(lo, 1)}, {fmt(hi, 1)}] | {fmt(median(ref_values), 1)} | {fmt(median(other_values), 1)} |')
    no_call = {mode: sum((1 for r in by_mode[mode] if r['tokens'] is None)) for mode in modes}
    report['resource_runs_without_api_calls'] = no_call
    lines += ['', 'Runs that recorded no API call are excluded from the resource statistics: ' + ', '.join((f'{mode} {count}' for mode, count in no_call.items())) + '.', '']
    lines += ['', '## 5. Attrition', '']
    lines += ['| condition | recorded | provider failures | agent-side failures | analysed |', '| --- | --- | --- | --- | --- |']
    for mode in modes:
        planned = len(by_mode_all[mode])
        provider = planned - len(by_mode[mode])
        agent_side = sum((1 for r in by_mode[mode] if r['status'] in {'agent_error', 'provider_error', 'error'}))
        lines.append(f'| {mode} | {planned} | {provider} | {agent_side} | {len(by_mode[mode])} |')
    lines += ['', 'The design target is 14 tasks x 5 repetitions = 70 runs per condition. `recorded` is what exists on disk; `analysed` is `recorded` minus provider failures. Agent-side failures stay inside `analysed` because they are outcomes of the condition, not missing data (see `analysis/attrition.md`).']
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / 'stats.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (OUT_DIR / 'stats.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))
    print(f"\nwritten: {OUT_DIR / 'stats.md'} and stats.json")
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

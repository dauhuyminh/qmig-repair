import argparse
import json
import os
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import RUNS_ROOT
PROVIDER_MARKERS = ('http 429', 'http 500', 'http 502', 'http 503', 'http 504', 'could not reach llm provider', 'llm transport failed', 'provider request failed after retries', 'unreachable', 'timed out', 'connection reset', 'remote end closed')

def error_text(run_dir: Path) -> str:
    events = run_dir / 'events.jsonl'
    if not events.exists():
        return ''
    for line in events.read_text(encoding='utf-8', errors='replace').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get('event') == 'agent_error':
            return str(record.get('error') or '')
    return ''

def is_provider(text: str) -> bool:
    lowered = text.lower()
    return any((marker in lowered for marker in PROVIDER_MARKERS))

def run_dirs(root: Path):
    for report in sorted(root.glob('*/*/*/report.json')):
        yield report.parent

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--runs', default=str(RUNS_ROOT))
    parser.add_argument('--superseded', default='', help='also scan this quarantine directory')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    roots = [Path(args.runs)]
    if args.superseded:
        roots.append(Path(args.superseded))
    buckets = {'provider': [], 'agent': [], 'other': []}
    for root in roots:
        for run_dir in run_dirs(root):
            report = json.loads((run_dir / 'report.json').read_text(encoding='utf-8'))
            status = str(report.get('status', ''))
            if status not in {'agent_error', 'provider_error', 'error'}:
                continue
            text = error_text(run_dir)
            kind = 'provider' if is_provider(text) else 'agent'
            buckets[kind].append({'root': root.name, 'task': run_dir.parent.parent.name, 'mode': run_dir.parent.name, 'run_id': run_dir.name, 'error': text[:160]})
    if args.json:
        print(json.dumps(buckets, indent=2, ensure_ascii=False))
        return 0
    for kind in ('provider', 'agent'):
        rows = buckets[kind]
        print(f'\n{kind}: {len(rows)}')
        for row in rows:
            print(f"  {row['root']}/{row['task']}/{row['mode']}/{row['run_id'][:15]}  {row['error']}")
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

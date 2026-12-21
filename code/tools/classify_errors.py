import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import RUNS_ROOT
PROVIDER_MARKERS = ('http 429', 'http 500', 'http 502', 'http 503', 'http 504', 'could not reach llm provider', 'llm transport failed', 'provider request failed after retries', 'unreachable', 'timed out', 'connection reset', 'remote end closed')

def error_text(run_dir: Path) -> str:
    v0 = run_dir / 'events.jsonl'
    if not v0.exists():
        return ''
    for v1 in v0.read_text(encoding='utf-8', errors='replace').splitlines():
        v1 = v1.strip()
        if not v1:
            continue
        try:
            v2 = json.loads(v1)
        except json.JSONDecodeError:
            continue
        if v2.get('event') == 'agent_error':
            return str(v2.get('error') or '')
    return ''

def is_provider(text: str) -> bool:
    v0 = text.lower()
    return any((v1 in v0 for v1 in PROVIDER_MARKERS))

def run_dirs(root: Path):
    for v0 in sorted(root.glob('*/*/*/report.json')):
        yield v0.parent

def main() -> int:
    v0 = argparse.ArgumentParser()
    v0.add_argument('--runs', default=str(RUNS_ROOT))
    v0.add_argument('--superseded', default='', help='also scan this quarantine directory')
    v0.add_argument('--json', action='store_true')
    v1 = v0.parse_args()
    v2 = [Path(v1.runs)]
    if v1.superseded:
        v2.append(Path(v1.superseded))
    v3 = {'provider': [], 'agent': [], 'other': []}
    for v4 in v2:
        for v6 in run_dirs(v4):
            v9 = json.loads((v6 / 'report.json').read_text(encoding='utf-8'))
            v10 = str(v9.get('status', ''))
            if v10 not in {'agent_error', 'provider_error', 'error'}:
                continue
            v11 = error_text(v6)
            v5 = 'provider' if is_provider(v11) else 'agent'
            v3[v5].append({'root': v4.name, 'task': v6.parent.parent.name, 'mode': v6.parent.name, 'run_id': v6.name, 'error': v11[:160]})
    if v1.json:
        print(json.dumps(v3, indent=2, ensure_ascii=False))
        return 0
    for v5 in ('provider', 'agent'):
        v7 = v3[v5]
        print(f'\n{v5}: {len(v7)}')
        for v8 in v7:
            print(f"  {v8['root']}/{v8['task']}/{v8['mode']}/{v8['run_id'][:15]}  {v8['error']}")
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

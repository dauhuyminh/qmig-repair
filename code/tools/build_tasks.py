import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import AUDIT_ROOT, BENCH_ROOT, HIDDEN_ROOT, TASKS_ROOT, python_for
from task_specs import SPECS
from task_text import OBJECTIVES, TITLES
BENCH = BENCH_ROOT / 'benchmarks' / 'controlled'
OUT_ROOT = TASKS_ROOT
TMP_ROOT = OUT_ROOT.parent / '.tmp'
HIDDEN = HIDDEN_ROOT
AUDIT = AUDIT_ROOT / 'task_build.csv'
README = '# {title}\n\nA small Python module built on {ecosystem}. On the pinned version in\n`requirements.txt` the module no longer imports or runs, and the public test\nsuite in `tests/` shows the failure. Restore the module so that `pytest -q`\npasses while keeping what the program computes unchanged.\n\n## Objective\n\n{objective}\n\n## Environment\n\nPython 3.11, {ecosystem} {version} (see `requirements.txt`).\n\nRun the public tests with:\n\n    python -m pytest -q\n\nKeep the repair minimal and confined to `src/program.py`. Do not edit the tests\nto make the task pass.\n'

def read_reference(source_dir: str) -> str:
    return (BENCH / source_dir / 'src' / 'program.py').read_text(encoding='utf-8-sig')

def make_buggy(reference: str, reverse_pairs) -> str:
    v0 = reference
    for v1, v2 in reverse_pairs:
        if v0.count(v1) != 1:
            raise SystemExit(f'snippet not unique in reference: {v1!r}')
        v0 = v0.replace(v1, v2)
    return v0

def make_reference_again(buggy: str, reverse_pairs) -> str:
    v0 = buggy
    for v1, v2 in reverse_pairs:
        if v0.count(v2) != 1:
            raise SystemExit(f'snippet not unique in buggy source: {v2!r}')
        v0 = v0.replace(v2, v1)
    return v0

def pinned_versions(requirements: str) -> dict:
    v0 = {}
    for v1 in requirements.splitlines():
        v1 = v1.split('#')[0].strip()
        if '==' in v1:
            v2, v3 = v1.split('==', 1)
            v0[v2.strip().lower()] = v3.strip()
    return v0

def run_pytest(workdir: Path, python: Path, target: str) -> tuple:
    v0 = dict(os.environ)
    v0['PYTHONPATH'] = str(workdir)
    v0['PYTHONDONTWRITEBYTECODE'] = '1'
    v0['PYTHONIOENCODING'] = 'utf-8'
    v1 = subprocess.run([str(python), '-m', 'pytest', '-q', '-p', 'no:cacheprovider', target], cwd=str(workdir), capture_output=True, text=True, timeout=900, env=v0)
    return (v1.returncode, v1.stdout + v1.stderr)

def stage(tag: str, source: str, public_tests: Path, hidden_tests: Path) -> Path:
    v0 = TMP_ROOT / tag
    if v0.exists():
        shutil.rmtree(v0)
    (v0 / 'src').mkdir(parents=True)
    (v0 / 'src' / '__init__.py').write_text('', encoding='utf-8')
    (v0 / 'src' / 'program.py').write_text(source, encoding='utf-8')
    shutil.copytree(public_tests, v0 / 'tests')
    if hidden_tests and any(hidden_tests.glob('test_*.py')):
        shutil.copytree(hidden_tests, v0 / 'hidden_tests')
    return v0

def evaluate(tag: str, source: str, public_tests: Path, hidden_tests: Path, python: Path) -> dict:
    v0 = stage(tag, source, public_tests, hidden_tests)
    v1, v2 = run_pytest(v0, python, 'tests')
    v3, v4 = ('', '')
    if (v0 / 'hidden_tests').exists():
        v3, v4 = run_pytest(v0, python, 'hidden_tests')
    return {'public_rc': v1, 'public_log': v2, 'hidden_rc': v3, 'hidden_log': v4}

def _wrap(text: str, width: int=76) -> list:
    v1, v2, v3 = (text.split(), [], '')
    for v0 in v1:
        v4 = f'{v3} {v0}'.strip()
        if len(v4) > width and v3:
            v2.append(v3)
            v3 = v0
        else:
            v3 = v4
    if v3:
        v2.append(v3)
    return v2

def build(task_id: str, spec: dict) -> dict:
    v0 = BENCH / spec['source_dir']
    v1 = read_reference(spec['source_dir'])
    v2 = make_buggy(v1, spec['reverse'])
    if make_reference_again(v2, spec['reverse']) != v1:
        raise SystemExit(f'{task_id}: reverse patch is not an involution')
    v3 = OUT_ROOT / task_id
    if v3.exists():
        shutil.rmtree(v3)
    v4 = v3 / 'agent_view'
    (v4 / 'src').mkdir(parents=True)
    (v4 / 'tests').mkdir(parents=True)
    (v3 / 'evaluator' / 'reference' / 'src').mkdir(parents=True)
    (v3 / 'evaluator' / 'hidden_tests').mkdir(parents=True)
    v5 = HIDDEN / task_id
    if v5.exists():
        for v6 in v5.glob('test_*.py'):
            shutil.copyfile(v6, v3 / 'evaluator' / 'hidden_tests' / v6.name)
    (v4 / 'src' / 'program.py').write_text(v2, encoding='utf-8')
    (v4 / 'src' / '__init__.py').write_text('', encoding='utf-8')
    (v3 / 'evaluator' / 'reference' / 'src' / 'program.py').write_text(v1, encoding='utf-8')
    for v6 in (v0 / 'tests').iterdir():
        if v6.is_file():
            shutil.copyfile(v6, v4 / 'tests' / v6.name)
    v7 = (v0 / 'requirements.txt').read_text(encoding='utf-8-sig')
    (v4 / 'requirements.txt').write_text(v7, encoding='utf-8')
    v8 = pinned_versions(v7)
    v9 = v8.get(spec['ecosystem'], '')
    (v4 / 'README.md').write_text(README.format(title=TITLES[task_id], ecosystem=spec['ecosystem'], version=v9, objective=OBJECTIVES[task_id]), encoding='utf-8')
    (v4 / 'task.yaml').write_text("id: {tid}\ntitle: {title}\necosystem: {eco}\ncategory: {cat}\nsource: reconstructed_controlled_task\n\nruntime:\n  python: '3.11'\n  dependencies:\n    - '{eco}=={ver}'\n    - 'pytest==8.3.5'\n\nobjective: >-\n  {objective}\n\npublic_checks:\n  command: 'python -m pytest -q'\n  timeout_seconds: 300\n\nagent_budget:\n  max_iterations: 4\n  max_minutes: 10\n".format(tid=task_id, title=TITLES[task_id], eco=spec['ecosystem'], cat=spec['category'], ver=v9, objective='\n  '.join(_wrap(OBJECTIVES[task_id]))), encoding='utf-8')
    (v3 / 'task_meta.yaml').write_text('id: {tid}\nupstream_reference: {src}\nreconstruction: inverted_gold_patch\nfailure_signal: {sig}\nagent_view: agent_view/\nreference: evaluator/reference/src/program.py\nhidden_tests: evaluator/hidden_tests/\n'.format(tid=task_id, src=spec['source_dir'], sig=spec['signal']), encoding='utf-8')
    v10 = python_for(spec['ecosystem'])
    v11 = v4 / 'tests'
    v12 = v3 / 'evaluator' / 'hidden_tests'
    v13 = evaluate(f'{task_id}__buggy', v2, v11, v12, v10)
    v14 = evaluate(f'{task_id}__ref', v1, v11, v12, v10)
    return {'task_id': task_id, 'ecosystem': spec['ecosystem'], 'category': spec['category'], 'public_on_buggy_rc': v13['public_rc'], 'public_fails_on_buggy': v13['public_rc'] != 0, 'public_on_reference_rc': v14['public_rc'], 'public_passes_on_reference': v14['public_rc'] == 0, 'hidden_present': v14['hidden_rc'] != '', 'hidden_on_buggy_rc': v13['hidden_rc'], 'hidden_on_reference_rc': v14['hidden_rc'], 'hidden_discriminates': v13['hidden_rc'] != 0 and v14['hidden_rc'] == 0 if v14['hidden_rc'] != '' else '', 'error_class_observed': spec['signal'].split(':')[0] in v13['public_log']}

def main() -> int:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    v0 = []
    for v1, v2 in SPECS.items():
        v3 = build(v1, v2)
        v0.append(v3)
        print(f"{v1:<28} public {v3['public_on_buggy_rc']:>2}/{v3['public_on_reference_rc']:>2} hidden {str(v3['hidden_on_buggy_rc']):>3}/{str(v3['hidden_on_reference_rc']):>3} class_seen={v3['error_class_observed']}")
    with AUDIT.open('w', newline='', encoding='utf-8') as fh:
        v4 = csv.DictWriter(fh, fieldnames=list(v0[0].keys()))
        v4.writeheader()
        v4.writerows(v0)
    print(f'\n{len(v0)} tasks built under {OUT_ROOT}')
    print(f'audit: {AUDIT}')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())

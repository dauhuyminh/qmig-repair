from __future__ import annotations
import os
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
PACKAGE_LAYOUT = (REPO / 'tasks').is_dir()
BASE = REPO if PACKAGE_LAYOUT else REPO / 'study'

def _dir(env: str, name: str) -> Path:
    override = os.environ.get(env)
    if override:
        return Path(override)
    return BASE / name
TASKS_ROOT = _dir('QEVOLVE_TASKS', 'tasks')
HIDDEN_ROOT = _dir('QEVOLVE_HIDDEN', 'hidden')
RUNS_ROOT = _dir('QEVOLVE_RUNS', 'runs')
LOG_ROOT = _dir('QEVOLVE_LOGS', 'logs')
AUDIT_ROOT = _dir('QEVOLVE_AUDIT', 'audit')
ANALYSIS_ROOT = _dir('QEVOLVE_ANALYSIS', 'analysis')
BENCH_ROOT = Path(os.environ.get('QEVOLVE_BENCH', REPO / 'bench' / 'qevolve-main'))
PILOT_ROOT = Path(os.environ.get('QEVOLVE_PILOT', REPO / 'QEVOLVE-Repair-Study'))

def _harness() -> Path:
    override = os.environ.get('QEVOLVE_HARNESS')
    if override:
        return Path(override)
    for relative in ('code/agent_runner.py', 'QEVOLVE-Agent-Experiment/agent_runner.py'):
        candidate = REPO / relative
        if candidate.is_file():
            return candidate
    return REPO / 'code' / 'agent_runner.py'
HARNESS = _harness()

def python_for(ecosystem: str) -> Path:
    override = os.environ.get(f'QEVOLVE_PY_{ecosystem.upper()}')
    if override:
        return Path(override)
    for base in (REPO / 'envs', REPO / 'bench' / 'envs'):
        for tail in (('Scripts', 'python.exe'), ('bin', 'python')):
            candidate = base.joinpath(ecosystem, *tail)
            if candidate.exists():
                return candidate
    return REPO / 'envs' / ecosystem / 'Scripts' / 'python.exe'
if __name__ == '__main__':
    print(f'repo        = {REPO}')
    print(f"layout      = {('package' if PACKAGE_LAYOUT else 'authoring')}")
    for name in ('TASKS_ROOT', 'HIDDEN_ROOT', 'RUNS_ROOT', 'LOG_ROOT', 'AUDIT_ROOT', 'ANALYSIS_ROOT', 'BENCH_ROOT', 'PILOT_ROOT', 'HARNESS'):
        print(f'{name:<12}= {globals()[name]}')

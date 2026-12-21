from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from llm_client import LLMClient, LLMClientError
BASE_SYSTEM_PROMPT = 'You are a software repair agent working on a single quantum SDK migration task.\nYou may inspect only the task description, source file, public tests, and test output\nincluded in the prompt. You do not have access to hidden tests or reference solutions.\n\nReturn exactly one JSON object and no markdown fence. Schema:\n{\n  "action": "patch" | "submit" | "abstain",\n  "reason": "brief explanation grounded in visible evidence",\n  "confidence": 0.0,\n  "evidence": ["specific public-test output or source observation"],\n  "files": {"src/program.py": "COMPLETE NEW FILE CONTENT"}\n}\n\nRules:\n1. You may modify only src/program.py. Do not modify tests or dependency files.\n2. For action=patch, files must contain the complete replacement content for src/program.py.\n3. For action=submit or action=abstain, files must be an empty object.\n4. Never claim that hidden tests passed; you cannot see or run them.\n5. Preserve the existing circuit behavior and make the smallest justified repair.\n'

def system_prompt_for_mode(mode: str) -> str:
    if mode == 'evidence-gated':
        return BASE_SYSTEM_PROMPT + '\n6. You explicitly control submission: return submit only when the latest public test run\n   passes completely and the repair is sufficiently supported by visible evidence.\n7. If public tests fail and repair remains plausible, return patch while budget remains.\n   If you cannot make a defensible repair, return abstain.\n8. The runner will block any submit decision unsupported by a fully passing public run.\n'
    if mode == 'test-guided':
        return BASE_SYSTEM_PROMPT + '\n6. This is an iterative test-feedback condition. Your job is to propose a patch on each\n   turn. Do not choose submit or abstain; return action=patch with the complete source.\n7. The runner automatically submits the first candidate that passes public tests. If the\n   patch budget is exhausted without a public pass, it submits the last candidate anyway.\n'
    return BASE_SYSTEM_PROMPT + '\n6. This is a one-shot condition. Return exactly one patch (action=patch); do not choose\n   submit or abstain. The runner evaluates and submits that candidate after this response.\n7. You will not receive baseline pytest output or iterative test feedback in this condition.\n'

def read_text(path: Path) -> str:
    return path.read_text(encoding='utf-8')

def parse_agent_response(text: str) -> dict[str, Any]:
    v0 = text.strip()
    if v0.startswith('```'):
        v0 = re.sub('^```(?:json)?\\s*', '', v0, flags=re.IGNORECASE)
        v0 = re.sub('\\s*```$', '', v0)
    try:
        v6 = json.loads(v0)
    except json.JSONDecodeError as exc:
        raise ValueError(f'Agent response is not valid JSON: {exc}') from exc
    if not isinstance(v6, dict):
        raise ValueError('Agent response must be a JSON object.')
    v1 = v6.get('action')
    if v1 not in {'patch', 'submit', 'abstain'}:
        raise ValueError("Field 'action' must be patch, submit, or abstain.")
    v2 = v6.get('files', {})
    if not isinstance(v2, dict):
        raise ValueError("Field 'files' must be a JSON object.")
    if v1 == 'patch':
        if set(v2) != {'src/program.py'} or not isinstance(v2['src/program.py'], str):
            raise ValueError('A patch must provide the complete string content for src/program.py only.')
    elif v2:
        raise ValueError("For submit/abstain, 'files' must be an empty object.")
    v3 = v6.get('reason', '')
    if not isinstance(v3, str):
        raise ValueError("Field 'reason' must be a string.")
    v4 = v6.get('confidence')
    if isinstance(v4, bool) or not isinstance(v4, (int, float)) or (not 0.0 <= float(v4) <= 1.0):
        raise ValueError("Field 'confidence' must be a number between 0 and 1.")
    v5 = v6.get('evidence')
    if not isinstance(v5, list) or any((not isinstance(v7, str) for v7 in v5)):
        raise ValueError("Field 'evidence' must be a list of strings.")
    return {'action': v1, 'reason': v3, 'confidence': float(v4), 'evidence': v5, 'files': v2}

def run_pytest(workspace: Path, target: str='') -> dict[str, Any]:
    v0 = [sys.executable, '-m', 'pytest', '-q']
    if target:
        v0.append(target)
    v1 = time.time()
    try:
        v2 = subprocess.run(v0, cwd=workspace, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, check=False, env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        v3 = v2.stdout
        v4 = v2.stderr
        return {'command': v0, 'returncode': v2.returncode, 'passed': v2.returncode == 0, 'stdout': v3, 'stderr': v4, 'duration_seconds': round(time.time() - v1, 3)}
    except subprocess.TimeoutExpired as exc:
        v5 = exc.stdout.decode(errors='replace') if isinstance(exc.stdout, bytes) else exc.stdout or ''
        v6 = exc.stderr.decode(errors='replace') if isinstance(exc.stderr, bytes) else exc.stderr or ''
        return {'command': v0, 'returncode': 124, 'passed': False, 'stdout': v5, 'stderr': v6 + '\npytest timed out after 300 seconds.', 'duration_seconds': round(time.time() - v1, 3)}

def test_summary(result: dict[str, Any]) -> str:
    v0 = (result.get('stdout', '') + '\n' + result.get('stderr', '')).strip()
    if not v0:
        v0 = '(No pytest output captured.)'
    return v0[-12000:]

def sha256_file(path: Path) -> str:
    v0 = hashlib.sha256()
    with path.open('rb') as v1:
        for v2 in iter(lambda: v1.read(65536), b''):
            v0.update(v2)
    return v0.hexdigest()

def build_user_prompt(task_root: Path, workspace: Path, previous_result: dict[str, Any], patch_count: int, max_iterations: int, previous_reason: str='', mode: str='evidence-gated', parse_error: str | None=None) -> str:
    v0 = read_text(workspace / 'task.yaml')
    v1 = read_text(workspace / 'README.md')
    v2 = read_text(workspace / 'src' / 'program.py')
    v3 = read_text(workspace / 'tests' / 'test_program.py')
    v4 = ''
    if parse_error:
        v4 = f'YOUR PREVIOUS RESPONSE WAS REJECTED\nThe validator could not use your last response. Its message was:\n\n```text\n{parse_error}\n```\n\nFix the format problem described above and return one JSON object.\n\n'
    return f"""TASK METADATA (agent-visible):\n{v0}\n\nTASK INSTRUCTIONS (agent-visible):\n{v1}\n\nCURRENT SOURCE: src/program.py\n```python\n{v2}\n```\n\nPUBLIC TESTS:\n```python\n{v3}\n```\n\nMOST RECENT PUBLIC TEST EXECUTION:\n{('WITHHELD IN THIS ONE-SHOT CONDITION; DO NOT ASSUME THE BASELINE RESULT.' if mode == 'one-shot' else f"Command: python -m pytest -q\nExit code: {previous_result['returncode']}\nAll public tests passed: {previous_result['passed']}\nOutput:\n```text\n{test_summary(previous_result)}\n```")}\n\nPATCH BUDGET: {patch_count}/{max_iterations} patch attempts used.\nPrevious agent rationale (if any): {previous_reason or '(none)'}\n\n{v4}Decide the next action. Return one JSON object conforming exactly to the system schema.\nDo not reference or assume anything about hidden tests or reference solutions."""

def save_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def read_task_id(task_yaml: str, fallback: str) -> str:
    v0 = re.search('(?m)^id:\\s*[\\"\\\']?([^\\"\\\'\\r\\n#]+)', task_yaml)
    return v0.group(1).strip() if v0 else fallback

def main() -> int:
    v0 = argparse.ArgumentParser(description='Run an evidence-aware repair agent on a reconstructed QEVOLVE task.')
    v0.add_argument('--task-root', type=Path, required=True, help='Path to a task directory containing agent_view/ and evaluator/.')
    v0.add_argument('--mode', choices=['one-shot', 'test-guided', 'evidence-gated'], default='evidence-gated', help='Comparison condition; evidence-gated is the proposed selective policy.')
    v0.add_argument('--provider', choices=['openai-compatible', 'gemini'], default=os.getenv('LLM_PROVIDER', 'openai-compatible'))
    v0.add_argument('--model', default=os.getenv('LLM_MODEL') or os.getenv('GEMINI_MODEL'))
    v0.add_argument('--base-url', default=os.getenv('LLM_BASE_URL'))
    v0.add_argument('--max-iterations', type=int, default=4)
    v0.add_argument('--timeout', type=int, default=120)
    v0.add_argument('--temperature', type=float, default=0.0)
    v0.add_argument('--thinking-level', default=os.getenv('LLM_THINKING_LEVEL'), help='Provider thinking level, recorded for reproducibility. Gemini 4: LOW/MEDIUM/HIGH. Gemma 4: MINIMAL or HIGH only. Omit to use the provider default.')
    v0.add_argument('--runs-dir', type=Path, default=None)
    v0.add_argument('--schema-repair', action='store_true', help="Appendix ablation only. On a rejected response, echo the validator's message into the next attempt instead of re-asking with an identical prompt. Off by default: the main comparison uses the blind re-ask.")
    v1 = v0.parse_args()
    v2 = v1.task_root.resolve()
    v3 = v2 / 'agent_view'
    v4 = v2 / 'evaluator' / 'hidden_tests'
    if not v3.is_dir() or not v4.is_dir():
        v0.error('--task-root must contain agent_view/ and evaluator/hidden_tests/.')
    if not v1.model:
        v0.error('Set --model or LLM_MODEL/GEMINI_MODEL.')
    if v1.max_iterations < 1:
        v0.error('--max-iterations must be at least 1.')
    v5 = read_task_id(read_text(v3 / 'task.yaml'), v2.name)
    v6 = (v1.runs_dir or v2 / 'runs').resolve()
    v6.mkdir(parents=True, exist_ok=True)
    v7 = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:8]
    v8 = v6 / v7
    v9 = v8 / 'agent_view'
    v10 = v8 / 'evaluator' / 'hidden_tests'
    v8.mkdir(parents=True)
    shutil.copytree(v3, v9, ignore=shutil.ignore_patterns('.venv', '__pycache__', '.pytest_cache', '*.pyc'))
    v11 = LLMClient(v1.provider, v1.model, base_url=v1.base_url, timeout=v1.timeout, temperature=v1.temperature, thinking_level=v1.thinking_level)
    v12: list[dict[str, Any]] = []
    v13 = 0
    v14 = ''
    v15 = 0
    v16: str | None = None
    v17 = 0
    v18 = time.time()
    v19 = run_pytest(v9)
    save_json(v8 / 'baseline_public_test.json', v19)
    v12.append({'event': 'baseline_test', **v19})
    v20 = 'iteration_limit'
    v21 = False
    v22 = 'none'
    v23 = None
    v24: list[str] = []
    while True:
        v17 += 1
        v30 = v17
        v31 = build_user_prompt(v2, v9, v19, v13, v1.max_iterations, v14, mode=v1.mode, parse_error=v16 if v1.schema_repair else None)
        v32 = system_prompt_for_mode(v1.mode)
        (v8 / f'turn_{v30:02d}_system_prompt.txt').write_text(v32, encoding='utf-8')
        (v8 / f'turn_{v30:02d}_prompt.txt').write_text(v31, encoding='utf-8')
        try:
            v37 = v11.complete(v32, v31)
            (v8 / f'turn_{v30:02d}_response.txt').write_text(v37.text, encoding='utf-8')
            v38 = parse_agent_response(v37.text)
            v15 = 0
            v16 = None
            v36 = {'event': 'agent_decision', 'turn': v30, 'action': v38['action'], 'reason': v38['reason'], 'confidence': v38['confidence'], 'evidence': v38['evidence'], 'usage': v37.usage}
            v12.append(v36)
            v14 = v38['reason']
        except (LLMClientError, ValueError) as exc:
            v15 += 1
            if isinstance(exc, ValueError):
                v16 = str(exc)
            v12.append({'event': 'agent_error', 'turn': v30, 'error': str(exc)})
            if v15 >= 2:
                v20 = 'agent_error'
                break
            continue
        v33 = v38['action']
        v22 = v33
        v23 = v38['confidence']
        v24 = v38['evidence']
        if v1.mode in {'one-shot', 'test-guided'} and v33 != 'patch':
            v12.append({'event': 'agent_error', 'turn': v30, 'error': f'Mode {v1.mode} requires action=patch; received {v33}.'})
            v20 = 'agent_error'
            break
        if v1.mode == 'one-shot':
            v34 = v9 / 'src' / 'program.py'
            v34.write_text(v38['files']['src/program.py'], encoding='utf-8')
            v13 += 1
            v19 = run_pytest(v9)
            save_json(v8 / 'public_test_after_patch_01.json', v19)
            v12.append({'event': 'patch_test', 'patch_number': v13, **v19})
            v21 = True
            v20 = 'submitted'
            break
        if v1.mode == 'test-guided':
            if v13 >= v1.max_iterations:
                v12.append({'event': 'patch_blocked', 'reason': 'Patch budget exhausted.'})
                v21 = True
                v20 = 'submitted_at_budget_limit'
                break
            v34 = v9 / 'src' / 'program.py'
            v34.write_text(v38['files']['src/program.py'], encoding='utf-8')
            v13 += 1
            v19 = run_pytest(v9)
            save_json(v8 / f'public_test_after_patch_{v13:02d}.json', v19)
            v12.append({'event': 'patch_test', 'patch_number': v13, **v19})
            if v19['passed']:
                v21 = True
                v20 = 'submitted'
                break
            if v13 >= v1.max_iterations:
                v21 = True
                v20 = 'submitted_at_budget_limit'
                break
            continue
        if v33 == 'abstain':
            v20 = 'abstained'
            break
        if v33 == 'submit':
            if v19['passed']:
                v21 = True
                v20 = 'submitted'
                break
            v12.append({'event': 'submission_blocked', 'reason': 'Evidence gate: the latest public pytest run did not pass.'})
            if v13 >= v1.max_iterations:
                v20 = 'submission_blocked_at_budget_limit'
                break
            continue
        if v13 >= v1.max_iterations:
            v12.append({'event': 'patch_blocked', 'reason': 'Patch budget exhausted.'})
            v20 = 'iteration_limit'
            break
        v34 = v9 / 'src' / 'program.py'
        v34.write_text(v38['files']['src/program.py'], encoding='utf-8')
        v13 += 1
        v19 = run_pytest(v9)
        save_json(v8 / f'public_test_after_patch_{v13:02d}.json', v19)
        v12.append({'event': 'patch_test', 'patch_number': v13, **v19})
    v10.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(v4, v10)
    v25 = run_pytest(v9, str(v10))
    save_json(v8 / 'hidden_test_result.json', v25)
    v12.append({'event': 'hidden_evaluation_after_agent_termination', **v25})
    v26 = v9 / 'src' / 'program.py'
    v27 = [v36.get('usage', {}) for v36 in v12 if v36.get('event') == 'agent_decision']

    def sum_usage(*keys: str) -> int:
        return sum((int(v0.get(v1, 0) or 0) for v0 in v27 for v1 in keys if isinstance(v0, dict)))
    v28 = {'api_calls': len(v27), 'prompt_tokens': sum_usage('prompt_tokens', 'promptTokenCount'), 'completion_tokens': sum_usage('completion_tokens', 'candidatesTokenCount'), 'thoughts_tokens': sum_usage('thoughtsTokenCount', 'thoughts_token_count'), 'total_tokens': sum_usage('total_tokens', 'totalTokenCount')}
    v29 = {'run_id': v7, 'task_id': v5, 'provider': v1.provider, 'model': v1.model, 'mode': v1.mode, 'temperature': v1.temperature, 'thinking_level': v1.thinking_level, 'max_patch_iterations': v1.max_iterations, 'patch_iterations_used': v13, 'agent_final_decision': v22, 'agent_final_confidence': v23, 'agent_final_evidence': v24, 'status': v20, 'submitted': v21, 'public_tests_passed_at_submission': bool(v21 and v19['passed']), 'public_tests_passed_at_end': bool(v19['passed']), 'hidden_tests_passed': bool(v25['passed']), 'hidden_test_returncode': v25['returncode'], 'candidate_would_pass_hidden_if_submitted': bool(v25['passed']), 'correct_candidate_abstained': bool(v20 == 'abstained' and v25['passed']), 'correct_candidate_not_submitted': bool(not v21 and v25['passed']), 'candidate_sha256': sha256_file(v26), 'initial_source_sha256': sha256_file(v3 / 'src' / 'program.py'), 'public_test_sha256': sha256_file(v3 / 'tests' / 'test_program.py'), 'task_metadata_sha256': sha256_file(v3 / 'task.yaml'), 'token_usage': v28, 'python_runtime': sys.version.split()[0], 'elapsed_seconds': round(time.time() - v18, 3), 'reconstruction_caveat': 'The failing source is reconstructed, not byte-for-byte recovered from the original benchmark commit.'}
    if v1.schema_repair:
        v29['schema_repair'] = True
    save_json(v8 / 'report.json', v29)
    with (v8 / 'events.jsonl').open('w', encoding='utf-8') as v35:
        for v36 in v12:
            v35.write(json.dumps(v36, ensure_ascii=False) + '\n')
    print(json.dumps({'run_dir': str(v8), 'report': v29}, ensure_ascii=False, indent=2))
    return 0 if v20 in {'submitted', 'abstained'} else 2
if __name__ == '__main__':
    raise SystemExit(main())

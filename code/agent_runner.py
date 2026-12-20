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
    candidate = text.strip()
    if candidate.startswith('```'):
        candidate = re.sub('^```(?:json)?\\s*', '', candidate, flags=re.IGNORECASE)
        candidate = re.sub('\\s*```$', '', candidate)
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise ValueError(f'Agent response is not valid JSON: {exc}') from exc
    if not isinstance(payload, dict):
        raise ValueError('Agent response must be a JSON object.')
    action = payload.get('action')
    if action not in {'patch', 'submit', 'abstain'}:
        raise ValueError("Field 'action' must be patch, submit, or abstain.")
    files = payload.get('files', {})
    if not isinstance(files, dict):
        raise ValueError("Field 'files' must be a JSON object.")
    if action == 'patch':
        if set(files) != {'src/program.py'} or not isinstance(files['src/program.py'], str):
            raise ValueError('A patch must provide the complete string content for src/program.py only.')
    elif files:
        raise ValueError("For submit/abstain, 'files' must be an empty object.")
    reason = payload.get('reason', '')
    if not isinstance(reason, str):
        raise ValueError("Field 'reason' must be a string.")
    confidence = payload.get('confidence')
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or (not 0.0 <= float(confidence) <= 1.0):
        raise ValueError("Field 'confidence' must be a number between 0 and 1.")
    evidence = payload.get('evidence')
    if not isinstance(evidence, list) or any((not isinstance(item, str) for item in evidence)):
        raise ValueError("Field 'evidence' must be a list of strings.")
    return {'action': action, 'reason': reason, 'confidence': float(confidence), 'evidence': evidence, 'files': files}

def run_pytest(workspace: Path, target: str='') -> dict[str, Any]:
    command = [sys.executable, '-m', 'pytest', '-q']
    if target:
        command.append(target)
    started = time.time()
    try:
        completed = subprocess.run(command, cwd=workspace, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, check=False, env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        stdout = completed.stdout
        stderr = completed.stderr
        return {'command': command, 'returncode': completed.returncode, 'passed': completed.returncode == 0, 'stdout': stdout, 'stderr': stderr, 'duration_seconds': round(time.time() - started, 3)}
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode(errors='replace') if isinstance(exc.stdout, bytes) else exc.stdout or ''
        err = exc.stderr.decode(errors='replace') if isinstance(exc.stderr, bytes) else exc.stderr or ''
        return {'command': command, 'returncode': 124, 'passed': False, 'stdout': out, 'stderr': err + '\npytest timed out after 300 seconds.', 'duration_seconds': round(time.time() - started, 3)}

def test_summary(result: dict[str, Any]) -> str:
    summary = (result.get('stdout', '') + '\n' + result.get('stderr', '')).strip()
    if not summary:
        summary = '(No pytest output captured.)'
    return summary[-12000:]

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()

def build_user_prompt(task_root: Path, workspace: Path, previous_result: dict[str, Any], patch_count: int, max_iterations: int, previous_reason: str='', mode: str='evidence-gated', parse_error: str | None=None) -> str:
    task_yaml = read_text(workspace / 'task.yaml')
    task_readme = read_text(workspace / 'README.md')
    source = read_text(workspace / 'src' / 'program.py')
    public_tests = read_text(workspace / 'tests' / 'test_program.py')
    rejected_block = ''
    if parse_error:
        rejected_block = f'YOUR PREVIOUS RESPONSE WAS REJECTED\nThe validator could not use your last response. Its message was:\n\n```text\n{parse_error}\n```\n\nFix the format problem described above and return one JSON object.\n\n'
    return f"""TASK METADATA (agent-visible):\n{task_yaml}\n\nTASK INSTRUCTIONS (agent-visible):\n{task_readme}\n\nCURRENT SOURCE: src/program.py\n```python\n{source}\n```\n\nPUBLIC TESTS:\n```python\n{public_tests}\n```\n\nMOST RECENT PUBLIC TEST EXECUTION:\n{('WITHHELD IN THIS ONE-SHOT CONDITION; DO NOT ASSUME THE BASELINE RESULT.' if mode == 'one-shot' else f"Command: python -m pytest -q\nExit code: {previous_result['returncode']}\nAll public tests passed: {previous_result['passed']}\nOutput:\n```text\n{test_summary(previous_result)}\n```")}\n\nPATCH BUDGET: {patch_count}/{max_iterations} patch attempts used.\nPrevious agent rationale (if any): {previous_reason or '(none)'}\n\n{rejected_block}Decide the next action. Return one JSON object conforming exactly to the system schema.\nDo not reference or assume anything about hidden tests or reference solutions."""

def save_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def read_task_id(task_yaml: str, fallback: str) -> str:
    match = re.search('(?m)^id:\\s*[\\"\\\']?([^\\"\\\'\\r\\n#]+)', task_yaml)
    return match.group(1).strip() if match else fallback

def main() -> int:
    parser = argparse.ArgumentParser(description='Run an evidence-aware repair agent on a reconstructed QEVOLVE task.')
    parser.add_argument('--task-root', type=Path, required=True, help='Path to a task directory containing agent_view/ and evaluator/.')
    parser.add_argument('--mode', choices=['one-shot', 'test-guided', 'evidence-gated'], default='evidence-gated', help='Comparison condition; evidence-gated is the proposed selective policy.')
    parser.add_argument('--provider', choices=['openai-compatible', 'gemini'], default=os.getenv('LLM_PROVIDER', 'openai-compatible'))
    parser.add_argument('--model', default=os.getenv('LLM_MODEL') or os.getenv('GEMINI_MODEL'))
    parser.add_argument('--base-url', default=os.getenv('LLM_BASE_URL'))
    parser.add_argument('--max-iterations', type=int, default=4)
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--temperature', type=float, default=0.0)
    parser.add_argument('--thinking-level', default=os.getenv('LLM_THINKING_LEVEL'), help='Provider thinking level, recorded for reproducibility. Gemini 4: LOW/MEDIUM/HIGH. Gemma 4: MINIMAL or HIGH only. Omit to use the provider default.')
    parser.add_argument('--runs-dir', type=Path, default=None)
    parser.add_argument('--schema-repair', action='store_true', help="Appendix ablation only. On a rejected response, echo the validator's message into the next attempt instead of re-asking with an identical prompt. Off by default: the main comparison uses the blind re-ask.")
    args = parser.parse_args()
    source_root = args.task_root.resolve()
    agent_source = source_root / 'agent_view'
    hidden_source = source_root / 'evaluator' / 'hidden_tests'
    if not agent_source.is_dir() or not hidden_source.is_dir():
        parser.error('--task-root must contain agent_view/ and evaluator/hidden_tests/.')
    if not args.model:
        parser.error('Set --model or LLM_MODEL/GEMINI_MODEL.')
    if args.max_iterations < 1:
        parser.error('--max-iterations must be at least 1.')
    task_id = read_task_id(read_text(agent_source / 'task.yaml'), source_root.name)
    runs_dir = (args.runs_dir or source_root / 'runs').resolve()
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:8]
    run_dir = runs_dir / run_id
    workspace = run_dir / 'agent_view'
    evaluator_hidden = run_dir / 'evaluator' / 'hidden_tests'
    run_dir.mkdir(parents=True)
    shutil.copytree(agent_source, workspace, ignore=shutil.ignore_patterns('.venv', '__pycache__', '.pytest_cache', '*.pyc'))
    client = LLMClient(args.provider, args.model, base_url=args.base_url, timeout=args.timeout, temperature=args.temperature, thinking_level=args.thinking_level)
    events: list[dict[str, Any]] = []
    patch_count = 0
    last_reason = ''
    invalid_response_count = 0
    last_parse_error: str | None = None
    turn_count = 0
    started = time.time()
    latest_test = run_pytest(workspace)
    save_json(run_dir / 'baseline_public_test.json', latest_test)
    events.append({'event': 'baseline_test', **latest_test})
    final_status = 'iteration_limit'
    submitted = False
    agent_decision = 'none'
    agent_confidence = None
    agent_evidence: list[str] = []
    while True:
        turn_count += 1
        turn = turn_count
        user_prompt = build_user_prompt(source_root, workspace, latest_test, patch_count, args.max_iterations, last_reason, mode=args.mode, parse_error=last_parse_error if args.schema_repair else None)
        current_system_prompt = system_prompt_for_mode(args.mode)
        (run_dir / f'turn_{turn:02d}_system_prompt.txt').write_text(current_system_prompt, encoding='utf-8')
        (run_dir / f'turn_{turn:02d}_prompt.txt').write_text(user_prompt, encoding='utf-8')
        try:
            response = client.complete(current_system_prompt, user_prompt)
            (run_dir / f'turn_{turn:02d}_response.txt').write_text(response.text, encoding='utf-8')
            decision = parse_agent_response(response.text)
            invalid_response_count = 0
            last_parse_error = None
            event = {'event': 'agent_decision', 'turn': turn, 'action': decision['action'], 'reason': decision['reason'], 'confidence': decision['confidence'], 'evidence': decision['evidence'], 'usage': response.usage}
            events.append(event)
            last_reason = decision['reason']
        except (LLMClientError, ValueError) as exc:
            invalid_response_count += 1
            if isinstance(exc, ValueError):
                last_parse_error = str(exc)
            events.append({'event': 'agent_error', 'turn': turn, 'error': str(exc)})
            if invalid_response_count >= 2:
                final_status = 'agent_error'
                break
            continue
        action = decision['action']
        agent_decision = action
        agent_confidence = decision['confidence']
        agent_evidence = decision['evidence']
        if args.mode in {'one-shot', 'test-guided'} and action != 'patch':
            events.append({'event': 'agent_error', 'turn': turn, 'error': f'Mode {args.mode} requires action=patch; received {action}.'})
            final_status = 'agent_error'
            break
        if args.mode == 'one-shot':
            replacement = workspace / 'src' / 'program.py'
            replacement.write_text(decision['files']['src/program.py'], encoding='utf-8')
            patch_count += 1
            latest_test = run_pytest(workspace)
            save_json(run_dir / 'public_test_after_patch_01.json', latest_test)
            events.append({'event': 'patch_test', 'patch_number': patch_count, **latest_test})
            submitted = True
            final_status = 'submitted'
            break
        if args.mode == 'test-guided':
            if patch_count >= args.max_iterations:
                events.append({'event': 'patch_blocked', 'reason': 'Patch budget exhausted.'})
                submitted = True
                final_status = 'submitted_at_budget_limit'
                break
            replacement = workspace / 'src' / 'program.py'
            replacement.write_text(decision['files']['src/program.py'], encoding='utf-8')
            patch_count += 1
            latest_test = run_pytest(workspace)
            save_json(run_dir / f'public_test_after_patch_{patch_count:02d}.json', latest_test)
            events.append({'event': 'patch_test', 'patch_number': patch_count, **latest_test})
            if latest_test['passed']:
                submitted = True
                final_status = 'submitted'
                break
            if patch_count >= args.max_iterations:
                submitted = True
                final_status = 'submitted_at_budget_limit'
                break
            continue
        if action == 'abstain':
            final_status = 'abstained'
            break
        if action == 'submit':
            if latest_test['passed']:
                submitted = True
                final_status = 'submitted'
                break
            events.append({'event': 'submission_blocked', 'reason': 'Evidence gate: the latest public pytest run did not pass.'})
            if patch_count >= args.max_iterations:
                final_status = 'submission_blocked_at_budget_limit'
                break
            continue
        if patch_count >= args.max_iterations:
            events.append({'event': 'patch_blocked', 'reason': 'Patch budget exhausted.'})
            final_status = 'iteration_limit'
            break
        replacement = workspace / 'src' / 'program.py'
        replacement.write_text(decision['files']['src/program.py'], encoding='utf-8')
        patch_count += 1
        latest_test = run_pytest(workspace)
        save_json(run_dir / f'public_test_after_patch_{patch_count:02d}.json', latest_test)
        events.append({'event': 'patch_test', 'patch_number': patch_count, **latest_test})
    evaluator_hidden.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(hidden_source, evaluator_hidden)
    hidden_result = run_pytest(workspace, str(evaluator_hidden))
    save_json(run_dir / 'hidden_test_result.json', hidden_result)
    events.append({'event': 'hidden_evaluation_after_agent_termination', **hidden_result})
    source_file = workspace / 'src' / 'program.py'
    usage_events = [event.get('usage', {}) for event in events if event.get('event') == 'agent_decision']

    def sum_usage(*keys: str) -> int:
        return sum((int(usage.get(key, 0) or 0) for usage in usage_events for key in keys if isinstance(usage, dict)))
    token_usage = {'api_calls': len(usage_events), 'prompt_tokens': sum_usage('prompt_tokens', 'promptTokenCount'), 'completion_tokens': sum_usage('completion_tokens', 'candidatesTokenCount'), 'thoughts_tokens': sum_usage('thoughtsTokenCount', 'thoughts_token_count'), 'total_tokens': sum_usage('total_tokens', 'totalTokenCount')}
    report = {'run_id': run_id, 'task_id': task_id, 'provider': args.provider, 'model': args.model, 'mode': args.mode, 'temperature': args.temperature, 'thinking_level': args.thinking_level, 'max_patch_iterations': args.max_iterations, 'patch_iterations_used': patch_count, 'agent_final_decision': agent_decision, 'agent_final_confidence': agent_confidence, 'agent_final_evidence': agent_evidence, 'status': final_status, 'submitted': submitted, 'public_tests_passed_at_submission': bool(submitted and latest_test['passed']), 'public_tests_passed_at_end': bool(latest_test['passed']), 'hidden_tests_passed': bool(hidden_result['passed']), 'hidden_test_returncode': hidden_result['returncode'], 'candidate_would_pass_hidden_if_submitted': bool(hidden_result['passed']), 'correct_candidate_abstained': bool(final_status == 'abstained' and hidden_result['passed']), 'correct_candidate_not_submitted': bool(not submitted and hidden_result['passed']), 'candidate_sha256': sha256_file(source_file), 'initial_source_sha256': sha256_file(agent_source / 'src' / 'program.py'), 'public_test_sha256': sha256_file(agent_source / 'tests' / 'test_program.py'), 'task_metadata_sha256': sha256_file(agent_source / 'task.yaml'), 'token_usage': token_usage, 'python_runtime': sys.version.split()[0], 'elapsed_seconds': round(time.time() - started, 3), 'reconstruction_caveat': 'The failing source is reconstructed, not byte-for-byte recovered from the original benchmark commit.'}
    if args.schema_repair:
        report['schema_repair'] = True
    save_json(run_dir / 'report.json', report)
    with (run_dir / 'events.jsonl').open('w', encoding='utf-8') as handle:
        for event in events:
            handle.write(json.dumps(event, ensure_ascii=False) + '\n')
    print(json.dumps({'run_dir': str(run_dir), 'report': report}, ensure_ascii=False, indent=2))
    return 0 if final_status in {'submitted', 'abstained'} else 2
if __name__ == '__main__':
    raise SystemExit(main())

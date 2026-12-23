# qmig-repair

Replication package for 14 controlled quantum SDK migration repair tasks across Qiskit, Cirq, and PennyLane.

## Repository layout

| Path | Contents |
| --- | --- |
| `tasks/<task_id>/agent_view/` | Buggy source, task instructions, dependencies, and public tests shown to the agent |
| `tasks/<task_id>/evaluator/` | Reference implementation and hidden semantic tests |
| `tasks/<task_id>/task_meta.yaml` | Task provenance and failure signal |
| `code/agent_runner.py` | Single-task experiment harness |
| `code/tools/` | Batch execution, task building, and analysis utilities |
| `prompts/prompts.md` | Prompt text and experiment conditions |
| `requirements/` | Pinned SDK and pytest dependencies |

## Setup

Use Python 3.11 for the task environments. Each task's `task.yaml` also specifies Python 3.11.
Install [uv](https://docs.astral.sh/uv/) and create one environment per SDK:

```powershell
uv venv envs/qiskit --python 3.11
uv venv envs/cirq --python 3.11
uv venv envs/pennylane --python 3.11

uv pip install --python envs/qiskit/Scripts/python.exe -r requirements/qiskit.txt
uv pip install --python envs/cirq/Scripts/python.exe -r requirements/cirq.txt
uv pip install --python envs/pennylane/Scripts/python.exe -r requirements/pennylane.txt
```

On macOS or Linux, use `envs/<name>/bin/python` in the three install commands instead of `envs/<name>/Scripts/python.exe`.

## Run one task

Set an API key in the current PowerShell session, then run the harness with the matching task environment:

```powershell
$env:LLM_API_KEY = "your-api-key"
envs/qiskit/Scripts/python.exe code/agent_runner.py `
  --task-root tasks/qevolve_qiskit_ctrl_0006 `
  --mode evidence-gated `
  --provider gemini --model gemma-4-26b-a4b-it `
  --temperature 0 --max-iterations 4 --runs-dir runs/test
```

Use `envs/cirq/Scripts/python.exe` or `envs/pennylane/Scripts/python.exe` for tasks in those SDKs. Runs are written under the task's `runs/` directory unless `--runs-dir` is provided.

## Batch experiment

Preview the pending run plan without an API key:

```powershell
python code/tools/run_batch.py --dry-run
```

Run the full design (14 tasks × 3 conditions × 5 repeats):

```powershell
python code/tools/run_batch.py `
  --provider gemini --model gemma-4-26b-a4b-it `
  --thinking-level MINIMAL --temperature 0 --max-iterations 4 --repeats 5
```

The batch runner selects each task's environment from `envs/`, records logs and a manifest, and skips repeats that already have reports. Use `--tasks task_id,task_id` to select tasks and `--modes one-shot,test-guided,evidence-gated` to select conditions. Run `python code/tools/run_batch.py --help` for rate limits, timeouts, and other options.

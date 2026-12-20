# qmig-repair: replication package

Replication package for automated repair benchmarking on 14 quantum SDK migration tasks (Qiskit, Cirq, PennyLane).

## Structure

| Path | Description |
| --- | --- |
| `tasks/<task_id>/agent_view/` | Pre-repair source code and public tests visible to repair agents |
| `tasks/<task_id>/evaluator/` | Reference repairs and hidden semantic tests |
| `tasks/<task_id>/task_meta.yaml` | Task metadata and failure signals |
| `code/` | Repair runner harness (`agent_runner.py`, `llm_client.py`) and batch tools |
| `prompts/prompts.md` | System and user prompt templates |
| `requirements/` | Pinned dependencies per ecosystem (Qiskit 2.3.1, Cirq 1.6.1, PennyLane 0.44.1) |

## Quick Start

### 1. Environments

Create a Python 3.14 virtual environment for each ecosystem:

```bash
uv venv envs/qiskit --python 3.14
uv venv envs/cirq --python 3.14
uv venv envs/pennylane --python 3.14

uv pip install --python envs/qiskit/bin/python -r requirements/qiskit.txt
uv pip install --python envs/cirq/bin/python -r requirements/cirq.txt
uv pip install --python envs/pennylane/bin/python -r requirements/pennylane.txt
```

On Windows, use `envs/<ecosystem>/Scripts/python.exe`.

### 2. Single Run

```bash
export LLM_API_KEY=...

python code/agent_runner.py \
    --task-root tasks/qevolve_qiskit_ctrl_0006 \
    --mode evidence-gated \
    --provider gemini \
    --model gemma-4-26b-a4b-it \
    --temperature 0 \
    --max-iterations 4 \
    --runs-dir runs/test
```

### 3. Batch Experiment

Inspect the execution plan without running:

```bash
python code/tools/run_batch.py --dry-run
```

Run the full batch (14 tasks x 3 conditions x 5 repeats):

```bash
python code/tools/run_batch.py \
    --provider gemini \
    --model gemma-4-26b-a4b-it \
    --thinking-level MINIMAL \
    --temperature 0 \
    --max-iterations 4 \
    --repeats 5
```

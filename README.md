# qmig-repair: replication package

Replication package for automated repair benchmarking on 14 quantum SDK migration tasks (Qiskit, Cirq, PennyLane).

## Structure
| Path | Description |
|---|---|
| `tasks/<task_id>/agent_view/` | Pre‑repair source and public tests |
| `tasks/<task_id>/evaluator/` | Reference repairs and hidden semantic tests |
| `tasks/<task_id>/task_meta.yaml` | Task metadata and failure signals |
| `code/` | Runner harness (`agent_runner.py`, `llm_client.py`) and batch tools |
| `prompts/prompts.md` | System & user prompt templates |
| `requirements/` | Pinned dependencies (Qiskit 2.3.1, Cirq 1.6.1, PennyLane 0.44.1) |

## Quick start

### 1. Environments
```bash
uv venv envs/qiskit --python 3.14
uv venv envs/cirq --python 3.14
uv venv envs/pennylane --python 3.14

uv pip install --python envs/qiskit/bin/python -r requirements/qiskit.txt
uv pip install --python envs/cirq/bin/python -r requirements/cirq.txt
uv pip install --python envs/pennylane/bin/python -r requirements/pennylane.txt
```

### 2. Single run
```bash
export LLM_API_KEY=...
python code/agent_runner.py \
    --task-root tasks/qevolve_qiskit_ctrl_0006 \
    --mode evidence-gated \
    --provider gemini --model gemma-4-26b-a4b-it \
    --temperature 0 --max-iterations 4 --runs-dir runs/test
```

### 3. Batch experiment
```bash
# dry‑run plan only
python code/tools/run_batch.py --dry-run

# run full batch (14 tasks × 3 conditions × 5 repeats)
python code/tools/run_batch.py \
    --provider gemini --model gemma-4-26b-a4b-it \
    --thinking-level MINIMAL --temperature 0 --max-iterations 4 --repeats 5
```

# Qiskit: run a measured single-qubit circuit

A small Python module built on qiskit. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `run_simple_circuit(shots)` execute the single-qubit Hadamard-then-measure circuit built by `simple_circuit()` on a simulator backend and return counts whose total equals `shots` and whose support is {0, 1}.

## Environment

Python 3.11, qiskit 2.3.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

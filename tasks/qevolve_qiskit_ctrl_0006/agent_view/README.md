# Qiskit: run a Bell circuit on a testing backend

A small Python module built on qiskit. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `run_counts(shots)` execute the Bell circuit from `make_bell_circuit()` on a testing backend and return counts totalling `shots`, with outcomes restricted to the correlated bitstrings of the prepared state.

## Environment

Python 3.11, qiskit 2.3.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

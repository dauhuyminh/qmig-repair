# Qiskit: run a measured Bell circuit

A small Python module built on qiskit. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `bell_counts(shots)` execute the circuit built by an internal Bell-state constructor on a simulator backend and return the measurement counts, with the total number of counts equal to `shots` and outcomes restricted to the correlated bitstrings of a Bell state.

## Environment

Python 3.11, qiskit 2.3.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

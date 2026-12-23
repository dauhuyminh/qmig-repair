# Cirq: merge single-qubit gates in a small circuit

A small Python module built on cirq. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `optimize_circuit()` return a circuit equivalent to `make_circuit()` up to a global phase, with no more operations than the original, and `final_state()` return its final state vector.

## Environment

Python 3.11, cirq 1.6.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

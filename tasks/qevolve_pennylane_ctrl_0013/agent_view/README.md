# PennyLane: measurement probabilities after a rotation

A small Python module built on pennylane. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `run_probs(x)` return the measurement probabilities of the rotated single-qubit circuit as a list of two floats summing to one.

## Environment

Python 3.11, pennylane 0.44.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

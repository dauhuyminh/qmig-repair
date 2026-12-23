# Qiskit: bind a parameter value

A small Python module built on qiskit. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `bind_value(value)` return a circuit equivalent to the parameterised circuit from `make_parameterized_circuit()` with the free parameter replaced by `value`, so the result has no free parameters and its unitary is the rotation by that angle.

## Environment

Python 3.11, qiskit 2.3.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

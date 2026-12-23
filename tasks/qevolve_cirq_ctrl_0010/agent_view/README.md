# Cirq: define and run a custom one-qubit gate

A small Python module built on cirq. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `run_measurements(repetitions)` build the circuit that applies the module's custom one-qubit gate followed by a measurement, run it on the default simulator and return the measured bits as a flat list of length `repetitions`.

## Environment

Python 3.11, cirq 1.6.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

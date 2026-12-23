# Qiskit: export a circuit as OpenQASM 2.0

A small Python module built on qiskit. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `export_qasm()` return a valid OpenQASM 2.0 text representation of the circuit produced by `make_circuit()`, preserving the qubit and classical register sizes, the Hadamard operation and the measurement mapping.

## Environment

Python 3.11, qiskit 2.3.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

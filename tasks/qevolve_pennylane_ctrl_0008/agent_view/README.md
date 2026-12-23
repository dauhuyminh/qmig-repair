# PennyLane: export a two-wire script as OpenQASM 2.0

A small Python module built on pennylane. On the pinned version in
`requirements.txt` the module no longer imports or runs, and the public test
suite in `tests/` shows the failure. Restore the module so that `pytest -q`
passes while keeping what the program computes unchanged.

## Objective

Make `export_qasm()` return an OpenQASM 2.0 text for the two-wire script built by `make_script()`, including the header, the register declaration and the gate lines for the Hadamard and the controlled-NOT.

## Environment

Python 3.11, pennylane 0.44.1 (see `requirements.txt`).

Run the public tests with:

    python -m pytest -q

Keep the repair minimal and confined to `src/program.py`. Do not edit the tests
to make the task pass.

from src.program import make_script, export_qasm

def test_make_script_shape():
    v0 = make_script()
    assert len(v0.operations) == 2
    assert len(v0.measurements) == 1
    assert v0.operations[0].name == 'Hadamard'
    assert v0.operations[1].name == 'CNOT'

def test_export_qasm_text_shape():
    v0 = export_qasm()
    assert isinstance(v0, str)
    assert 'OPENQASM 2.0;' in v0
    assert 'include "qelib1.inc";' in v0
    assert 'qreg q[2];' in v0
    assert 'creg c[2];' in v0
    assert 'h q[0];' in v0
    assert 'cx q[0],q[1];' in v0 or 'cx q[0], q[1];' in v0

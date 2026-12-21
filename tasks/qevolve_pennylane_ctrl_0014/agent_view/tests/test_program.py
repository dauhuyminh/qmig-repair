import numpy as np
from src.program import make_operator, simplify_matrix

def test_make_operator_shape():
    op = make_operator()
    v0 = __import__('pennylane').matrix(op)
    assert isinstance(v0, np.ndarray)
    assert v0.shape == (2, 2)

def test_simplify_matrix_identity():
    v0 = simplify_matrix()
    assert isinstance(v0, np.ndarray)
    np.testing.assert_allclose(v0, np.eye(2), atol=1e-08)

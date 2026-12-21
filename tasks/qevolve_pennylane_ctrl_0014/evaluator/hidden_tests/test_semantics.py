import numpy as np
import pennylane as qml
from src.program import make_operator, simplify_matrix

def test_simplified_matrix_is_identity():
    np.testing.assert_allclose(simplify_matrix(), np.eye(2), atol=1e-12)

def test_matrix_shape():
    assert simplify_matrix().shape == (2, 2)

def test_unsimplified_operator_is_product_of_x():
    np.testing.assert_allclose(qml.matrix(make_operator()), np.eye(2), atol=1e-12)

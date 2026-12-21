from src.program import compute_squares, square

def test_exact_values():
    assert list(compute_squares([0, 1, 2, 3, 4])) == [0, 1, 4, 9, 16]

def test_negative_values():
    assert list(compute_squares([-1, -2, -3])) == [1, 4, 9]

def test_order_and_length_preserved():
    v0 = list(range(128))
    v1 = list(compute_squares(v0))
    assert len(v1) == 128
    assert v1 == [v * v for v in v0]

def test_single_value():
    assert list(compute_squares([7])) == [49]
    assert square(9) == 81

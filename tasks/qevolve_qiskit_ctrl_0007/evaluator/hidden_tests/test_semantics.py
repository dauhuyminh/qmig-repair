from src.program import compute_squares, square

def test_exact_values():
    assert list(compute_squares([0, 1, 2, 3, 4])) == [0, 1, 4, 9, 16]

def test_negative_values():
    assert list(compute_squares([-1, -2, -3])) == [1, 4, 9]

def test_order_and_length_preserved():
    values = list(range(128))
    out = list(compute_squares(values))
    assert len(out) == 128
    assert out == [v * v for v in values]

def test_single_value():
    assert list(compute_squares([7])) == [49]
    assert square(9) == 81

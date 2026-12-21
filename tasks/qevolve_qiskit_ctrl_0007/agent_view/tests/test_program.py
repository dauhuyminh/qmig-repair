from src.program import square, compute_squares

def test_square_single():
    assert square(3) == 9
    assert square(0) == 0

def test_compute_squares_list():
    v0 = [0, 1, 2, 3]
    v1 = compute_squares(v0)
    assert isinstance(v1, list)
    assert v1 == [0, 1, 4, 9]

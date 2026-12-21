from src.program import bell_counts

def test_bell_counts_runs():
    v0 = bell_counts(64)
    assert isinstance(v0, dict)
    assert sum(v0.values()) == 64

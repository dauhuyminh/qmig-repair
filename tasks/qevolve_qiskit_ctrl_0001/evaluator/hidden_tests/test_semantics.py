from src.program import bell_counts

def test_counts_support_is_bell():
    v0 = bell_counts(shots=256)
    assert set(v0).issubset({'00', '11'})

def test_counts_total_matches_shots():
    assert sum(bell_counts(shots=128).values()) == 128

def test_both_bell_outcomes_occur():
    v0 = bell_counts(shots=256)
    assert v0.get('00', 0) > 0
    assert v0.get('11', 0) > 0
    assert 0.3 <= v0.get('00', 0) / 256 <= 0.7

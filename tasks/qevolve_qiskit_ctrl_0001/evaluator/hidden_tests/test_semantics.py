from src.program import bell_counts

def test_counts_support_is_bell():
    counts = bell_counts(shots=256)
    assert set(counts).issubset({'00', '11'})

def test_counts_total_matches_shots():
    assert sum(bell_counts(shots=128).values()) == 128

def test_both_bell_outcomes_occur():
    counts = bell_counts(shots=256)
    assert counts.get('00', 0) > 0
    assert counts.get('11', 0) > 0
    assert 0.3 <= counts.get('00', 0) / 256 <= 0.7

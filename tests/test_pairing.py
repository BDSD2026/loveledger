from backend.pairing import PairingCandidate, is_compatible, pair_players


def _c(id, gender, interested_in):
    return PairingCandidate(id=id, gender=gender, interested_in=interested_in)


def test_mutual_interest_is_compatible():
    a = _c(1, "man", ["women"])
    b = _c(2, "woman", ["men"])
    assert is_compatible(a, b)


def test_one_sided_interest_is_not_compatible():
    a = _c(1, "man", ["women"])
    b = _c(2, "woman", ["women"])  # B isn't into men
    assert not is_compatible(a, b)


def test_any_matches_everything():
    a = _c(1, "non-binary", ["any"])
    b = _c(2, "man", ["any"])
    assert is_compatible(a, b)


def test_one_side_any_other_side_must_still_include_them():
    a = _c(1, "man", ["any"])
    b = _c(2, "woman", ["women"])  # B isn't into men
    assert not is_compatible(a, b)
    a2 = _c(1, "woman", ["any"])
    assert is_compatible(a2, b)


def test_pair_players_greedy():
    pool = [
        _c(1, "man", ["women"]),
        _c(2, "woman", ["men"]),
        _c(3, "man", ["men"]),
        _c(4, "man", ["men"]),
    ]
    pairs, leftover = pair_players(pool)
    assert (1, 2) in pairs
    assert (3, 4) in pairs
    assert leftover == []


def test_pair_players_leaves_incompatible_alone():
    pool = [
        _c(1, "man", ["women"]),
        _c(2, "man", ["women"]),
        _c(3, "man", ["women"]),  # no women in pool
    ]
    pairs, leftover = pair_players(pool)
    assert pairs == []
    assert sorted(leftover) == [1, 2, 3]


def test_pair_players_handles_odd_count():
    pool = [
        _c(1, "man", ["women"]),
        _c(2, "woman", ["men"]),
        _c(3, "man", ["any"]),  # no compatible peer
    ]
    pairs, leftover = pair_players(pool)
    assert (1, 2) in pairs
    assert leftover == [3]

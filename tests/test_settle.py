from backend.settle import split_bet_pool


def test_single_winner_takes_pool_minus_cut():
    bets = [{"bettor": "0.0.1", "amount_hbar": 1.0, "pair_id": 7}]
    out = split_bet_pool(bets, {7}, platform_cut_pct=10)
    assert len(out) == 1
    assert out[0].bettor == "0.0.1"
    assert abs(out[0].amount_hbar - 0.9) < 1e-6


def test_multi_winner_split_proportional():
    bets = [
        {"bettor": "0.0.1", "amount_hbar": 1.0, "pair_id": 7},
        {"bettor": "0.0.2", "amount_hbar": 3.0, "pair_id": 7},
        {"bettor": "0.0.3", "amount_hbar": 2.0, "pair_id": 8},  # losing pair
    ]
    out = split_bet_pool(bets, {7}, platform_cut_pct=10)
    total_to_winners = sum(p.amount_hbar for p in out)
    assert abs(total_to_winners - 5.4) < 1e-6  # 6.0 * 0.9
    payouts = {p.bettor: p.amount_hbar for p in out}
    assert abs(payouts["0.0.1"] - 1.35) < 1e-6
    assert abs(payouts["0.0.2"] - 4.05) < 1e-6


def test_no_winners_returns_empty():
    bets = [{"bettor": "0.0.1", "amount_hbar": 1.0, "pair_id": 7}]
    out = split_bet_pool(bets, set(), platform_cut_pct=10)
    assert out == []


def test_empty_pool_returns_empty():
    out = split_bet_pool([], {7}, platform_cut_pct=10)
    assert out == []

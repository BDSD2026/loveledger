"""Pure logic for splitting the spectator bet pool on show end."""
from dataclasses import dataclass


@dataclass
class BetPayout:
    bettor: str
    amount_hbar: float


def split_bet_pool(
    bets: list[dict],
    matched_pair_ids: set[int],
    platform_cut_pct: int,
) -> list[BetPayout]:
    """Distribute pool pro-rata to winning bettors.

    `bets`: list of {"bettor": str, "amount_hbar": float, "pair_id": int}
    """
    total_pool = sum(b["amount_hbar"] for b in bets)
    if total_pool <= 0:
        return []
    winning_bets = [b for b in bets if b["pair_id"] in matched_pair_ids]
    winning_total = sum(b["amount_hbar"] for b in winning_bets)
    if winning_total <= 0:
        return []
    distributable = total_pool * (1 - platform_cut_pct / 100)
    payouts = []
    for b in winning_bets:
        share = b["amount_hbar"] / winning_total
        payouts.append(BetPayout(bettor=b["bettor"], amount_hbar=distributable * share))
    return payouts

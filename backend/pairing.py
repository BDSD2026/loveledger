"""Compatibility-aware pairing for a show.

Two players A and B are compatible iff:
  - B's gender is in A's `interested_in` list
  - A's gender is in B's `interested_in` list

Genders that "match" "any":
  - if a player listed `interested_in=["any"]`, they are interested in everyone.

Greedy algorithm: sort players by id (deterministic), iterate, pair each
unpaired player with the first remaining compatible player. Unpaired
players sit out the show.
"""
from dataclasses import dataclass
import json


@dataclass
class PairingCandidate:
    id: int
    gender: str
    interested_in: list[str]   # ["men", "women", "non-binary", ...] or ["any"]


def _gender_token(g: str) -> str:
    """Map gender to the token form that appears in `interested_in` lists."""
    g = (g or "").lower().strip()
    if g in ("man", "men", "male"):
        return "men"
    if g in ("woman", "women", "female"):
        return "women"
    if g in ("non-binary", "nonbinary", "nb", "enby"):
        return "non-binary"
    return g or "unspecified"


def _interested_in_normalized(lst: list[str]) -> set[str]:
    return {x.lower().strip() for x in lst}


def is_compatible(a: PairingCandidate, b: PairingCandidate) -> bool:
    a_ii = _interested_in_normalized(a.interested_in)
    b_ii = _interested_in_normalized(b.interested_in)
    if "any" in a_ii and "any" in b_ii:
        return True
    a_wants_b = "any" in a_ii or _gender_token(b.gender) in a_ii
    b_wants_a = "any" in b_ii or _gender_token(a.gender) in b_ii
    return a_wants_b and b_wants_a


def pair_players(candidates: list[PairingCandidate]) -> tuple[list[tuple[int, int]], list[int]]:
    """Greedy pair-up. Returns (pairs, leftover_ids)."""
    pool = list(candidates)
    pairs: list[tuple[int, int]] = []
    used: set[int] = set()
    for i, a in enumerate(pool):
        if a.id in used:
            continue
        for b in pool[i + 1:]:
            if b.id in used:
                continue
            if is_compatible(a, b):
                pairs.append((a.id, b.id))
                used.add(a.id)
                used.add(b.id)
                break
    leftover = [c.id for c in pool if c.id not in used]
    return pairs, leftover


def candidate_from_player(player) -> PairingCandidate:
    """Build a PairingCandidate from a Player row (or snapshot)."""
    ii_raw = getattr(player, "interested_in_json", "[]") or "[]"
    try:
        ii = json.loads(ii_raw)
        if not isinstance(ii, list):
            ii = []
    except json.JSONDecodeError:
        ii = []
    return PairingCandidate(
        id=player.id,
        gender=getattr(player, "gender", "unspecified") or "unspecified",
        interested_in=ii,
    )

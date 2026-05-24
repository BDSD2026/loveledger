"""Show orchestrator tested with stub LLM + stub Hedera. No live calls."""
import pytest
from unittest.mock import AsyncMock, MagicMock
from dataclasses import dataclass
from backend.show import ShowRunner


@dataclass
class FakePlayer:
    id: int
    hedera_account_id: str
    archetype: str
    display_name: str = "Player"
    gender: str = "unspecified"
    interested_in_json: str = '["any"]'
    age_bucket: str = "unspecified"
    interests_json: str = "[]"
    dealbreaker: str = ""
    pitch: str = ""


def _make_llm(vote_a: str, vote_b: str):
    """Build a stub LLM that returns 10 agent lines, 5 cupid lines, 2 votes."""
    llm = AsyncMock()
    responses = []
    for i in range(5):
        responses += [f"line a{i+1}", f"line b{i+1}", f"cupid{i+1}"]
    responses += [f'{{"vote":"{vote_a}","reason":"r"}}', f'{{"vote":"{vote_b}","reason":"r"}}']
    llm.complete = AsyncMock(side_effect=responses)
    return llm


@pytest.mark.asyncio
async def test_show_runs_5_rounds_and_settles_on_mutual_yes():
    llm = _make_llm("yes", "yes")
    hedera = MagicMock()
    hedera.submit_hcs_message_async = AsyncMock(return_value=1)
    hedera.mint_couple_nft_async = AsyncMock(return_value=42)
    hedera.send_hbar_async = AsyncMock(return_value="0.0.x@1.1")

    a = FakePlayer(id=1, hedera_account_id="0.0.111", archetype="roaster")
    b = FakePlayer(id=2, hedera_account_id="0.0.222", archetype="hopeless_romantic")
    runner = ShowRunner(llm=llm, hedera=hedera, hcs_topic_id="0.0.999", nft_collection_id="0.0.888")
    events: list[dict] = []
    on_event = AsyncMock(side_effect=lambda e: events.append(e))
    result = await runner.run_pair(show_id=1, pair_id=1, a=a, b=b, rounds=5, on_event=on_event)

    assert result.matched is True
    assert result.vote_a == "yes"
    assert result.vote_b == "yes"
    assert result.nft_serial == 42
    assert hedera.send_hbar_async.call_count == 2
    assert hedera.submit_hcs_message_async.call_count == 10  # 5 rounds * 2 agents
    line_events = [e for e in events if e["type"] == "line"]
    assert len(line_events) == 10
    cupid_events = [e for e in events if e["type"] == "cupid"]
    assert len(cupid_events) == 5
    settle_events = [e for e in events if e["type"] == "settle"]
    assert len(settle_events) == 1
    assert settle_events[0]["matched"] is True
    # New events introduced by the UX overhaul:
    intro_events = [e for e in events if e["type"] == "pair_intro"]
    assert len(intro_events) == 1
    vote_events = [e for e in events if e["type"] == "vote"]
    assert len(vote_events) == 2


@pytest.mark.asyncio
async def test_show_no_match_skips_refund_and_nft():
    llm = _make_llm("yes", "no")
    hedera = MagicMock()
    hedera.submit_hcs_message_async = AsyncMock(return_value=1)
    hedera.mint_couple_nft_async = AsyncMock()
    hedera.send_hbar_async = AsyncMock()

    a = FakePlayer(id=1, hedera_account_id="0.0.111", archetype="roaster")
    b = FakePlayer(id=2, hedera_account_id="0.0.222", archetype="anti_dater")
    runner = ShowRunner(llm=llm, hedera=hedera, hcs_topic_id="0.0.x", nft_collection_id="0.0.y")
    result = await runner.run_pair(show_id=1, pair_id=2, a=a, b=b, rounds=5, on_event=AsyncMock())

    assert result.matched is False
    assert hedera.mint_couple_nft_async.call_count == 0
    assert hedera.send_hbar_async.call_count == 0

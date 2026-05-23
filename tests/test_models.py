import os
import tempfile
import pytest
from sqlmodel import Session, SQLModel, create_engine


@pytest.fixture
def engine_tmp():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    eng = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    from backend import models  # noqa: F401
    SQLModel.metadata.create_all(eng)
    yield eng
    os.unlink(path)


def test_can_create_and_query_player(engine_tmp):
    from backend.models import Player
    with Session(engine_tmp) as s:
        p = Player(session_id="sess-1", hedera_account_id="0.0.111", archetype="roaster")
        s.add(p)
        s.commit()
        s.refresh(p)
        assert p.id is not None
        assert p.archetype == "roaster"
        assert p.entry_fee_paid is False


def test_pair_links_show_and_two_players(engine_tmp):
    from backend.models import Player, Show, Pair
    with Session(engine_tmp) as s:
        a = Player(session_id="a", hedera_account_id="0.0.1", archetype="roaster")
        b = Player(session_id="b", hedera_account_id="0.0.2", archetype="anti_dater")
        s.add(a); s.add(b)
        show = Show(state="rounds")
        s.add(show)
        s.commit()
        s.refresh(a); s.refresh(b); s.refresh(show)

        pair = Pair(show_id=show.id, player_a_id=a.id, player_b_id=b.id)
        s.add(pair)
        s.commit()
        s.refresh(pair)
        assert pair.id is not None
        assert pair.matched is False
        assert pair.nft_serial is None


def test_bet_records_payout_tx(engine_tmp):
    from backend.models import Show, Player, Pair, Bet
    with Session(engine_tmp) as s:
        show = Show()
        a = Player(session_id="x", hedera_account_id="0.0.1", archetype="roaster")
        b = Player(session_id="y", hedera_account_id="0.0.2", archetype="try_hard")
        s.add(show); s.add(a); s.add(b); s.commit()
        s.refresh(show); s.refresh(a); s.refresh(b)
        pair = Pair(show_id=show.id, player_a_id=a.id, player_b_id=b.id)
        s.add(pair); s.commit(); s.refresh(pair)
        bet = Bet(
            show_id=show.id,
            pair_id=pair.id,
            bettor_account_id="0.0.99",
            amount_hbar=1.5,
            bet_tx_id="tx-1",
        )
        s.add(bet); s.commit(); s.refresh(bet)
        assert bet.payout_tx_id is None
        bet.payout_tx_id = "payout-tx-1"
        s.add(bet); s.commit()

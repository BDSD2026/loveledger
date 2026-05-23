import os
import tempfile
import pytest


@pytest.fixture
def client(monkeypatch):
    """Create an isolated TestClient backed by a temp SQLite file."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("LOVELEDGER_DB", path)

    # Force a fresh import to pick up the env var
    import importlib
    import backend.db
    importlib.reload(backend.db)
    import backend.main
    importlib.reload(backend.main)

    from fastapi.testclient import TestClient
    with TestClient(backend.main.app) as c:
        yield c

    os.unlink(path)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_archetypes_listed(client):
    r = client.get("/archetypes")
    assert r.status_code == 200
    keys = set(r.json().keys())
    assert keys == {
        "hopeless_romantic", "roaster", "mysterious_stranger", "try_hard", "anti_dater"
    }


def _valid_payload(**overrides):
    base = {
        "hedera_account_id": "0.0.123",
        "display_name": "Test Tester",
        "gender": "woman",
        "interested_in": ["men", "non-binary"],
        "age_bucket": "25-29",
        "archetype": "roaster",
        "interests": ["loves cricket"],
        "dealbreaker": "bad spelling",
        "pitch": "i argue for fun",
    }
    base.update(overrides)
    return base


def test_join_returns_session_and_escrow_info(client):
    r = client.post("/join", json=_valid_payload())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["session_id"].startswith("sess-")
    assert body["escrow_account_id"]
    assert body["entry_fee_hbar"] == 10
    assert body["memo"].startswith("LL:JOIN:")


def test_join_rejects_unknown_archetype(client):
    r = client.post("/join", json=_valid_payload(archetype="cyborg"))
    assert r.status_code == 400


def test_join_rejects_missing_gender(client):
    r = client.post("/join", json=_valid_payload(gender=""))
    assert r.status_code == 400


def test_join_rejects_empty_interested_in(client):
    r = client.post("/join", json=_valid_payload(interested_in=[]))
    assert r.status_code == 400


def test_active_show_returns_inactive_when_none(client):
    r = client.get("/show/active")
    assert r.status_code == 200
    assert r.json() == {"active": False}


def test_show_start_rejects_when_too_few_paid_players(client):
    # Join two players but don't mark them paid
    for arch in ("roaster", "anti_dater"):
        client.post("/join", json=_valid_payload(
            hedera_account_id=f"0.0.{arch}",
            archetype=arch,
        ))
    r = client.post("/show/start")
    assert r.status_code == 400


def test_lobby_lists_paid_players_only(client):
    client.post("/join", json=_valid_payload(archetype="roaster"))
    r = client.get("/lobby")
    assert r.status_code == 200
    # No one paid → lobby empty
    assert r.json()["count"] == 0

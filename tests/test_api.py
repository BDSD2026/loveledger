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


def test_join_returns_session_and_escrow_info(client):
    r = client.post(
        "/join",
        json={"hedera_account_id": "0.0.123", "archetype": "roaster", "quirks": ["loves cricket"]},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["session_id"].startswith("sess-")
    assert body["escrow_account_id"]  # whatever's in the test env
    assert body["entry_fee_hbar"] == 10
    assert body["memo"].startswith("LL:JOIN:")


def test_join_rejects_unknown_archetype(client):
    r = client.post(
        "/join",
        json={"hedera_account_id": "0.0.123", "archetype": "cyborg", "quirks": []},
    )
    assert r.status_code == 400


def test_active_show_returns_inactive_when_none(client):
    r = client.get("/show/active")
    assert r.status_code == 200
    assert r.json() == {"active": False}


def test_show_start_rejects_when_too_few_paid_players(client):
    # Join two players but don't mark them paid
    for arch in ("roaster", "anti_dater"):
        client.post("/join", json={
            "hedera_account_id": f"0.0.{arch}",
            "archetype": arch,
            "quirks": [],
        })
    r = client.post("/show/start")
    assert r.status_code == 400

"""Smoke test celého backendu — spusti: python3 test_smoke.py"""

import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["SECRET_KEY"] = "test"

if os.path.exists("test.db"):
    os.remove("test.db")

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)


def test_full_flow():
    # 1) registrácia dvoch hráčov
    r = client.post("/auth/register", json={"username": "Palo", "password": "heslo123"})
    assert r.status_code == 200, r.text
    r = client.post("/auth/register", json={"username": "Paťo", "password": "heslo123"})
    assert r.status_code == 200, r.text
    r = client.post("/auth/register", json={"username": "Palo", "password": "heslo123"})
    assert r.status_code == 400  # duplicitné meno

    # 2) login
    r = client.post("/auth/login", json={"username": "Palo", "password": "heslo123"})
    assert r.status_code == 200, r.text
    tok1 = r.json()["access_token"]
    assert r.json()["user"]["username"] == "Palo"
    r = client.post("/auth/login", json={"username": "Paťo", "password": "zléheslo"})
    assert r.status_code == 401
    r = client.post("/auth/login", json={"username": "Paťo", "password": "heslo123"})
    tok2 = r.json()["access_token"]
    h1 = {"Authorization": "Bearer " + tok1}
    h2 = {"Authorization": "Bearer " + tok2}

    # 3) /auth/me
    r = client.get("/auth/me", headers=h1)
    assert r.status_code == 200 and r.json()["username"] == "Palo"
    palo_id = r.json()["id"]
    pato_id = client.get("/auth/me", headers=h2).json()["id"]

    # 4) kamaráti
    r = client.post(f"/friends/{pato_id}", headers=h1)
    assert r.status_code == 201, r.text
    r = client.get("/friends", headers=h1)
    assert r.status_code == 200, r.text
    assert r.json()[0]["username"] == "Paťo" and r.json()[0]["online"] is False
    r = client.get("/friends", headers=h2)
    assert r.json()[0]["username"] == "Palo"

    # 5) partia s botom: POST /bot/{elo} + ťahy
    r = client.post("/bot/1200", headers=h1)
    assert r.status_code == 201, r.text
    bot_game = r.json()["id"]
    r = client.post(f"/games/{bot_game}/moves", headers=h1, json={"uci": "e2e4"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["your_move"]["uci"] == "e2e4"
    assert body["bot_move"] is not None  # bot odpovedal
    r = client.post(f"/games/{bot_game}/moves", headers=h1, json={"uci": "xx99"})
    assert r.status_code == 422  # neplatný formát ťahu

    # 6) výzva: Palo → Paťo, prijatie
    r = client.post(f"/challenges/{pato_id}", headers=h1)
    assert r.status_code == 201, r.text
    ch_id = r.json()["id"]
    r = client.post(f"/challenges/{ch_id}/accept", headers=h2)
    assert r.status_code == 200, r.text
    pvp_game = r.json()["id"]
    assert r.json()["white_id"] == palo_id and r.json()["black_id"] == pato_id

    # 7) ťah v PvP partii
    r = client.post(f"/games/{pvp_game}/moves", headers=h1, json={"uci": "d2d4"})
    assert r.status_code == 201, r.text

    # 8) detail partie
    r = client.get(f"/games/{pvp_game}", headers=h1)
    assert r.status_code == 200, r.text
    assert len(r.json()["moves"]) == 1
    r = client.get(f"/games/{bot_game}", headers=h2)
    assert r.status_code == 403  # Paťo nie je účastník

    # 9) WebSocket → online status v reálnom čase
    with client.websocket_connect("/ws?token=" + tok2):
        r = client.get("/friends", headers=h1)
        assert r.json()[0]["online"] is True, r.text

    # 10) po odpojení je zas offline
    r = client.get("/friends", headers=h1)
    assert r.json()[0]["online"] is False

    print("VŠETKY TESTY PREŠLI")


test_full_flow()
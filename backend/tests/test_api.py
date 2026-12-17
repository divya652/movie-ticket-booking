import os, sys
import mongomock, pytest
from fastapi.testclient import TestClient
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import main


@pytest.fixture
def c(monkeypatch):
    monkeypatch.setattr(main, "db", mongomock.MongoClient().db)
    with TestClient(main.app) as client:
        yield client


@pytest.fixture
def auth(c):
    r = c.post("/api/signup", json={"name": "A", "email": "a@example.com", "password": "secret123"})
    return {"Authorization": "Bearer " + r.json()["token"]}


def book(c, auth, seats):
    return c.post("/api/bookings", headers=auth, json={"showId": "m1s1", "seats": seats})


def test_health(c):
    assert c.get("/api/health").status_code == 200

def test_movies(c):
    assert len(c.get("/api/movies").json()) == 3

def test_shows(c):
    assert len(c.get("/api/movies/m1/shows").json()) == 3

def test_login(c, auth):
    ok = c.post("/api/login", json={"email": "a@example.com", "password": "secret123"})
    bad = c.post("/api/login", json={"email": "a@example.com", "password": "wrong123"})
    assert (ok.status_code, bad.status_code) == (200, 401)

def test_duplicate_email(c, auth):
    r = c.post("/api/signup", json={"name": "A", "email": "a@example.com", "password": "secret123"})
    assert r.status_code == 409

def test_booking_requires_login(c):
    assert book(c, {}, ["A1"]).status_code == 401

def test_booking_amount(c, auth):
    assert book(c, auth, ["A1", "A2"]).json()["amount"] == 500

def test_no_double_booking(c, auth):
    assert book(c, auth, ["A1", "A2"]).status_code == 201
    assert book(c, auth, ["A2", "A3"]).status_code == 409
    assert "A3" not in c.get("/api/shows/m1s1").json()["booked"]

def test_invalid_seat(c, auth):
    assert book(c, auth, ["Z99"]).status_code == 400

def test_cancel_frees_seat(c, auth):
    bid = book(c, auth, ["B1"]).json()["_id"]
    assert c.delete(f"/api/bookings/{bid}", headers=auth).status_code == 200
    assert book(c, auth, ["B1"]).status_code == 201

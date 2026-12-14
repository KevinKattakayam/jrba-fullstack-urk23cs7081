# AI-assisted: OpenAI Codex.
import os

os.environ["DATABASE_PATH"] = "test_arena.db"

import pytest

import app as arena


@pytest.fixture
def client(tmp_path):
    previous_path = arena.app.config["DATABASE_PATH"]
    arena.app.config["DATABASE_PATH"] = str(tmp_path / "flow.db")
    try:
        arena.init_db()
        yield arena.app.test_client()
    finally:
        arena.app.config["DATABASE_PATH"] = previous_path


def test_customer_booking_journey(client):
    registration = client.post("/api/auth/register", json={
        "name": "New Customer", "email": "new@example.com", "password": "Password1"
    })
    assert registration.status_code == 201
    user_id = registration.get_json()["user"]["id"]
    assert client.get("/api/auth/me").get_json()["user"]["id"] == user_id

    slots_url = "/api/courts/1/slots?date=2026-12-12"
    before = client.get(slots_url)
    assert before.status_code == 200
    availability = {slot["hour"]: slot["available"] for slot in before.get_json()["slots"]}
    assert availability[16] is True and availability[17] is True

    created = client.post("/api/bookings", json={
        "court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 2
    })
    assert created.status_code == 201
    booking = created.get_json()
    assert booking["user_id"] == user_id
    assert booking["amount"] == 3068
    assert booking["status"] == "booked"

    occupied = {slot["hour"]: slot["available"] for slot in client.get(slots_url).get_json()["slots"]}
    assert occupied[16] is False and occupied[17] is False
    history = client.get("/api/bookings/mine").get_json()["bookings"]
    assert [item["id"] for item in history] == [booking["id"]]

    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.get_json()["status"] == "cancelled"
    released = {slot["hour"]: slot["available"] for slot in client.get(slots_url).get_json()["slots"]}
    assert released[16] is True and released[17] is True
    history = client.get("/api/bookings/mine").get_json()["bookings"]
    assert len(history) == 1 and history[0]["status"] == "cancelled"

    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/bookings/mine").status_code == 401


def test_customer_cannot_cancel_another_customer_booking(client):
    first = client.post("/api/auth/register", json={
        "name": "First Customer", "email": "first@example.com", "password": "Password1"
    })
    assert first.status_code == 201
    owner_id = first.get_json()["user"]["id"]
    created = client.post("/api/bookings", json={
        "court_id": 3, "date": "2026-12-16", "start_hour": 10, "hours": 1
    })
    assert created.status_code == 201
    booking_id = created.get_json()["id"]

    other_client = arena.app.test_client()
    second = other_client.post("/api/auth/register", json={
        "name": "Second Customer", "email": "second@example.com", "password": "Password1"
    })
    assert second.status_code == 201
    denied = other_client.post(f"/api/bookings/{booking_id}/cancel")
    assert denied.status_code == 403
    assert denied.get_json() == {"error": "Not your booking"}

    booking = next(item for item in client.get("/api/bookings/mine").get_json()["bookings"]
                   if item["id"] == booking_id)
    assert booking["user_id"] == owner_id
    assert booking["status"] == "booked"

import os

os.environ["DATABASE_PATH"] = "test_arena.db"   # tests use their own database
import pytest

import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()                              # fresh tables + seed data for every test
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


def test_quote_peak_starts_at_18():
    assert pricing.quote(400, "2026-12-14", 18, 1) == {
        "lines": [{"hour": 18, "rate": 500}],
        "subtotal": 500,
        "gst": 90,
        "total": 590,
    }


def test_quote_gst_rounds_half_rupee_up():
    assert pricing.quote(300, "2026-12-14", 19, 1) == {
        "lines": [{"hour": 19, "rate": 375}],
        "subtotal": 375,
        "gst": 68,
        "total": 443,
    }


@pytest.mark.parametrize("start_hour,hours", [(21, 1), (20, 2), (19, 3)])
def test_check_slot_accepts_booking_ending_at_close(start_hour, hours):
    assert pricing.check_slot(start_hour, hours) is None

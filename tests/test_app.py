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


# AI-assisted: OpenAI Codex.
@pytest.fixture
def isolated_client(tmp_path):
    previous_path = arena.app.config["DATABASE_PATH"]
    arena.app.config["DATABASE_PATH"] = str(tmp_path / "api.db")
    try:
        arena.init_db()
        yield arena.app.test_client()
    finally:
        arena.app.config["DATABASE_PATH"] = previous_path


def test_active_courts_and_case_insensitive_filter(isolated_client):
    response = isolated_client.get("/api/courts")
    assert response.status_code == 200
    assert response.get_json()["count"] == 5
    assert [court["id"] for court in response.get_json()["courts"]] == [1, 2, 3, 4, 5]
    filtered = isolated_client.get("/api/courts?sport=BaDmInToN").get_json()
    assert [court["id"] for court in filtered["courts"]] == [3, 4]
    assert isolated_client.get("/api/courts?sport=bad").get_json()["count"] == 0


@pytest.mark.parametrize("court_id", [6, 999])
def test_inactive_and_missing_courts_return_404(isolated_client, court_id):
    response = isolated_client.get(f"/api/courts/{court_id}")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Court not found"}


def test_slots_cover_all_hours_and_ignore_cancellations(isolated_client):
    response = isolated_client.get("/api/courts/1/slots?date=2026-12-12")
    assert response.status_code == 200
    slots = response.get_json()["slots"]
    assert [slot["hour"] for slot in slots] == list(range(6, 22))
    assert all(type(slot["available"]) is bool for slot in slots)
    assert [slot["hour"] for slot in slots if not slot["available"]] == [18, 19, 20]
    cancelled_day = isolated_client.get("/api/courts/2/slots?date=2026-12-13")
    assert all(slot["available"] for slot in cancelled_day.get_json()["slots"])


@pytest.mark.parametrize("date_value", [None, "2026-2-3", "2026-02-30"])
def test_slots_reject_invalid_dates(isolated_client, date_value):
    query = {} if date_value is None else {"date": date_value}
    response = isolated_client.get("/api/courts/1/slots", query_string=query)
    assert response.status_code == 400
    assert response.get_json()["error"] == "Validation failed"
    assert "date" in response.get_json()["details"]


def test_registration_collects_validation_errors(isolated_client):
    response = isolated_client.post("/api/auth/register", json={
        "name": "A", "email": "invalid", "password": "short"
    })
    assert response.status_code == 400
    assert response.get_json()["error"] == "Validation failed"
    assert set(response.get_json()["details"]) == {"name", "email", "password"}


def test_registration_rejects_duplicate_email(isolated_client):
    response = isolated_client.post("/api/auth/register", json={
        "name": "Another Arun", "email": "ARUN@EXAMPLE.COM", "password": "Password1"
    })
    assert response.status_code == 409
    assert response.get_json() == {"error": "Email already registered"}


def test_registration_ignores_role_and_protects_password_hash(isolated_client):
    from werkzeug.security import check_password_hash

    response = isolated_client.post("/api/auth/register", json={
        "name": "New Customer", "email": "new@example.com", "password": "Password1",
        "role": "staff", "id": 1
    })
    assert response.status_code == 201
    user = response.get_json()["user"]
    assert user["role"] == "customer" and user["id"] != 1
    assert set(user) == {"id", "name", "email", "role"}
    with arena.app.app_context():
        password_hash = arena.get_db().execute(
            "SELECT password_hash FROM users WHERE id = ?", (user["id"],)
        ).fetchone()["password_hash"]
    assert password_hash != "Password1"
    assert check_password_hash(password_hash, "Password1")
    assert "password_hash" not in isolated_client.get("/api/auth/me").get_json()["user"]


def test_invalid_login_credentials_have_identical_response(isolated_client):
    wrong = login(isolated_client, "arun@example.com", "wrong")
    missing = login(isolated_client, "missing@example.com", "wrong")
    assert wrong.status_code == missing.status_code == 401
    assert wrong.get_json() == missing.get_json() == {"error": "Invalid email or password"}


def test_booking_requires_login(isolated_client):
    response = isolated_client.post("/api/bookings", json={
        "court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 2
    })
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required"}


def test_booking_amount_and_owner_are_server_controlled(isolated_client):
    assert login(isolated_client, "arun@example.com", "Arun@2026").status_code == 200
    response = isolated_client.post("/api/bookings", json={
        "court_id": 1, "date": "2026-12-12", "start_hour": 16, "hours": 2,
        "amount": 1, "user_id": 3, "status": "cancelled"
    })
    assert response.status_code == 201
    booking = response.get_json()
    assert (booking["id"], booking["user_id"], booking["amount"], booking["status"]) == (9, 2, 3068, "booked")


def test_overlapping_booking_is_rejected(isolated_client):
    assert login(isolated_client, "arun@example.com", "Arun@2026").status_code == 200
    response = isolated_client.post("/api/bookings", json={
        "court_id": 1, "date": "2026-12-12", "start_hour": 19, "hours": 1
    })
    assert response.status_code == 409
    assert response.get_json() == {"error": "Slot already booked"}


def test_staff_endpoint_authorization(isolated_client):
    url = "/api/admin/bookings?date=2026-12-12"
    assert isolated_client.get(url).status_code == 401
    assert login(isolated_client, "arun@example.com", "Arun@2026").status_code == 200
    customer = isolated_client.get(url)
    assert customer.status_code == 403
    assert customer.get_json() == {"error": "Staff only"}
    assert login(isolated_client, "nandhini@aadukalam.in", "Staff@2026").status_code == 200
    assert isolated_client.get(url).status_code == 200


def test_staff_can_cancel_customer_booking(isolated_client):
    assert login(isolated_client, "nandhini@aadukalam.in", "Staff@2026").status_code == 200
    response = isolated_client.post("/api/bookings/3/cancel")
    assert response.status_code == 200
    assert response.get_json()["status"] == "cancelled"
    slots = isolated_client.get("/api/courts/1/slots?date=2026-12-12").get_json()["slots"]
    assert next(slot for slot in slots if slot["hour"] == 20)["available"] is True


def test_quote_api_contract_and_breakdown(isolated_client):
    response = isolated_client.get(
        "/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2"
    )
    assert response.status_code == 200
    assert response.get_json() == {
        "court_id": 1, "date": "2026-12-12", "start_hour": 18, "hours": 2,
        "lines": [{"hour": 18, "rate": 1600}, {"hour": 19, "rate": 1600}],
        "subtotal": 3200, "gst": 576, "total": 3776,
    }


@pytest.mark.parametrize("query", [
    "", "?court_id=x&date=2026-12-12&start_hour=18.5&hours=2",
    "?court_id=1&date=2026-02-30&start_hour=18&hours=2",
])
def test_quote_rejects_invalid_parameters(isolated_client, query):
    response = isolated_client.get("/api/quote" + query)
    assert response.status_code == 400
    assert response.get_json()["error"] == "Validation failed"
    assert response.get_json()["details"]


def test_json_404_and_405_errors(isolated_client):
    missing = isolated_client.get("/api/nothing")
    method = isolated_client.delete("/api/courts")
    assert missing.status_code == 404 and missing.get_json() == {"error": "Not found"}
    assert method.status_code == 405 and method.get_json() == {"error": "Method not allowed"}


# AI-assisted: OpenAI Codex.
def test_negative_resource_ids_use_specific_404_responses(isolated_client):
    for path in ("/api/courts/-1", "/api/courts/-1/slots?date=2026-12-12"):
        response = isolated_client.get(path)
        assert response.status_code == 404
        assert response.get_json() == {"error": "Court not found"}

    assert isolated_client.get("/api/courts/1").status_code == 200
    assert isolated_client.get("/api/courts/1/slots?date=2026-12-12").status_code == 200
    nonnumeric = isolated_client.get("/api/courts/not-an-id")
    assert nonnumeric.status_code == 404
    assert nonnumeric.get_json() == {"error": "Not found"}
    assert isolated_client.post("/api/bookings/-1/cancel").status_code == 401

    assert login(isolated_client, "arun@example.com", "Arun@2026").status_code == 200
    missing = isolated_client.post("/api/bookings/-1/cancel")
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Booking not found"}
    assert isolated_client.post("/api/bookings/3/cancel").status_code == 403
    assert isolated_client.post("/api/bookings/1/cancel").status_code == 200
    nonnumeric = isolated_client.post("/api/bookings/not-an-id/cancel")
    assert nonnumeric.status_code == 404
    assert nonnumeric.get_json() == {"error": "Not found"}

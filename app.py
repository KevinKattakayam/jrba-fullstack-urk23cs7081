# AI-assisted: OpenAI Codex.
import os
import re
import sqlite3
from datetime import date
from functools import wraps
from pathlib import Path

from flask import Flask, g, has_app_context, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import pricing


app = Flask(__name__)
app.config["DATABASE_PATH"] = os.environ.get("DATABASE_PATH", "arena.db")
app.config["APP_ENV"] = os.environ.get("APP_ENV", "development")
secret_key = os.environ.get("SECRET_KEY")
if app.config["APP_ENV"] == "production" and (
    not secret_key or secret_key.strip() in {"", "dev-only-secret", "dev-only-change-me"}
):
    raise RuntimeError("SECRET_KEY must be set in production")
app.config["SECRET_KEY"] = secret_key or "dev-only-secret"
app.config["SESSION_COOKIE_SECURE"] = app.config["APP_ENV"] == "production"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


def get_db():
    if "db" not in g:
        db = sqlite3.connect(app.config["DATABASE_PATH"])
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        g.db = db
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    if not has_app_context():
        with app.app_context():
            return init_db()

    base_dir = Path(__file__).resolve().parent
    db = get_db()
    db.executescript((base_dir / "schema.sql").read_text(encoding="utf-8"))
    db.executescript((base_dir / "seed.sql").read_text(encoding="utf-8"))

    passwords = {
        "nandhini@aadukalam.in": "Staff@2026",
        "arun@example.com": "Arun@2026",
        "divya@example.com": "Divya@2026",
        "farhan@example.com": "Farhan@2026",
    }
    for email, password in passwords.items():
        db.execute(
            "UPDATE users SET password_hash = ? WHERE email = ?",
            (generate_password_hash(password), email),
        )
    db.commit()


def active_court(court_id):
    return get_db().execute(
        "SELECT id, name, sport, price_per_hour FROM courts WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()


def current_user():
    user_id = session.get("user_id")
    if type(user_id) is not int:
        return None
    return get_db().execute(
        "SELECT id, name, email, role FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            return jsonify({"error": "Login required"}), 401
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


def staff_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            return jsonify({"error": "Login required"}), 401
        if user["role"] != "staff":
            return jsonify({"error": "Staff only"}), 403
        g.current_user = user
        return view(*args, **kwargs)

    return wrapped


def json_object():
    if not request.is_json:
        return None, (jsonify({"error": "Request body must be JSON"}), 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (
            jsonify({"error": "Validation failed", "details": {"body": "JSON object required"}}),
            400,
        )
    return data, None


def date_error(value):
    if value is None:
        return "Date is required"
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        return "Use YYYY-MM-DD format"
    try:
        date.fromisoformat(value)
    except ValueError:
        return "Enter a valid calendar date"
    return None


def booking_validation_errors(court_id, play_date, start_hour, hours):
    errors = {}
    if type(court_id) is not int:
        errors["court_id"] = "Court ID must be an integer"
    message = date_error(play_date)
    if message is not None:
        errors["date"] = message
    if type(start_hour) is not int or not 6 <= start_hour <= 21:
        errors["start_hour"] = "Start hour must be an integer from 6 to 21"
    if type(hours) is not int or not 1 <= hours <= 3:
        errors["hours"] = "Hours must be an integer from 1 to 3"
    if "start_hour" not in errors and "hours" not in errors:
        slot_error = pricing.check_slot(start_hour, hours)
        if slot_error:
            errors["slot"] = slot_error
    return errors


def query_integer(value):
    if value is None or re.fullmatch(r"-?[0-9]+", value) is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


BOOKING_SELECT = (
    "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, "
    "b.play_date, b.start_hour, b.hours, b.amount, b.status "
    "FROM bookings AS b JOIN courts AS c ON c.id = b.court_id"
)


def booking_by_id(booking_id):
    return get_db().execute(
        BOOKING_SELECT + " WHERE b.id = ?",
        (booking_id,),
    ).fetchone()


@app.post("/api/auth/register")
def register():
    data, error = json_object()
    if error is not None:
        return error

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    errors = {}

    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 60:
        errors["name"] = "Name must be 2 to 60 characters"
    else:
        name = name.strip()
    if isinstance(email, str):
        email = email.strip().lower()
    if not isinstance(email, str) or len(email) > 254 or re.fullmatch(
        r"[^.\s@]+(?:\.[^.\s@]+)*@"
        r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
        r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+",
        email,
    ) is None:
        errors["email"] = "Enter a valid email address"
    if not isinstance(password, str) or (
        len(password) < 8
        or not any(character.isalpha() for character in password)
        or not any(character.isdigit() for character in password)
    ):
        errors["password"] = "Password needs 8 characters, a letter and a digit"
    if errors:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'customer')",
            (name, email, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        if "users.email" in str(exc):
            return jsonify({"error": "Email already registered"}), 409
        raise

    user = db.execute(
        "SELECT id, name, email, role FROM users WHERE id = ?",
        (cursor.lastrowid,),
    ).fetchone()
    session.clear()
    session["user_id"] = user["id"]
    return jsonify({"user": dict(user)}), 201


@app.post("/api/auth/login")
def login():
    data, error = json_object()
    if error is not None:
        return error
    errors = {}
    if not isinstance(data.get("email"), str):
        errors["email"] = "Email must be a string"
    if not isinstance(data.get("password"), str):
        errors["password"] = "Password must be a string"
    if errors:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    email = data["email"].strip().lower()
    user = get_db().execute(
        "SELECT id, name, email, role, password_hash FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    if user is None or not check_password_hash(user["password_hash"], data["password"]):
        return jsonify({"error": "Invalid email or password"}), 401

    session.clear()
    session["user_id"] = user["id"]
    return jsonify({"user": {key: user[key] for key in ("id", "name", "email", "role")}})


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({"status": "logged out"})


@app.get("/api/auth/me")
@login_required
def me():
    return jsonify({"user": dict(g.current_user)})


@app.get("/api/quote")
def quote():
    court_id = query_integer(request.args.get("court_id"))
    play_date = request.args.get("date")
    start_hour = query_integer(request.args.get("start_hour"))
    hours = query_integer(request.args.get("hours"))
    errors = booking_validation_errors(court_id, play_date, start_hour, hours)
    if errors:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    court_row = active_court(court_id)
    if court_row is None:
        return jsonify({"error": "Court not found"}), 404
    breakdown = pricing.quote(court_row["price_per_hour"], play_date, start_hour, hours)
    return jsonify({
        "court_id": court_id,
        "date": play_date,
        "start_hour": start_hour,
        "hours": hours,
        "lines": [{"hour": line["hour"], "rate": line["rate"]} for line in breakdown["lines"]],
        "subtotal": breakdown["subtotal"],
        "gst": breakdown["gst"],
        "total": breakdown["total"],
    })


@app.post("/api/bookings")
@login_required
def create_booking():
    data, error = json_object()
    if error is not None:
        return error

    court_id = data.get("court_id")
    play_date = data.get("date")
    start_hour = data.get("start_hour")
    hours = data.get("hours")
    errors = booking_validation_errors(court_id, play_date, start_hour, hours)
    if errors:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        court_row = active_court(court_id)
        if court_row is None:
            db.rollback()
            return jsonify({"error": "Court not found"}), 404

        conflict = db.execute(
            "SELECT 1 FROM bookings WHERE court_id = ? AND play_date = ? "
            "AND status = 'booked' AND start_hour < ? "
            "AND start_hour + hours > ? LIMIT 1",
            (court_id, play_date, start_hour + hours, start_hour),
        ).fetchone()
        if conflict is not None:
            db.rollback()
            return jsonify({"error": "Slot already booked"}), 409

        amount = pricing.quote(court_row["price_per_hour"], play_date, start_hour, hours)["total"]
        cursor = db.execute(
            "INSERT INTO bookings (user_id, court_id, play_date, start_hour, hours, amount) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (g.current_user["id"], court_id, play_date, start_hour, hours, amount),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return jsonify(dict(booking_by_id(cursor.lastrowid))), 201


@app.get("/api/bookings/mine")
@login_required
def my_bookings():
    rows = get_db().execute(
        BOOKING_SELECT + " WHERE b.user_id = ? ORDER BY b.play_date, b.start_hour, b.id",
        (g.current_user["id"],),
    ).fetchall()
    return jsonify({"count": len(rows), "bookings": [dict(row) for row in rows]})


@app.post("/api/bookings/<int(signed=True):booking_id>/cancel")
@login_required
def cancel_booking(booking_id):
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        booking = booking_by_id(booking_id)
        if booking is None:
            db.rollback()
            return jsonify({"error": "Booking not found"}), 404
        if booking["user_id"] != g.current_user["id"] and g.current_user["role"] != "staff":
            db.rollback()
            return jsonify({"error": "Not your booking"}), 403
        if booking["status"] == "cancelled":
            db.rollback()
            return jsonify({"error": "Booking already cancelled"}), 409

        db.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return jsonify(dict(booking_by_id(booking_id)))


@app.get("/api/admin/bookings")
@staff_required
def staff_bookings():
    play_date = request.args.get("date")
    message = date_error(play_date)
    if message is not None:
        return jsonify({"error": "Validation failed", "details": {"date": message}}), 400

    rows = get_db().execute(
        "SELECT b.id, b.user_id, b.court_id, c.name AS court_name, "
        "b.play_date, b.start_hour, b.hours, b.amount, b.status, "
        "u.name AS customer_name FROM bookings AS b "
        "JOIN courts AS c ON c.id = b.court_id "
        "JOIN users AS u ON u.id = b.user_id "
        "WHERE b.play_date = ? ORDER BY b.court_id, b.start_hour, b.id",
        (play_date,),
    ).fetchall()
    return jsonify({"count": len(rows), "bookings": [dict(row) for row in rows]})


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "env": app.config["APP_ENV"]})


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/courts")
def courts():
    sport = request.args.get("sport")
    sql = "SELECT id, name, sport, price_per_hour FROM courts WHERE is_active = 1"
    parameters = ()
    if sport is not None:
        sql += " AND lower(sport) = lower(?)"
        parameters = (sport,)
    sql += " ORDER BY id"
    rows = get_db().execute(sql, parameters).fetchall()
    return jsonify({"count": len(rows), "courts": [dict(row) for row in rows]})


@app.get("/api/courts/<int(signed=True):court_id>")
def court(court_id):
    row = active_court(court_id)
    if row is None:
        return jsonify({"error": "Court not found"}), 404
    return jsonify(dict(row))


@app.get("/api/courts/<int(signed=True):court_id>/slots")
def court_slots(court_id):
    if active_court(court_id) is None:
        return jsonify({"error": "Court not found"}), 404

    requested_date = request.args.get("date")
    message = date_error(requested_date)
    if message is not None:
        return jsonify({"error": "Validation failed", "details": {"date": message}}), 400

    rows = get_db().execute(
        "SELECT start_hour, hours FROM bookings "
        "WHERE court_id = ? AND play_date = ? AND status = 'booked'",
        (court_id, requested_date),
    ).fetchall()
    occupied = set()
    for row in rows:
        occupied.update(range(row["start_hour"], row["start_hour"] + row["hours"]))
    slots = [
        {"hour": hour, "available": hour not in occupied}
        for hour in range(6, 22)
    ]
    return jsonify({"court_id": court_id, "date": requested_date, "slots": slots})


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({"error": "Method not allowed"}), 405


@app.errorhandler(500)
def internal_server_error(error):
    return jsonify({"error": "Internal server error"}), 500


if not Path(app.config["DATABASE_PATH"]).exists():
    with app.app_context():
        init_db()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

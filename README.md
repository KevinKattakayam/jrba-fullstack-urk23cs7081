# Aadukalam Sports Arena

A fictional educational assessment demonstration built with Flask and SQLite for browsing sports courts, checking availability, and managing bookings.

**Live application:** [https://jrba-fullstack-urk23cs7081.onrender.com](https://jrba-fullstack-urk23cs7081.onrender.com)

## Requirements

- Python 3.12 or newer
- Node.js 22 or newer for JavaScript tests

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000/`. The application creates and seeds `arena.db` if it does not exist. It does not reset an existing database on startup.
The seeded accounts and passwords are assessment-only sample credentials.

Environment variables are read from the process environment. `.env.example` is a reference; Flask does not load `.env` files in this project.

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | Set to `production` for production cookie settings. |
| `SECRET_KEY` | `dev-only-secret` in development | Signs Flask sessions. Set a private, non-default value in production. |
| `DATABASE_PATH` | `arena.db` | SQLite database file path. |

For a local configuration, export the values you need before starting the app:

```bash
export APP_ENV=development
export SECRET_KEY=dev-only-secret
export DATABASE_PATH=arena.db
python app.py
```

## API

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/` | Public | Booking page. |
| GET | `/api/health` | Public | Health and environment. |
| GET | `/api/courts` | Public | Active courts; optional `sport` filter. |
| GET | `/api/courts/<id>` | Public | Active court details. |
| GET | `/api/courts/<id>/slots?date=YYYY-MM-DD` | Public | Hourly availability. |
| GET | `/api/quote?court_id=&date=&start_hour=&hours=` | Public | Price breakdown for a court and time. |
| POST | `/api/auth/register` | Public | Register and start a session. |
| POST | `/api/auth/login` | Public | Log in. |
| POST | `/api/auth/logout` | Public | Clear the current session. |
| GET | `/api/auth/me` | Logged in | Current user. |
| POST | `/api/bookings` | Logged in | Create a booking. |
| GET | `/api/bookings/mine` | Logged in | List personal bookings. |
| POST | `/api/bookings/<id>/cancel` | Owner or staff | Cancel a booking. |
| GET | `/api/admin/bookings?date=YYYY-MM-DD` | Staff | List bookings for a date. |

## Tests

Run the completed test suites with:

```bash
python -m pytest -v
node --test tests/quote.test.js
node tests/quote.test.js
```

The suites pass 31 Python tests and 9 individual JavaScript tests locally.

## Render deployment settings

| Setting | Value |
| --- | --- |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn app:app` |

Set `APP_ENV=production`, set a private `SECRET_KEY` in Render's environment settings, and choose a `DATABASE_PATH`. Do not commit a production secret.

Render Free web services use ephemeral local storage. A local SQLite database on a Free service can be lost when the service restarts, redeploys, or spins down. This project has not been deployed yet.

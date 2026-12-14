-- AI-assisted schema: review the table definitions and constraints before submission.
DROP TABLE IF EXISTS bookings;
DROP TABLE IF EXISTS courts;
DROP TABLE IF EXISTS users;

-- AI-assisted connection setting: foreign keys are enabled for this connection.
PRAGMA foreign_keys = ON;

-- AI-assisted users table.
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer'
        CHECK (role IN ('customer', 'staff'))
);

-- AI-assisted courts table.
CREATE TABLE courts (
    id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    name TEXT NOT NULL UNIQUE,
    sport TEXT NOT NULL
        CHECK (sport IN ('Football', 'Badminton', 'Cricket')),
    price_per_hour INTEGER NOT NULL
        CHECK (typeof(price_per_hour) = 'integer' AND price_per_hour > 0),
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1))
);

-- AI-assisted bookings table.
CREATE TABLE bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id),
    court_id INTEGER NOT NULL REFERENCES courts(id),
    play_date TEXT NOT NULL
        CHECK (
            play_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
            AND substr(play_date, 1, 4) <> '0000'
            AND date(play_date, '+0 days') IS NOT NULL
            AND date(play_date, '+0 days') = play_date
        ),
    start_hour INTEGER NOT NULL
        CHECK (typeof(start_hour) = 'integer' AND start_hour BETWEEN 6 AND 21),
    hours INTEGER NOT NULL
        CHECK (typeof(hours) = 'integer' AND hours BETWEEN 1 AND 3),
    amount INTEGER NOT NULL
        CHECK (typeof(amount) = 'integer' AND amount > 0),
    status TEXT NOT NULL DEFAULT 'booked'
        CHECK (status IN ('booked', 'cancelled')),
    CHECK (start_hour + hours <= 22)
);

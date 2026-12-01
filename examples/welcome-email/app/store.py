"""Database tables: users, the outbox (our queue) and the sent-email log."""
import sqlite3


def connect(path="app.db"):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        email TEXT UNIQUE NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS outbox (
        id INTEGER PRIMARY KEY,
        idempotency_key TEXT UNIQUE NOT NULL,
        to_addr TEXT NOT NULL,
        template TEXT NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        next_try_at REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'pending')""")
    db.execute("""CREATE TABLE IF NOT EXISTS sent_log (
        idempotency_key TEXT PRIMARY KEY,
        sent_at REAL NOT NULL)""")
    return db

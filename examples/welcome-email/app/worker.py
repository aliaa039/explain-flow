"""The background worker: reads the outbox and sends the emails."""
import time

from mailer import PermanentError, TemporaryError

MAX_ATTEMPTS = 5
BASE_DELAY = 2  # seconds; doubles after every failed try


def claim_batch(db, now, limit=10):
    return db.execute(
        "SELECT id, idempotency_key, to_addr, template, attempts FROM outbox "
        "WHERE status = 'pending' AND next_try_at <= ? ORDER BY id LIMIT ?",
        (now, limit),
    ).fetchall()


def process(db, mailer, row, now):
    msg_id, key, to_addr, template, attempts = row

    # Already sent? Then this is a repeat, so skip it.
    if db.execute("SELECT 1 FROM sent_log WHERE idempotency_key = ?", (key,)).fetchone():
        with db:
            db.execute("UPDATE outbox SET status = 'sent' WHERE id = ?", (msg_id,))
        return "duplicate"

    try:
        mailer.send(to_addr, template)
    except TemporaryError:
        attempts += 1
        with db:
            if attempts >= MAX_ATTEMPTS:
                db.execute("UPDATE outbox SET status = 'dead', attempts = ? WHERE id = ?",
                           (attempts, msg_id))
                return "dead"
            delay = BASE_DELAY * 2 ** attempts
            db.execute("UPDATE outbox SET attempts = ?, next_try_at = ? WHERE id = ?",
                       (attempts, now + delay, msg_id))
        return "retry"
    except PermanentError:
        with db:
            db.execute("UPDATE outbox SET status = 'dead' WHERE id = ?", (msg_id,))
        return "dead"

    with db:
        db.execute("INSERT INTO sent_log (idempotency_key, sent_at) VALUES (?, ?)", (key, now))
        db.execute("UPDATE outbox SET status = 'sent' WHERE id = ?", (msg_id,))
    return "sent"


def run_once(db, mailer, now=None):
    now = time.time() if now is None else now
    return [process(db, mailer, row, now) for row in claim_batch(db, now)]


def run_forever(db, mailer, poll_seconds=1):
    while True:
        run_once(db, mailer)
        time.sleep(poll_seconds)

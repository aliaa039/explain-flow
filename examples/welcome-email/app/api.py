"""The sign-up endpoint: saves the user and asks for a welcome email."""


def sign_up(db, email):
    email = email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("invalid email address")

    # One transaction: the user row and the outbox row are saved together,
    # or neither is saved.
    with db:
        cur = db.execute("INSERT INTO users (email) VALUES (?)", (email,))
        user_id = cur.lastrowid
        db.execute(
            "INSERT INTO outbox (idempotency_key, to_addr, template) VALUES (?, ?, ?)",
            (f"welcome-{user_id}", email, "welcome"),
        )
    return user_id

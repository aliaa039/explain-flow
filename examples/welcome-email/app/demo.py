"""Run the whole flow once: sign up, then let the worker send (with two timeouts)."""
from api import sign_up
from mailer import FakeMailer
from store import connect
from worker import run_once

db = connect(":memory:")
mailer = FakeMailer(fail_times=2)
sign_up(db, "Ada@Example.com")

clock = 0
for _ in range(4):
    print(f"t={clock:>3}s", run_once(db, mailer, now=clock))
    clock += 10
print("sent:", mailer.sent)

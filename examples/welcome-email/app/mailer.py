"""A fake email provider (stands in for SES, SendGrid, Mailgun...)."""


class TemporaryError(Exception):
    """The provider is busy or unreachable. Trying again later may work."""


class PermanentError(Exception):
    """The provider rejected this email. Trying again will never work."""


TEMPLATES = {"welcome": ("Welcome!", "Thanks for signing up.")}


class FakeMailer:
    def __init__(self, fail_times=0):
        self.fail_times = fail_times  # how many sends time out before one works
        self.sent = []

    def send(self, to_addr, template):
        if template not in TEMPLATES:
            raise PermanentError(f"unknown template {template!r}")
        if self.fail_times > 0:
            self.fail_times -= 1
            raise TemporaryError("provider timed out")
        subject, _body = TEMPLATES[template]
        self.sent.append((to_addr, subject))

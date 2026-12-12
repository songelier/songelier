"""The HTTP API seam: links mailed to Members, and confirming the address they
are mailed to."""

import smtplib
import socketserver
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from email.message import EmailMessage

import pytest
from conftest import (
    BASE_URL,
    PASSWORD,
    log_in,
    make_link,
    other_device,
    use_link,
)
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from songelier import mail
from songelier.app import create_app
from songelier.auth import MAIL_WINDOW
from songelier.members import create_member
from songelier.models import EmailConfirmation, Job, MailRequest, PasswordLink, utcnow
from songelier.settings import MailSettings, Settings, SettingsError

ADDRESS = "https://music.example.com"
MAIL = MailSettings(
    host="mail.example.com",
    sender="Songelier <music@example.com>",
    username="music",
    password="smtp-secret",
)


@pytest.fixture
def settings(settings: Settings) -> Settings:
    """An instance that can send mail."""
    return replace(settings, mail=MAIL, public_address=ADDRESS)


class Outbox(list[tuple[str, str, str]]):
    """The mails sent: to whom, the subject and the text."""

    failure: Exception | None = None

    def deliver(self, _settings: MailSettings, message: EmailMessage, to: str) -> None:
        if self.failure:
            raise self.failure
        assert message["To"] == to
        self.append((to, message["Subject"], message.get_content()))

    def link(self) -> str:
        """The link in the newest mail, as it is on this instance."""
        (line,) = [w for w in self[-1][2].split() if w.startswith("http")]
        assert line.startswith(ADDRESS + "/")
        return line.removeprefix(ADDRESS)


@pytest.fixture(autouse=True)
def outbox(monkeypatch: pytest.MonkeyPatch) -> Outbox:
    box = Outbox()
    monkeypatch.setattr(mail, "deliver", box.deliver)
    return box


def browser(client: TestClient) -> TestClient:
    return TestClient(client.app, base_url=BASE_URL)


def forgot(
    client: TestClient, username: str, host: str = "testserver"
) -> tuple[int, object]:
    response = browser(client).post(
        "/api/password-links/request",
        json={"username": username},
        headers={"Host": host},
    )
    return response.status_code, response.json()


def save_email(client: TestClient, email: str | None) -> dict:
    response = client.put(
        "/api/me/email", json={"current_password": PASSWORD, "email": email}
    )
    assert response.status_code == 200, response.text
    return response.json()


def confirm(client: TestClient, link: str) -> int:
    page, _, token = link.partition("#")
    assert page == "/confirm-email"
    return client.post("/api/me/email/confirm", json={"token": token}).status_code


def with_confirmed_email(client: TestClient, outbox: Outbox, email: str) -> None:
    save_email(client, email)
    assert client.post("/api/me/email/send-confirmation").status_code == 204
    assert confirm(client, outbox.link()) == 200
    outbox.clear()


def row(admin: TestClient, username: str) -> dict:
    listed = admin.get("/api/members").json()["members"]
    return next(m for m in listed if m["username"] == username)


def test_a_member_confirms_their_address(michael: TestClient, outbox: Outbox) -> None:
    assert save_email(michael, "m@example.com")["email_confirmed"] is False

    assert michael.post("/api/me/email/send-confirmation").status_code == 204

    ((to, subject, text),) = outbox
    assert (to, subject) == (
        "m@example.com",
        "Confirm your email address for Songelier",
    )
    assert "Hello michael" in text
    assert confirm(michael, outbox.link()) == 200
    assert michael.get("/api/me").json()["email_confirmed"] is True
    assert row(michael, "michael")["email_confirmed"] is True
    # Once is enough.
    assert confirm(michael, outbox.link()) == 404
    assert michael.post("/api/me/email/send-confirmation").status_code == 400
    # Saving the same address again changes nothing.
    assert save_email(michael, "m@example.com")["email_confirmed"] is True


def test_only_the_member_confirms_their_address(
    michael: TestClient, outbox: Outbox
) -> None:
    """With a typing mistake, the link reaches a stranger."""
    mette = other_device(michael, "mette")
    save_email(mette, "typo@example.com")
    mette.post("/api/me/email/send-confirmation")

    assert confirm(browser(michael), outbox.link()) == 401
    assert confirm(michael, outbox.link()) == 404
    assert row(michael, "mette")["email_confirmed"] is False
    assert confirm(mette, outbox.link()) == 200


def test_a_confirmation_ends_when_the_address_changes_or_after_a_day(
    michael: TestClient, outbox: Outbox
) -> None:
    mette = other_device(michael, "mette")

    def asks() -> str:
        assert mette.post("/api/me/email/send-confirmation").status_code == 204
        return outbox.link()

    save_email(mette, "first@example.com")
    first = asks()
    save_email(mette, "second@example.com")
    assert confirm(mette, first) == 404

    second = asks()
    michael.patch(
        f"/api/members/{row(michael, 'mette')['id']}", json={"email": "3@example.com"}
    )
    assert confirm(mette, second) == 404

    third = asks()
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(EmailConfirmation).values(expires_at=utcnow()))
        db.commit()
    assert confirm(mette, third) == 404

    assert confirm(mette, asks()) == 200
    assert save_email(mette, "other@example.com")["email_confirmed"] is False


def test_a_member_who_forgot_their_password_gets_a_link(
    michael: TestClient, outbox: Outbox
) -> None:
    mette = other_device(michael, "mette")
    with_confirmed_email(mette, outbox, "mette@example.com")

    # Whatever address the request claims to be for.
    assert forgot(michael, " METTE ", host="evil.example") == (202, None)

    ((to, subject, text),) = outbox
    assert (to, subject) == ("mette@example.com", "Choose a new password for Songelier")
    assert "evil" not in text
    log_in(browser(michael), "mette")  # nothing changes until it is used
    assert use_link(browser(michael), outbox.link(), "my new secret").status_code == 200
    log_in(browser(michael), "mette", "my new secret")
    assert row(michael, "mette")["email_confirmed"] is True


def test_nobody_else_gets_one_and_the_answer_is_the_same(
    michael: TestClient, outbox: Outbox
) -> None:
    save_email(michael, "unconfirmed@example.com")
    michael.post("/api/members", json={"username": "anna", "email": "a@example.com"})

    for username in ("michael", "mette", "anna", "nobody", ""):
        assert forgot(michael, username) == (202, None)

    assert outbox == []


def test_the_answer_does_not_wait_for_the_mail(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, outbox: Outbox
) -> None:
    """The time it takes would tell who is a Member."""
    sending, done = threading.Event(), threading.Event()

    def slow(*mail: object) -> None:
        sending.set()
        assert done.wait(10)

    app = create_app(replace(settings, run_jobs_inline=False))
    with TestClient(app, base_url=BASE_URL) as client:
        with Session(app.state.engine) as db:
            member = create_member(db, "anna", PASSWORD, email="a@example.com")
            member.email_confirmed = True
            db.commit()
        monkeypatch.setattr(mail, "deliver", slow)

        for _ in range(2):  # nor does the next request
            assert forgot(client, "anna") == (202, None)
        assert sending.wait(10)
        # And writing to the database isn't held up meanwhile.
        log_in(client, "anna")
        done.set()


def test_mails_are_limited_per_username_and_per_client(
    michael: TestClient, outbox: Outbox
) -> None:
    with_confirmed_email(michael, outbox, "m@example.com")

    # Alike for a name that doesn't exist.
    for username in ("Michael", "nobody"):
        answers = [forgot(michael, username)[0] for _ in range(7)]
        assert answers == [202] * 5 + [429] * 2
    assert len(outbox) == 5
    assert use_link(browser(michael), outbox.link()).status_code == 200

    answers = [forgot(michael, f"name{n}")[0] for n in range(12)]
    assert answers == [202] * 10 + [429] * 2

    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(MailRequest).values(at=utcnow() - MAIL_WINDOW))
        db.commit()
    assert forgot(michael, "michael")[0] == 202


def test_confirmation_mails_are_limited_on_their_own(
    michael: TestClient, outbox: Outbox
) -> None:
    for _ in range(6):  # by a stranger
        forgot(michael, "michael")
    save_email(michael, "m@example.com")

    answers = [
        michael.post("/api/me/email/send-confirmation").status_code for _ in range(6)
    ]

    assert answers == [204] * 5 + [429]
    assert confirm(michael, outbox.link()) == 200


def test_an_invite_is_mailed_and_confirms_the_address(
    michael: TestClient, outbox: Outbox
) -> None:
    made = michael.post(
        "/api/members",
        json={"username": "anna", "email": "anna@example.com", "send": True},
    ).json()

    assert (made["link"], made["mailed_to"]) == (None, "anna@example.com")
    assert made["mail_problem"] is None
    ((to, subject, _),) = outbox
    assert (to, subject) == ("anna@example.com", "Your invitation to Songelier")
    joined = use_link(browser(michael), outbox.link())
    assert joined.json()["email_confirmed"] is True


def test_a_link_passed_on_by_hand_confirms_nothing(
    michael: TestClient, outbox: Outbox
) -> None:
    body = {"username": "anna", "email": "anna@example.com"}
    made = michael.post("/api/members", json=body).json()
    assert outbox == []
    joined = use_link(browser(michael), made["link"])
    assert joined.json()["email_confirmed"] is False

    # Nor does a mailed one, once the address is another.
    body = {"username": "oscar", "email": "oscar@example.com", "send": True}
    oscar = michael.post("/api/members", json=body).json()["member"]["id"]
    michael.patch(f"/api/members/{oscar}", json={"email": "new@example.com"})
    joined = use_link(browser(michael), outbox.link())
    assert joined.json()["email_confirmed"] is False


def test_an_admin_mails_a_reset_only_to_a_confirmed_address(
    michael: TestClient, outbox: Outbox
) -> None:
    mette = other_device(michael, "mette")
    save_email(mette, "mette@example.com")
    url = f"/api/members/{row(michael, 'mette')['id']}/link"

    made = michael.post(url, json={"send": True}).json()
    assert outbox == []
    assert made["link"] is not None
    assert made["mail_problem"] == "They have no confirmed email address."

    with_confirmed_email(mette, outbox, "mette@example.org")
    made = michael.post(url, json={"send": True}).json()
    assert (made["link"], made["mailed_to"]) == (None, "mette@example.org")
    assert use_link(browser(michael), outbox.link()).status_code == 200


def test_logging_them_out_everywhere_stops_mail_to_the_address(
    michael: TestClient, outbox: Outbox
) -> None:
    """Whoever took over the account may have the mailbox."""
    mette = other_device(michael, "mette")
    with_confirmed_email(mette, outbox, "thief@example.com")

    url = f"/api/members/{row(michael, 'mette')['id']}/link"
    made = michael.post(url, json={"send": True, "log_out": True}).json()

    assert made["link"] is not None
    forgot(michael, "mette")
    assert outbox == []
    assert use_link(browser(michael), made["link"]).json()["email_confirmed"] is False


def test_an_admin_hears_why_a_mail_failed_and_gets_the_link(
    michael: TestClient, outbox: Outbox, caplog: pytest.LogCaptureFixture
) -> None:
    outbox.failure = smtplib.SMTPAuthenticationError(535, b"bad smtp-secret")

    made = michael.post(
        "/api/members", json={"username": "anna", "email": "a@example.com", "send": 1}
    ).json()

    assert made["mailed_to"] is None
    assert made["mail_problem"] == "The mail server refused Songelier's login."
    assert "SMTPAuthenticationError 535" in caplog.text
    for secret in ("smtp-secret", "a@example.com", made["link"].partition("#")[2]):
        assert secret not in caplog.text
    joined = use_link(browser(michael), made["link"])
    assert joined.json()["email_confirmed"] is False


def test_a_member_hears_why_a_confirmation_failed(
    michael: TestClient, outbox: Outbox
) -> None:
    save_email(michael, "m@example.com")
    outbox.failure = ConnectionRefusedError("no")

    answer = michael.post("/api/me/email/send-confirmation")

    assert answer.status_code == 502
    assert answer.json()["detail"] == "The mail server can't be reached."


def test_nothing_readable_is_stored(michael: TestClient, outbox: Outbox) -> None:
    save_email(michael, "m@example.com")
    michael.post("/api/me/email/send-confirmation")
    token = outbox.link().partition("#")[2]
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        assert db.scalar(select(EmailConfirmation.token_hash)) != token
    confirm(michael, outbox.link())
    forgot(michael, "michael")
    token = outbox.link().partition("#")[2]
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        assert db.scalar(select(PasswordLink.token_hash)) != token
        assert db.scalars(select(Job)).all() == []


@pytest.mark.parametrize("email", ["a,b@example.com", "a@b.com,c@d.com", "<a@b.com>"])
def test_an_address_is_only_ever_one(michael: TestClient, email: str) -> None:
    answer = michael.put(
        "/api/me/email", json={"current_password": PASSWORD, "email": email}
    )

    assert answer.status_code == 400


class TestWithoutMail:
    """An instance without a mail server."""

    @pytest.fixture
    def settings(self, settings: Settings) -> Settings:
        return replace(settings, mail=None)

    def test_nothing_is_sent_and_admins_pass_links_on(
        self, michael: TestClient, outbox: Outbox
    ) -> None:
        assert browser(michael).get("/api/features").json() == {"mail": False}
        assert forgot(michael, "michael") == (
            400,
            {"detail": "Ask an Admin for a link to choose a password."},
        )
        save_email(michael, "m@example.com")
        assert michael.post("/api/me/email/send-confirmation").status_code == 400
        assert make_link(michael, "mette").startswith("/set-password#")
        assert outbox == []


def test_the_login_page_learns_that_there_is_mail(client: TestClient) -> None:
    assert client.get("/api/features").json() == {"mail": True}


# The connection to a real SMTP server.


@contextmanager
def smtp_server(features: str = "") -> Iterator[tuple[int, list[str]]]:
    """A minimal SMTP server: its port, and every line it was sent."""
    lines: list[str] = []

    class Handler(socketserver.StreamRequestHandler):
        def handle(self) -> None:
            def say(line: str) -> None:
                self.wfile.write(line.encode() + b"\r\n")

            say("220 ready")
            in_data = False
            for raw in self.rfile:
                line = raw.decode().rstrip("\r\n")
                lines.append(line)
                if in_data:
                    in_data = line != "."
                    if not in_data:
                        say("250 ok")
                elif line.upper().startswith("EHLO"):
                    say(f"250-hello\r\n250 {features or 'HELP'}")
                elif line.upper() == "DATA":
                    in_data = True
                    say("354 go on")
                elif line.upper() == "QUIT":
                    say("221 bye")
                    return
                else:
                    say("250 ok")

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield server.server_address[1], lines
        server.shutdown()


Send = Callable[[MailSettings], None]


@pytest.fixture
def send(monkeypatch: pytest.MonkeyPatch) -> Send:
    monkeypatch.undo()  # the outbox

    def send(settings: MailSettings) -> None:
        mailer = mail.Mailer(Settings(mail=settings, public_address=ADDRESS))
        mailer.send("anna@example.com", "Hello", "Open this:\n\nhttps://x#abc\n")

    return send


def test_a_mail_goes_through_the_mail_server(send: Send) -> None:
    with smtp_server() as (port, lines):
        send(MailSettings("127.0.0.1", "S <m@example.com>", port, "none"))

    assert lines[0] == "ehlo example.com"  # not this computer's name
    assert any(line.lower().startswith("rcpt to:<anna@example.com>") for line in lines)
    assert "From: S <m@example.com>" in lines
    assert "https://x#abc" in lines


def test_without_encryption_the_password_is_not_sent(send: Send) -> None:
    """A server that doesn't offer it, or someone in between who hides it."""
    with (
        smtp_server("AUTH PLAIN LOGIN") as (port, lines),
        pytest.raises(mail.MailError, match="support"),
    ):
        send(replace(MAIL, host="127.0.0.1", port=port))

    assert not any("auth" in line.lower() for line in lines)
    assert not any("DATA" in line.upper() for line in lines)


def test_a_server_that_hangs_up_is_unreachable(send: Send) -> None:
    started = time.monotonic()
    with pytest.raises(mail.MailError, match="can't be reached"):
        send(MailSettings("127.0.0.1", "m@example.com", 1, "none"))
    assert time.monotonic() - started < 5


# The settings.


def from_env(monkeypatch: pytest.MonkeyPatch, **values: str) -> Settings:
    for name, value in values.items():
        monkeypatch.setenv(f"SONGELIER_{name}", value)
    return Settings.from_env()


def test_mail_settings_come_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Settings.from_env().mail is None

    settings = from_env(
        monkeypatch,
        SMTP_HOST="mail.example.com",
        SMTP_USERNAME="music",
        SMTP_PASSWORD="smtp-secret",
        MAIL_FROM="Songelier <music@example.com>",
        PUBLIC_ADDRESS=ADDRESS + "/",
    )

    assert settings.mail == replace(MAIL, port=587, security="starttls")
    assert settings.public_address == ADDRESS
    assert "smtp-secret" not in repr(settings)
    tls = from_env(monkeypatch, SMTP_SECURITY="tls").mail
    assert tls is not None
    assert tls.port == 465


@pytest.mark.parametrize(
    ("change", "complaint"),
    [
        ({"MAIL_FROM": ""}, "needs SONGELIER_MAIL_FROM"),
        ({"PUBLIC_ADDRESS": ""}, "SONGELIER_PUBLIC_ADDRESS for the links"),
        ({"PUBLIC_ADDRESS": "music.example.com"}, "must start with https"),
        ({"MAIL_FROM": "Songelier"}, "must be an email address"),
        ({"SMTP_SECURITY": "ssl"}, "must be starttls, tls or none"),
        ({"SMTP_SECURITY": "none", "SMTP_USERNAME": "music"}, "encrypted connection"),
    ],
)
def test_half_the_mail_settings_are_refused(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, str], complaint: str
) -> None:
    whole = {
        "SMTP_HOST": "mail.example.com",
        "MAIL_FROM": "music@example.com",
        "PUBLIC_ADDRESS": ADDRESS,
    }
    with pytest.raises(SettingsError, match=complaint):
        from_env(monkeypatch, **{**whole, **change})

"""The connection to a mail server, and the settings for it."""

import socketserver
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace

import pytest
from conftest import MAIL, MAIL_ADDRESS

from songelier import mail
from songelier.settings import MailSettings, Settings, SettingsError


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
def send() -> Send:
    def send(settings: MailSettings) -> None:
        mailer = mail.Mailer(Settings(mail=settings, public_address=MAIL_ADDRESS))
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
        PUBLIC_ADDRESS=MAIL_ADDRESS + "/",
    )

    assert settings.mail == replace(MAIL, port=587, security="starttls")
    assert settings.public_address == MAIL_ADDRESS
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
        "PUBLIC_ADDRESS": MAIL_ADDRESS,
    }
    with pytest.raises(SettingsError, match=complaint):
        from_env(monkeypatch, **{**whole, **change})

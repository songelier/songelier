"""Sending email, through the SMTP server in the settings (ADR-0009).

Only for getting into an account: links and codes. Without a mail server
nothing is sent, and Admins pass links on themselves. Nothing here logs a mail
or its address.
"""

import logging
import smtplib
import ssl
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from email.errors import MessageError
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from typing import Annotated

from fastapi import Depends, Request

from songelier.models import utcnow
from songelier.settings import MailSettings, Settings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20


class MailError(Exception):
    """A mail that couldn't be sent; the message says why, for people."""


def _reason(error: Exception) -> str:
    match error:
        case ssl.SSLError():
            return "The connection to the mail server isn't secure."
        case smtplib.SMTPAuthenticationError():
            return "The mail server refused Songelier's login."
        case smtplib.SMTPNotSupportedError():
            return "The mail server doesn't support what the settings ask for."
        case smtplib.SMTPServerDisconnected() | smtplib.SMTPConnectError():
            return "The mail server can't be reached."
        case smtplib.SMTPRecipientsRefused():
            return "The mail server refused the address."
        case smtplib.SMTPException():
            return "The mail server didn't accept the mail."
        case OSError():  # which the ones above are too
            return "The mail server can't be reached."
    return "A mail can't be sent to this address."


def deliver(settings: MailSettings, message: EmailMessage, to: str) -> None:
    """Hand the mail to the mail server."""
    context = ssl.create_default_context()  # checks the server's certificate
    # How we introduce ourselves; by default it would be the computer's name.
    name = settings.sender_domain
    server: smtplib.SMTP
    host, port = settings.host, settings.port
    if settings.security == "tls":
        server = smtplib.SMTP_SSL(
            host, port, name, timeout=TIMEOUT_SECONDS, context=context
        )
    else:
        server = smtplib.SMTP(host, port, name, timeout=TIMEOUT_SECONDS)
    with server:
        if settings.security == "starttls":
            server.starttls(context=context)
        if settings.username:
            server.login(settings.username, settings.password)
        server.send_message(message, to_addrs=[to])


class Mailer:
    """Sends mails, at once or in the background."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings.mail
        self.address = settings.public_address or ""
        self._inline = settings.run_jobs_inline
        # One at a time: a slow mail server shouldn't take up more.
        self._background = ThreadPoolExecutor(1, thread_name_prefix="mail")

    @property
    def on(self) -> bool:
        return self.settings is not None

    def send(self, to: str, subject: str, text: str) -> None:
        """Send a mail, or raise MailError."""
        if self.settings is None:
            raise MailError("This Songelier has no mail server.")
        try:
            message = EmailMessage()
            message["Subject"] = subject
            message["From"] = self.settings.sender
            message["To"] = Address(addr_spec=to)
            message["Date"] = format_datetime(utcnow())
            message["Message-ID"] = make_msgid(domain=self.settings.sender_domain)
            message["Auto-Submitted"] = "auto-generated"
            message.set_content(text)
            deliver(self.settings, message, to)
        except (OSError, ValueError, IndexError, MessageError) as error:
            # Not the server's own words, which may repeat what it was sent.
            code = getattr(error, "smtp_code", None)
            logger.warning("A mail failed: %s %s", type(error).__name__, code or "")
            raise MailError(_reason(error)) from None

    def later(self, work: Callable[[], None]) -> None:
        """Do this in the background. It isn't a job in the database, which
        would wait for a long Import, and keep what's in the mail."""

        def safely() -> None:
            try:
                work()
            except MailError:
                pass  # in the log already
            except Exception:
                logger.exception("Sending a mail went wrong")

        if self._inline:
            safely()
        else:
            self._background.submit(safely)

    def stop(self) -> None:
        self._background.shutdown(wait=False, cancel_futures=True)


def get_mailer(request: Request) -> Mailer:
    return request.app.state.mailer


MailerDep = Annotated[Mailer, Depends(get_mailer)]

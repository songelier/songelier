"""The HTTP API seam of an instance that sends mail: codes for logging in and
for confirming an address, and links for choosing a password."""

import re
import smtplib
import threading
from dataclasses import replace
from datetime import datetime
from email.message import EmailMessage

import pytest
from conftest import (
    BASE_URL,
    MAIL,
    MAIL_ADDRESS,
    PASSWORD,
    AddMember,
    log_in,
    make_link,
    use_link,
)
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from songelier import mail
from songelier.app import create_app
from songelier.people.limits import DAY
from songelier.people.members import create_member
from songelier.people.tokens import hash_token
from songelier.settings import MailSettings, Settings
from songelier.storage.models import Job, MailedCode, MailRequest, PasswordLink, utcnow


@pytest.fixture
def settings(settings: Settings) -> Settings:
    """An instance that can send mail."""
    return replace(settings, mail=MAIL, public_address=MAIL_ADDRESS)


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
        assert line.startswith(MAIL_ADDRESS + "/")
        return line.removeprefix(MAIL_ADDRESS)

    def code(self) -> str:
        """The code in the newest mail, which starts with it."""
        found = re.match(r"(\d{6}) is ", self[-1][2])
        assert found, self[-1]
        return found[1]


@pytest.fixture(autouse=True)
def outbox(monkeypatch: pytest.MonkeyPatch) -> Outbox:
    box = Outbox()
    monkeypatch.setattr(mail, "deliver", box.deliver)
    return box


def browser(client: TestClient) -> TestClient:
    return TestClient(client.app, base_url=BASE_URL)


def give_password(
    client: TestClient, username: str = "mette", password: str = PASSWORD
) -> Response:
    return client.post(
        "/api/session", json={"username": username, "password": password}
    )


def give_code(client: TestClient, asked: Response, code: str) -> Response:
    """Type in a code where logging in asked for one."""
    assert asked.status_code == 202, asked.text
    body = {"token": asked.json()["token"], "code": code}
    return client.post("/api/session/code", json=body)


def log_in_by_mail(
    client: TestClient, outbox: Outbox, username: str, password: str = PASSWORD
) -> TestClient:
    """Another browser, where the Member logged in. Leaves no mail behind."""
    device = browser(client)
    asked = give_password(device, username, password)
    logged_in = give_code(device, asked, outbox.code())
    assert logged_in.status_code == 200, logged_in.text
    outbox.pop()
    return device


@pytest.fixture
def michael(client: TestClient, add_member: AddMember, outbox: Outbox) -> TestClient:
    """A browser where michael, an Admin, is logged in (mette exists too)."""
    add_member("michael", email="michael@example.com")
    add_member("mette", email="mette@example.com")
    return log_in_by_mail(client, outbox, "michael")


def row(admin: TestClient, username: str) -> dict:
    listed = admin.get("/api/members").json()["members"]
    return next(m for m in listed if m["username"] == username)


def change(admin: TestClient, username: str, **changes: object) -> Response:
    url = f"/api/members/{row(admin, username)['id']}"
    return admin.patch(url, json=changes)


def expire_codes(client: TestClient) -> None:
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(MailedCode).values(expires_at=utcnow()))
        db.commit()


# Logging in.


def test_logging_in_takes_the_code_mailed_to_the_member(
    michael: TestClient, outbox: Outbox
) -> None:
    device = browser(michael)

    asked = give_password(device, " METTE ")

    assert asked.status_code == 202
    assert "set-cookie" not in asked.headers
    assert asked.json()["mailed_to"] == "m…@example.com"
    assert device.get("/api/me").status_code == 401
    ((to, subject, _),) = outbox
    assert (to, subject) == ("mette@example.com", "Your code to log in to Songelier")
    assert outbox.code() not in subject + asked.text

    code = outbox.code()
    logged_in = give_code(device, asked, f" {code[:3]} {code[3:]} ")  # as people type

    assert logged_in.status_code == 200
    assert logged_in.json()["username"] == "mette"
    # The address is right, so reset links can go there too.
    assert logged_in.json()["email_confirmed"] is True
    assert device.get("/api/me").status_code == 200


def test_a_wrong_password_sends_nothing(michael: TestClient, outbox: Outbox) -> None:
    for username in ("mette", "nobody"):
        refused = give_password(browser(michael), username, "a wrong one")
        assert refused.status_code == 401
        assert refused.json() == {"detail": "Wrong username or password."}
    assert outbox == []


def test_a_code_works_once(michael: TestClient, outbox: Outbox) -> None:
    asked = give_password(browser(michael))
    assert give_code(browser(michael), asked, outbox.code()).status_code == 200

    again = give_code(browser(michael), asked, outbox.code())

    assert again.status_code == 404
    assert again.json()["detail"] == "This code no longer works. Ask for a new one."


def test_a_code_only_works_in_the_browser_it_was_mailed_for(
    michael: TestClient, outbox: Outbox
) -> None:
    """Someone with the password can't use a code that they talk the Member
    into reading out from another login."""
    theirs = give_password(browser(michael))
    mine = give_password(browser(michael))

    assert give_code(browser(michael), theirs, outbox.code()).status_code == 400
    assert give_code(browser(michael), mine, outbox.code()).status_code == 200


def test_a_code_allows_five_tries(michael: TestClient, outbox: Outbox) -> None:
    asked = give_password(browser(michael))
    wrong = f"{(int(outbox.code()) + 1) % 1_000_000:06}"

    answers = [give_code(browser(michael), asked, wrong).status_code for _ in range(5)]

    assert answers == [400] * 4 + [404]
    assert give_code(browser(michael), asked, outbox.code()).status_code == 404


def test_a_code_works_for_ten_minutes(michael: TestClient, outbox: Outbox) -> None:
    asked = give_password(browser(michael))
    lasts = datetime.fromisoformat(asked.json()["expires_at"]) - utcnow()
    assert 9 * 60 < lasts.total_seconds() <= 10 * 60
    expire_codes(michael)

    assert give_code(browser(michael), asked, outbox.code()).status_code == 404


def test_codes_are_limited_per_member(michael: TestClient, outbox: Outbox) -> None:
    """So that someone with the password can't keep guessing."""
    answers = [give_password(browser(michael), "michael") for _ in range(20)]

    # The one that logged michael in counts too.
    assert [a.status_code for a in answers] == [202] * 19 + [429]
    assert "Choose a new password with a link" in answers[-1].json()["detail"]
    # Such a link still comes, and others aren't held up.
    assert forgot(michael, "michael")[0] == 202
    assert use_link(browser(michael), outbox.link()).status_code == 200
    assert give_password(browser(michael), "mette").status_code == 202


@pytest.mark.parametrize(
    "what", ["password", "email", "log out", "others", "link", "remove"]
)
def test_a_waiting_code_stops_when_the_account_changes(
    michael: TestClient, outbox: Outbox, what: str
) -> None:
    mette = log_in_by_mail(michael, outbox, "mette")
    asked = give_password(browser(michael))
    code = outbox.code()

    match what:
        case "password":
            body = {"current_password": PASSWORD, "new_password": "a new secret"}
            done = mette.put("/api/me/password", json=body)
        case "email":
            done = change(michael, "mette", email="new@example.com")
        case "log out":
            done = make_link(michael, "mette", log_out=True)
        case "others":
            done = mette.post("/api/me/logins/log-out-others")
        case "link":
            done = use_link(browser(michael), make_link(michael, "mette"))
        case _:
            done = michael.delete(f"/api/members/{row(michael, 'mette')['id']}")
    assert isinstance(done, str) or done.status_code in (200, 204)

    assert give_code(browser(michael), asked, code).status_code == 404


def test_a_member_without_an_address_needs_an_admin(
    michael: TestClient, add_member: AddMember, outbox: Outbox
) -> None:
    """Not asked for here: a leaked password would then be enough."""
    add_member("anna")

    refused = [give_password(browser(michael), "anna") for _ in range(6)]

    # The right password never counts as a failed login.
    assert [r.status_code for r in refused] == [403] * 6
    assert "Ask an Admin to add it." in refused[0].json()["detail"]
    assert give_password(browser(michael), "anna", "wrong one").status_code == 401
    assert change(michael, "anna", email="anna@example.com").status_code == 200
    log_in_by_mail(michael, outbox, "anna")


def test_links_log_in_without_a_code(michael: TestClient, outbox: Outbox) -> None:
    """The way in when mail doesn't work."""
    outbox.failure = ConnectionRefusedError("no")

    failed = give_password(browser(michael))

    assert failed.status_code == 502
    assert failed.json()["detail"] == (
        "The code for logging in couldn't be mailed. The mail server can't be"
        " reached. An Admin can give you a link to get in."
    )
    device = browser(michael)
    assert use_link(device, make_link(michael, "mette")).status_code == 200
    assert device.get("/api/me").status_code == 200


def test_a_code_for_one_thing_does_nothing_else(
    michael: TestClient, outbox: Outbox
) -> None:
    sent = save_email(michael, "new@example.com")
    assert give_code(browser(michael), sent, outbox.code()).status_code == 404

    asked = give_password(browser(michael), "michael")
    assert confirm(michael, asked, outbox.code()).status_code == 404


# A Member's own address.


def save_email(
    client: TestClient, email: str | None, password: str = PASSWORD
) -> Response:
    body = {"current_password": password, "email": email}
    return client.put("/api/me/email", json=body)


def confirm(client: TestClient, saved: Response, code: str) -> Response:
    """Type in a code where saving an address asked for one."""
    assert saved.status_code == 202, saved.text
    body = {"token": saved.json()["token"], "code": code}
    return client.post("/api/me/email/confirm", json=body)


def test_a_new_address_counts_once_confirmed(
    michael: TestClient, outbox: Outbox
) -> None:
    """A typing mistake can't lock a Member out."""
    saved = save_email(michael, " new@example.com ")

    assert saved.json()["mailed_to"] == "new@example.com"
    assert michael.get("/api/me").json()["email"] == "michael@example.com"
    ((to, subject, _),) = outbox
    assert (to, subject) == (
        "new@example.com",
        "Confirm your email address for Songelier",
    )
    code = outbox.code()
    give_password(browser(michael), "michael")
    assert outbox[-1][0] == "michael@example.com"

    confirmed = confirm(michael, saved, code)

    assert confirmed.status_code == 200
    me = michael.get("/api/me").json()
    assert (me["email"], me["email_confirmed"]) == ("new@example.com", True)
    give_password(browser(michael), "michael")
    assert outbox[-1][0] == "new@example.com"


def test_a_confirmed_address_needs_no_code_again(
    michael: TestClient, outbox: Outbox
) -> None:
    saved = save_email(michael, "michael@example.com")

    assert saved.status_code == 200
    assert saved.json()["email_confirmed"] is True
    assert outbox == []


def test_only_the_member_confirms_their_address(
    michael: TestClient, outbox: Outbox
) -> None:
    mette = log_in_by_mail(michael, outbox, "mette")
    saved = save_email(mette, "new@example.com")

    assert confirm(browser(michael), saved, outbox.code()).status_code == 401
    assert confirm(michael, saved, outbox.code()).status_code == 404
    assert row(michael, "mette")["email"] == "mette@example.com"


def test_a_confirmation_ends_after_a_while(michael: TestClient, outbox: Outbox) -> None:
    saved = save_email(michael, "new@example.com")
    expire_codes(michael)

    assert confirm(michael, saved, outbox.code()).status_code == 404
    assert michael.get("/api/me").json()["email"] == "michael@example.com"


def test_an_address_takes_the_password_and_cannot_be_removed(
    michael: TestClient, outbox: Outbox
) -> None:
    assert save_email(michael, "new@example.com", "wrong one").status_code == 400
    for nothing in ("", " ", None):
        refused = save_email(michael, nothing)
        assert refused.status_code == 400
        assert "An email address is needed" in refused.json()["detail"]
    assert outbox == []


@pytest.mark.parametrize("email", ["a,b@example.com", "a@b.com,c@d.com", "<a@b.com>"])
def test_an_address_is_only_ever_one(michael: TestClient, email: str) -> None:
    assert save_email(michael, email).status_code == 400


def test_a_member_hears_why_a_confirmation_failed(
    michael: TestClient, outbox: Outbox
) -> None:
    outbox.failure = ConnectionRefusedError("no")

    answer = save_email(michael, "new@example.com")

    assert answer.status_code == 502
    assert answer.json()["detail"] == "The mail server can't be reached."


# Forgotten passwords.


def forgot(
    client: TestClient, username: str, host: str = "testserver"
) -> tuple[int, object]:
    response = browser(client).post(
        "/api/password-links/request",
        json={"username": username},
        headers={"Host": host},
    )
    return response.status_code, response.json()


def test_a_member_who_forgot_their_password_gets_a_link(
    michael: TestClient, outbox: Outbox
) -> None:
    log_in_by_mail(michael, outbox, "mette")

    # Whatever address the request claims to be for.
    assert forgot(michael, " METTE ", host="evil.example") == (202, None)

    ((to, subject, text),) = outbox
    assert (to, subject) == ("mette@example.com", "Choose a new password for Songelier")
    assert "evil" not in text
    link = outbox.link()
    log_in_by_mail(michael, outbox, "mette")  # nothing changes until it is used
    assert use_link(browser(michael), link, "my new secret").status_code == 200
    log_in_by_mail(michael, outbox, "mette", "my new secret")


def test_nobody_else_gets_one_and_the_answer_is_the_same(
    michael: TestClient, add_member: AddMember, outbox: Outbox
) -> None:
    michael.post("/api/members", json={"username": "anna", "email": "a@example.com"})
    add_member("oscar")

    # Unconfirmed, invited, no address, and no Member.
    for username in ("mette", "anna", "oscar", "nobody", ""):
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
        assert give_password(client, "anna", "wrong one").status_code == 401
        done.set()


def test_mails_are_limited_per_username_and_per_client(
    michael: TestClient, outbox: Outbox
) -> None:
    # Alike for a name that doesn't exist.
    for username in ("Michael", "nobody"):
        answers = [forgot(michael, username)[0] for _ in range(7)]
        assert answers == [202] * 5 + [429] * 2
    assert len(outbox) == 5
    assert use_link(browser(michael), outbox.link()).status_code == 200

    answers = [forgot(michael, f"name{n}")[0] for n in range(12)]
    assert answers == [202] * 10 + [429] * 2

    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(MailRequest).values(at=utcnow() - DAY))
        db.commit()
    assert forgot(michael, "michael")[0] == 202


def test_confirmation_mails_are_limited_on_their_own(
    michael: TestClient, outbox: Outbox
) -> None:
    for _ in range(6):  # by a stranger
        forgot(michael, "michael")

    saved = [save_email(michael, "new@example.com") for _ in range(6)]

    assert [s.status_code for s in saved] == [202] * 5 + [429]
    assert confirm(michael, saved[4], outbox.code()).status_code == 200


# What Admins do.


def test_members_need_an_address(michael: TestClient) -> None:
    for body in ({"username": "anna"}, {"username": "anna", "email": " "}):
        refused = michael.post("/api/members", json=body)
        assert refused.status_code == 400
        assert "An email address is needed" in refused.json()["detail"]

    for nothing in (None, ""):
        assert change(michael, "mette", email=nothing).status_code == 400
    assert row(michael, "mette")["email"] == "mette@example.com"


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
    michael.post("/api/members", json=body)
    change(michael, "oscar", email="new@example.com")
    joined = use_link(browser(michael), outbox.link())
    assert joined.json()["email_confirmed"] is False


def test_an_admin_mails_a_reset_only_to_a_confirmed_address(
    michael: TestClient, outbox: Outbox
) -> None:
    url = f"/api/members/{row(michael, 'mette')['id']}/link"

    made = michael.post(url, json={"send": True}).json()
    assert outbox == []
    assert made["link"] is not None
    assert made["mail_problem"] == "They have no confirmed email address."

    log_in_by_mail(michael, outbox, "mette")
    made = michael.post(url, json={"send": True}).json()
    assert (made["link"], made["mailed_to"]) == (None, "mette@example.com")
    assert use_link(browser(michael), outbox.link()).status_code == 200


def test_logging_them_out_everywhere_stops_mail_to_the_address(
    michael: TestClient, outbox: Outbox
) -> None:
    """Whoever took over the account may have the mailbox."""
    log_in_by_mail(michael, outbox, "mette")

    url = f"/api/members/{row(michael, 'mette')['id']}/link"
    made = michael.post(url, json={"send": True, "log_out": True}).json()

    # An Admin passes it on. Mailing it wasn't even tried.
    assert (made["link"] is not None, made["mail_problem"]) == (True, None)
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


def test_nothing_readable_is_stored(
    michael: TestClient, outbox: Outbox, settings: Settings
) -> None:
    asked = give_password(browser(michael), "michael")
    code, token = outbox.code(), asked.json()["token"]
    forgot(michael, "michael")
    link_token = outbox.link().partition("#")[2]

    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        assert db.scalar(select(PasswordLink.token_hash)) != link_token
        (stored,) = db.execute(
            select(MailedCode.token_hash, MailedCode.code_hash)
        ).all()
        assert code not in stored
        # A million hashes are quickly tried, so it takes the token too.
        assert hash_token(code) not in stored
        assert db.scalars(select(Job)).all() == []
        db.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
    everything = settings.database_path.read_bytes()
    assert token.encode() not in everything
    assert link_token.encode() not in everything


class TestWithoutMail:
    """An instance without a mail server."""

    @pytest.fixture
    def settings(self, settings: Settings) -> Settings:
        return replace(settings, mail=None)

    @pytest.fixture
    def michael(self, client: TestClient, add_member: AddMember) -> TestClient:
        add_member("michael")
        add_member("mette")
        log_in(client, "michael")  # with a password only
        return client

    def test_nothing_is_sent_and_admins_pass_links_on(
        self, michael: TestClient, outbox: Outbox
    ) -> None:
        assert browser(michael).get("/api/features").json()["mail"] is False
        assert forgot(michael, "michael") == (
            400,
            {"detail": "Ask an Admin for a link to choose a password."},
        )
        assert make_link(michael, "mette").startswith("/set-password#")
        assert outbox == []

    def test_an_address_is_saved_at_once(
        self, michael: TestClient, outbox: Outbox
    ) -> None:
        """So that everyone can have one before mail is turned on."""
        saved = save_email(michael, "m@example.com")

        assert saved.status_code == 200
        assert saved.json()["email"] == "m@example.com"
        assert saved.json()["email_confirmed"] is False
        assert save_email(michael, None).json()["email"] is None
        assert outbox == []


def test_the_login_page_learns_that_there_is_mail(client: TestClient) -> None:
    assert client.get("/api/features").json()["mail"] is True

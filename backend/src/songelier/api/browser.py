"""What the server asks of the browser, to protect Members: headers on every
answer, and no changes on another site's behalf."""

from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from songelier.settings import Settings

# The app's own files only: no inline scripts or styles, nothing from
# elsewhere. `blob:` shows a cover chosen from the Member's device.
CONTENT_SECURITY_POLICY = "; ".join(
    (
        "default-src 'self'",
        "img-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    )
)
API_DOCS = ("/docs", "/redoc")
HARMLESS = ("GET", "HEAD", "OPTIONS")


def _from_another_site(headers: Headers) -> bool:
    """Whether the browser says that another site made this request. One at a
    neighbouring address (b.example.com for a.example.com) counts: the cookie's
    SameSite doesn't keep those out. Programs that aren't browsers say
    nothing, and have no Member's cookie to misuse."""
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site not in ("same-origin", "none")
    origin = headers.get("origin")
    return origin is not None and urlsplit(origin).netloc != headers.get("host")


class BrowserProtections:
    """The middleware around the whole app."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.headers = {
            "Content-Security-Policy": CONTENT_SECURITY_POLICY,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "same-origin",
            "Cross-Origin-Resource-Policy": "same-origin",
        }
        if settings.secure_cookies:
            self.headers["Strict-Transport-Security"] = "max-age=31536000"
        # The docs page loads its scripts from elsewhere.
        self.without_policy = API_DOCS if settings.api_docs else ()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_protected(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(self.headers)
                if scope["path"] in self.without_policy:
                    del headers["Content-Security-Policy"]
            await send(message)

        # Phone apps (/rest) log in with a key, not the cookie.
        if (
            scope["method"] not in HARMLESS
            and scope["path"].startswith("/api/")
            and _from_another_site(Headers(scope=scope))
        ):
            refusal = JSONResponse(
                {"detail": "This request came from another site."}, status_code=403
            )
            await refusal(scope, receive, send_protected)
            return
        await self.app(scope, receive, send_protected)

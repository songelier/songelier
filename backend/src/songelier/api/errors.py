"""What the web app gets when the domain can't do something (`songelier.errors`):
the same answer as for an HTTPException."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from songelier.errors import (
    Conflict,
    DomainError,
    NoRoom,
    NotAllowed,
    NotFound,
    NotLoggedIn,
    Refused,
    TooMany,
)
from songelier.mail import MailError
from songelier.music.discover import SourceUnavailable

STATUS: dict[type[DomainError], int] = {
    Refused: status.HTTP_400_BAD_REQUEST,
    NotLoggedIn: status.HTTP_401_UNAUTHORIZED,
    NotAllowed: status.HTTP_403_FORBIDDEN,
    NotFound: status.HTTP_404_NOT_FOUND,
    Conflict: status.HTTP_409_CONFLICT,
    TooMany: status.HTTP_429_TOO_MANY_REQUESTS,
    MailError: status.HTTP_502_BAD_GATEWAY,
    SourceUnavailable: status.HTTP_502_BAD_GATEWAY,
    NoRoom: status.HTTP_507_INSUFFICIENT_STORAGE,
}


def answer_domain_errors(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    def answer(request: Request, error: DomainError) -> JSONResponse:
        # Some have kinds of their own, such as Refused a PasswordError.
        code = next(STATUS[kind] for kind in type(error).__mro__ if kind in STATUS)
        headers = None
        if isinstance(error, TooMany):
            headers = {"Retry-After": str(error.retry_after)}
        return JSONResponse({"detail": str(error)}, code, headers)

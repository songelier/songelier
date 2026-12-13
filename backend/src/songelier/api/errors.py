"""What the web app gets when the domain can't do something (`songelier.errors`):
the same answer as for an HTTPException."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from songelier.errors import NotFound, Refused


def answer_domain_errors(app: FastAPI) -> None:
    @app.exception_handler(NotFound)
    def not_found(request: Request, error: NotFound) -> JSONResponse:
        return _answer(status.HTTP_404_NOT_FOUND, error)

    @app.exception_handler(Refused)
    def refused(request: Request, error: Refused) -> JSONResponse:
        return _answer(status.HTTP_400_BAD_REQUEST, error)


def _answer(code: int, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=code)

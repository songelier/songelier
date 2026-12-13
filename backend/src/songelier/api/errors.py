"""What the web app gets when the domain can't do something (`songelier.errors`):
the same answer as for an HTTPException."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from songelier.errors import Conflict, DomainError, NoRoom, NotFound, Refused

STATUS: dict[type[DomainError], int] = {
    NotFound: status.HTTP_404_NOT_FOUND,
    Refused: status.HTTP_400_BAD_REQUEST,
    Conflict: status.HTTP_409_CONFLICT,
    NoRoom: status.HTTP_507_INSUFFICIENT_STORAGE,
}


def answer_domain_errors(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    def answer(request: Request, error: DomainError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=STATUS[type(error)])

"""What routes ask for: a database session, the storage and the settings. The
logged-in Member is in `auth`, the job worker in `jobs`."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from songelier.settings import Settings
from songelier.storage import Storage


def get_db(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as db:
        yield db


# Given back before the answer is sent: sending a song can take minutes.
Db = Annotated[Session, Depends(get_db, scope="function")]


def get_storage(request: Request) -> Storage:
    return request.app.state.storage


StorageDep = Annotated[Storage, Depends(get_storage)]


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_settings)]

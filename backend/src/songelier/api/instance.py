"""What this instance is and can, for anyone who reaches it."""

from fastapi import APIRouter
from pydantic import BaseModel

from songelier.deps import MailerDep, SettingsDep, VaultDep

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class Features(BaseModel):
    # It can mail links into an account, and logging in takes a mailed code.
    mail: bool
    phone_apps: bool  # they need the secret key
    max_api_keys: int  # per Member
    cover_search: bool  # finding covers online


@router.get("/features")
def features(mailer: MailerDep, vault: VaultDep, settings: SettingsDep) -> Features:
    """What this instance is set up for, for the login page too."""
    return Features(
        mail=mailer.on,
        phone_apps=vault.on,
        max_api_keys=settings.max_api_keys,
        cover_search=settings.cover_search,
    )

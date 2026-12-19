"""The logged-in Member's API keys, for phone apps."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from songelier.api.auth import CurrentMember, current_member
from songelier.deps import Db, SettingsDep, VaultDep
from songelier.people import api_keys
from songelier.people.vault import Vault
from songelier.storage.models import ApiKey

router = APIRouter(prefix="/api/me/api-keys", dependencies=[Depends(current_member)])


class NewApiKey(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class ApiKeyOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    last_used_at: datetime | None
    works: bool  # not without the secret key it was made with


class CreatedApiKey(ApiKeyOut):
    # The key itself, shown this once.
    key: str


def _out(vault: Vault, api_key: ApiKey) -> ApiKeyOut:
    return ApiKeyOut(
        id=api_key.id,
        name=api_key.name,
        created_at=api_key.created_at,
        last_used_at=api_key.last_used_at,
        works=vault.decrypt(api_key.encrypted_key) is not None,
    )


@router.get("")
def list_keys(member: CurrentMember, db: Db, vault: VaultDep) -> list[ApiKeyOut]:
    """The Member's own keys, newest first."""
    return [_out(vault, k) for k in api_keys.keys_of(db, member)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_key(
    body: NewApiKey,
    member: CurrentMember,
    db: Db,
    vault: VaultDep,
    settings: SettingsDep,
) -> CreatedApiKey:
    """Make a key for a phone app. The answer holds the key, the only time it
    is ever shown. Refused when the Member has as many as the settings allow."""
    name = body.name.strip()
    if vault.on and not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Name the key.")
    api_key, key = api_keys.new_key(db, vault, member, name, settings.max_api_keys)
    return CreatedApiKey(**_out(vault, api_key).model_dump(), key=key)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_key(key_id: int, member: CurrentMember, db: Db) -> Response:
    """Revoke one of the Member's own keys. It stops working at once."""
    api_keys.revoke_key(db, member, key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

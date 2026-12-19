"""Calling Subsonic methods in tests, and checking the answers against the
pinned OpenSubsonic schema.

There is no official conformance suite, so every JSON answer in the Subsonic
tests is checked against the official OpenAPI schema, pinned in
`tests/opensubsonic/` with its list of deviations.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

import httpx2
from fastapi.testclient import TestClient
from jsonschema import Draft4Validator
from referencing import Registry
from referencing.jsonschema import DRAFT4

SCHEMA = Path(__file__).parent / "opensubsonic" / "openapi.json"
URI = "urn:opensubsonic"


@cache
def _document() -> dict[str, Any]:
    return json.loads(SCHEMA.read_text())


@cache
def _registry() -> Registry:
    return Registry().with_resource(URI, DRAFT4.create_resource(_document()))


def schema_paths() -> set[str]:
    """The paths the schema describes, such as `/rest/ping`."""
    return set(_document()["paths"])


@cache
def _validator(method: str, http_method: str) -> tuple[Draft4Validator, bool]:
    """The validator for a method's HTTP 200 JSON answer, and whether it
    describes only the inner `subsonic-response`: the schema does that for the
    methods that answer with a file, unlike the docs (see the README)."""
    operation = _document()["paths"][f"/rest/{method}"][http_method]
    answer = operation["responses"]["200"]
    inner = False
    if "$ref" in answer:
        name = answer["$ref"].removeprefix("#/components/responses/")
        answer = _document()["components"]["responses"][name]
        inner = name == "BinaryResponse"
    ref = answer["content"]["application/json"]["schema"]["$ref"]
    return Draft4Validator({"$ref": URI + ref}, registry=_registry()), inner


def assert_conforms(
    method: str, response: httpx2.Response, http_method: str = "get"
) -> dict[str, Any]:
    """Check a JSON answer against the schema; the inner `subsonic-response`."""
    assert response.status_code == 200, response.text
    body = response.json()
    validator, inner = _validator(method, http_method)
    checked = body["subsonic-response"] if inner else body
    errors = sorted(validator.iter_errors(checked), key=lambda e: e.path)
    assert not errors, "\n".join(
        f"{'/'.join(map(str, e.path))}: {e.message}" for e in errors
    )
    return body["subsonic-response"]


def make_key(client: TestClient, name: str = "Miles's iPhone") -> str:
    response = client.post("/api/me/api-keys", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["key"]


def call(client: TestClient, method: str, **params: str) -> dict:
    """Call a method in JSON; the inner answer, checked against the schema."""
    response = client.get(f"/rest/{method}", params={"f": "json", **params})
    return assert_conforms(method, response)


def ok(client: TestClient, method: str, **params: str | list[str]) -> dict:
    """The answer of a call that must work. A parameter may be a list."""
    response = client.get(f"/rest/{method}", params={"f": "json", **params})
    answer = assert_conforms(method, response)
    assert answer["status"] == "ok", answer
    return answer


def failure(client: TestClient, method: str, **params: str | list[str]) -> dict:
    response = client.get(f"/rest/{method}", params={"f": "json", **params})
    answer = assert_conforms(method, response)
    assert answer["status"] == "failed", answer
    return answer["error"]

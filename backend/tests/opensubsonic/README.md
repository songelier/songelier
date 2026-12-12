# The pinned OpenSubsonic schema

`openapi.json` is the official OpenSubsonic OpenAPI schema, pinned so that tests
never need the internet. Every JSON answer in the Subsonic tests is checked
against it (`subsonic_schema.py`).

- Source: https://opensubsonic.github.io/docs/openapi/openapi.json
- Version: OpenAPI 3.0.0, OpenSubsonic API 1.16.1
- Fetched: 2026-12-12

Updating it is a deliberate change: fetch the new file, run the tests, and
update the deviations below. Then regenerate the test client
(`generate_client.py`).

## Deviations

The schema is marked "work in progress" and has known inconsistencies with the
prose docs. Where this server follows the docs, or this app's own decisions,
instead of the schema, it's listed here with the reason.

- **Unknown methods** get HTTP 404 with a failed `subsonic-response` (code 0),
  rather than an undocumented status. Clients read the body either way.
- **Errors from methods that answer with a file** (`stream`, `getCoverArt`)
  are wrapped in `subsonic-response`, as the docs and every server have it.
  The schema describes them without the wrapper, so the tests check the inner
  part against it.
- **No folder means My Library**, not all folders (the spec's decision): it
  doesn't change any answer's shape.

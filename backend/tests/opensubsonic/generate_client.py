"""Regenerate the test client from the pinned schema.

Run from `backend/`: `uv run python tests/opensubsonic/generate_client.py`.

The client is generated with openapi-python-client (run through uvx, as it
can't share an environment with the app), from the pinned schema trimmed to
the methods this server implements, and committed under
`tests/opensubsonic_client/`. Regenerate it after implementing new methods or
updating the pinned schema.
"""

import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from songelier import subsonic

HERE = Path(__file__).parent
SCHEMA = HERE / "openapi.json"
OUTPUT = HERE.parent / "opensubsonic_client"
GENERATOR = "openapi-python-client==0.30.0"


def _refs(value: Any) -> set[str]:
    return set(re.findall(r'"\$ref": "#/components/([^"]+)"', json.dumps(value)))


def trimmed(document: dict[str, Any], methods: set[str]) -> dict[str, Any]:
    """The schema with only these methods, and the components they use."""
    paths = {
        path: item
        for path, item in document["paths"].items()
        if path.removeprefix("/rest/") in methods
    }
    wanted: set[str] = set()
    todo = _refs(paths) | _refs(document.get("security", []))
    while todo:
        ref = todo.pop()
        if ref in wanted:
            continue
        wanted.add(ref)
        kind, name = ref.split("/", 1)
        todo |= _refs(document["components"][kind][name])
    components: dict[str, Any] = {
        "securitySchemes": document["components"]["securitySchemes"]
    }
    for ref in sorted(wanted):
        kind, name = ref.split("/", 1)
        components.setdefault(kind, {})[name] = document["components"][kind][name]
    return {**document, "paths": paths, "components": components}


def main() -> None:
    document = json.loads(SCHEMA.read_text())
    schema = trimmed(document, set(subsonic.implemented_methods()))
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "openapi.json"
        path.write_text(json.dumps(schema))
        subprocess.run(
            [
                "uvx",
                GENERATOR,
                "generate",
                "--path",
                str(path),
                "--output-path",
                str(OUTPUT),
                "--meta",
                "none",
                "--overwrite",
            ],
            check=True,
        )
    print(f"Generated {OUTPUT} for {len(schema['paths'])} methods.")


if __name__ == "__main__":
    main()

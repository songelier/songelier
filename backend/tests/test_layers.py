"""The backend's layers (ADR-0011): entrances, domain, storage. Nothing below the
entrances knows about the web."""

import ast
from functools import cache
from pathlib import Path

import songelier
from songelier.api.errors import STATUS
from songelier.errors import DomainError

ROOT = Path(songelier.__file__).parent

# How requests and commands come in. What's in the packages belongs to them.
ENTRANCES = {"app", "cli", "deps", "responses", "api", "subsonic"}
# Where things are kept. These know nothing of the domain either.
STORAGE = {
    "audio_files",
    "backup",
    "db",
    "ffmpeg",
    "models",
    "settings",
    "storage",
    "tokens",
    "transcode_cache",
}
WEB = {"fastapi", "starlette"}

# Modules that aren't split into routes and domain yet, or that use one that
# isn't. It only gets shorter: issue #37 has the steps.
EXCEPTIONS = {
    "migrate",
    "migration_report",
    "migration_upload",
}


def package(module: str) -> str:
    return module.partition(".")[0]


@cache
def imports() -> dict[str, set[str]]:
    """What each module imports: "web", or modules of ours."""
    found = {}
    for path in ROOT.rglob("*.py"):
        parts = path.relative_to(ROOT).with_suffix("").parts
        if "schema_migrations" not in parts and parts != ("__init__",):
            name = ".".join(parts).removesuffix(".__init__")
            found[name] = set(imported(ast.parse(path.read_text())))
    return found


def imported(tree: ast.Module) -> list[str]:
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.module and not node.level, "Imports here are absolute"
            if node.module == "songelier":
                names += [f"songelier.{alias.name}" for alias in node.names]
            else:
                names.append(node.module)
    ours = [n.removeprefix("songelier.") for n in names if n.startswith("songelier.")]
    return ours + ["web" for n in names if package(n) in WEB]


def test_nothing_below_the_entrances_knows_about_the_web() -> None:
    domain = {m: i for m, i in imports().items() if package(m) not in ENTRANCES}
    about_the_web = {
        module
        for module, used in domain.items()
        if any(name == "web" or package(name) in ENTRANCES for name in used)
    }
    # Using one of those brings the web in as well.
    while more := {
        module
        for module, used in domain.items()
        if module not in about_the_web and used & about_the_web
    }:
        about_the_web |= more

    assert about_the_web - EXCEPTIONS == set(), "These have to do without the web"
    assert EXCEPTIONS - about_the_web == set(), "These are no exception any more"


def test_the_command_line_does_without_the_web() -> None:
    used = imports()["cli"]
    assert not {name for name in used if name == "web" or package(name) in ENTRANCES}


def test_what_keeps_things_knows_nothing_of_the_domain() -> None:
    assert imports().keys() >= STORAGE
    for module in STORAGE:
        assert imports()[module] <= STORAGE, module


def test_the_web_has_an_answer_for_every_error_of_the_domain() -> None:
    assert STATUS.keys() == set(DomainError.__subclasses__())

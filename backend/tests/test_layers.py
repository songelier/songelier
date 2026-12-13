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
    "transcode_cache",
}
# Subjects of the domain, and those that each does without.
APART = {
    "music": {"people", "migration"},
    "people": {"migration"},
    "migration": {"people"},
}
WEB = {"fastapi", "starlette"}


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
    for module, used in imports().items():
        if package(module) not in ENTRANCES:
            web = {name for name in used if name == "web" or package(name) in ENTRANCES}
            assert not web, module


def test_the_command_line_does_without_the_web() -> None:
    used = imports()["cli"]
    assert not {name for name in used if name == "web" or package(name) in ENTRANCES}


def test_what_keeps_things_knows_nothing_of_the_domain() -> None:
    assert imports().keys() >= STORAGE
    for module in STORAGE:
        assert imports()[module] <= STORAGE, module


def test_subjects_of_the_domain_stay_apart() -> None:
    assert imports().keys() >= APART.keys()
    for module, used in imports().items():
        others = APART.get(package(module), set())
        assert not {name for name in used if package(name) in others}, module


def test_the_web_has_an_answer_for_every_error_of_the_domain() -> None:
    assert STATUS.keys() == set(DomainError.__subclasses__())

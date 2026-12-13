"""Well-known artists' right names: the list, and how it is made."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from songelier.music.artist_names import ArtistNames, right_name


@pytest.mark.parametrize(
    ("written", "right"),
    [
        ("Beatles", "The Beatles"),
        ("beatles, the", "The Beatles"),
        ("Led Zepplin", "Led Zeppelin"),
        ("Simon and Garfunkel", "Simon & Garfunkel"),
        ("Beyonce", "Beyoncé"),
        ("ACDC", "AC/DC"),
        ("Guns N Roses", "Guns N' Roses"),
        ("Guns N' Roses", "Guns N' Roses"),
    ],
)
def test_the_list_knows_well_known_artists(written: str, right: str) -> None:
    assert right_name(written) == right


def test_the_list_leaves_other_names_alone() -> None:
    for name in ("", "!?", "Various Artists", "The Owls of the Ninth Barn"):
        assert right_name(name) is None


def test_other_names_take_the_spelling_of_the_collection() -> None:
    names = ArtistNames(["The Ninth Barn", "The Ninth Barn", "Barn & Co"], ["barn co"])

    assert names.correct("ninth barn") == "The Ninth Barn"
    assert names.correct("Barn and Co") == "Barn & Co"
    assert names.correct("Tenth Barn") == "Tenth Barn"
    assert names.key("Ninth Barn") == names.key("The Ninth Barn")
    # The list goes before the Collection.
    assert ArtistNames(["Beatles"]).correct("beatles") == "The Beatles"
    # A name that is kept is only itself.
    kept = ArtistNames(["The Ninth Barn"], ["Ninth Barn"])
    assert kept.is_kept("ninth barn")
    assert kept.key("Ninth Barn") != kept.key("The Ninth Barn")


def test_of_several_spellings_in_the_collection_each_stays() -> None:
    names = ArtistNames(["Ninth Barn", "Ninth Barn", "NINTH BARN"])

    assert names.correct("NINTH BARN") == "NINTH BARN"
    assert names.correct("ninth barn") == "Ninth Barn"


def test_else_the_spelling_most_songs_have_is_used() -> None:
    names = ArtistNames(["Ninth Barn"])
    names.moved_in(["N:T:B", "N:T:B", "N.T.B.", "NINTH BARN", "NINTH BARN", "Beatles"])

    assert names.correct("N.T.B.") == "N:T:B"
    assert names.correct("N:T:B") == "N:T:B"
    assert names.correct("NINTH BARN") == "Ninth Barn"
    assert names.correct("Beatles") == "The Beatles"
    names.moved_in(["Tenth Barn", "The Tenth Barn"])
    assert names.correct("Tenth Barn") == "The Tenth Barn"


@pytest.fixture
def script() -> ModuleType:
    path = Path(__file__).parent.parent / "scripts" / "make_artist_names.py"
    spec = importlib.util.spec_from_file_location("make_artist_names", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_list_is_made_of_what_is_clear(script: ModuleType, tmp_path: Path) -> None:
    artists = {  # with their releases
        "Ninth Barn": 50,
        "Grey Owls": 50,
        "Grey Owl": 1,  # another artist, not a misspelling
        "Larks": 20,
        "LARKS": 10,  # as well known, nearly
        "Wrens": 99,
        "WRENS": 1,
        "Geese": 20,  # enough for a longer name
        "Small Ducks": 2,
        "Сова": 50,
        "Barn‐Dance": 50,
        "Band 11 Geese": 50,
        "Shu•bi•Duck": 50,
        "V▲LHALL": 50,
        "Northern Swan": 50,
        "Northern Swam": 50,
    }
    aliases = [
        ("Ninth Barn", "Nineth Barn", "3"),
        ("Ninth Barn", "Ninht Barn", "\\N"),
        ("Ninth Barn", "Ninth Born", "2"),  # born with
        ("Ninth Barn", "The Old Shed", "1"),
        ("Ninth Barn", "Nint Barn", "1"),  # also known as
        ("Ninth Barn", "Ninth Barn Jr", "3"),
        ("Grey Owls", "Grey Owl", "3"),
        ("Small Ducks", "Smal Ducks", "3"),
        ("Band 11 Geese", "Band 12 Geese", "3"),
        ("Northern Swan", "Northern Swap", "3"),  # of which of the two?
        ("Northern Swam", "Northern Swap", "3"),
    ]
    ids = {name: str(n) for n, name in enumerate(artists, start=10)}

    def write(table: str, rows: list[list[str]]) -> None:
        text = "".join("\t".join(row) + "\n" for row in rows)
        (tmp_path / table).write_text(text, encoding="utf-8")

    write("artist", [[i, "gid", name, name] for name, i in ids.items()])
    write(
        "artist_alias",
        [["1", ids[name], alias, "", "0", "", kind] for name, alias, kind in aliases],
    )
    write("artist_credit_name", [[i, "0", i, name, ""] for name, i in ids.items()])
    write(
        "release",
        [
            ["1", "gid", "Album", ids[name]]
            for name, n in artists.items()
            for _ in [0] * n
        ],
    )

    names = script.make_list(tmp_path)

    assert {name: sorted(misspelled) for name, misspelled in names.items()} == {
        "Ninth Barn": ["ninethbarn", "ninhtbarn"],
        "Grey Owls": [],
        "Wrens": [],
        "Barn-Dance": [],
        "Shu-bi-Duck": [],
        "Band 11 Geese": [],
        "Northern Swan": [],
        "Northern Swam": [],
    }

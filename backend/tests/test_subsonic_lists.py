"""The OpenSubsonic seam: a phone app's home screen (album lists), search,
random songs, genres, the folder-style methods and downloads.

Every JSON answer is checked against the pinned OpenSubsonic schema.
"""

import xml.etree.ElementTree as ET

import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from subsonic_schema import call, failure, make_key

from songelier.settings import Settings

SO_FAR_AWAY = {**WALK_OF_LIFE, "title": "So Far Away", "tracknumber": "1/9"}
NOW_4 = {"album": "Now 4", "compilation": "1", "date": "1984", "genre": "Pop"}
ACTUALLY = {
    "artist": "Pet Shop Boys",
    "album": "Actually",
    "albumartist": "Pet Shop Boys",
    "date": "1987",
    "genre": "Synth-pop",
}
XMLNS = "{http://subsonic.org/restapi}"


def song(client: TestClient, title: str) -> int:
    (track,) = [t for t in library(client)["tracks"] if t["title"] == title]
    return track["id"]


@pytest.fixture
def home(miles: TestClient, make_audio: AudioFactory) -> str:
    """Three Albums, Actually added last, with Miles's plays, rating and
    love; his API key."""
    upload(
        miles,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("mp3", **SO_FAR_AWAY),
        make_audio("mp3", title="Relax", artist="Frankie", **NOW_4),
        make_audio("mp3", title="Hello", artist="Lionel", **NOW_4),
    )
    add_all(miles)
    upload(miles, make_audio("mp3", title="It's a Sin", **ACTUALLY))
    add_all(miles)
    walk, sin = song(miles, "Walk of Life"), song(miles, "It's a Sin")
    miles.post(f"/api/library/{walk}/plays")
    miles.post(f"/api/library/{walk}/plays")
    miles.post(f"/api/library/{sin}/plays")
    miles.patch(f"/api/library/{sin}", json={"rating": 5})
    miles.patch(f"/api/library/{song(miles, 'Relax')}", json={"mark": "loved"})
    return make_key(miles)


def albums(client: TestClient, key: str, kind: str, **params: str) -> list[str]:
    answer = call(client, "getAlbumList2", apiKey=key, type=kind, **params)
    return [a["name"] for a in answer["albumList2"].get("album", [])]


@pytest.mark.parametrize(
    ("kind", "params", "expected"),
    [
        ("alphabeticalByName", {}, ["Actually", "Brothers in Arms", "Now 4"]),
        ("alphabeticalByArtist", {}, ["Now 4", "Brothers in Arms", "Actually"]),
        ("newest", {}, ["Actually", "Now 4", "Brothers in Arms"]),
        ("frequent", {}, ["Brothers in Arms", "Actually"]),
        ("recent", {}, ["Actually", "Brothers in Arms"]),
        ("highest", {}, ["Actually"]),
        ("starred", {}, ["Now 4"]),
        (
            "byYear",
            {"fromYear": "1984", "toYear": "1985"},
            ["Now 4", "Brothers in Arms"],
        ),
        (
            "byYear",
            {"fromYear": "1987", "toYear": "1984"},
            ["Actually", "Brothers in Arms", "Now 4"],
        ),
        ("byGenre", {"genre": "rock"}, ["Brothers in Arms"]),
        ("alphabeticalByName", {"size": "1", "offset": "1"}, ["Brothers in Arms"]),
    ],
)
def test_album_lists_for_the_home_screen(
    miles: TestClient,
    home: str,
    kind: str,
    params: dict[str, str],
    expected: list[str],
) -> None:
    assert albums(miles, home, kind, **params) == expected


def test_random_albums_and_the_older_album_list(miles: TestClient, home: str) -> None:
    assert sorted(albums(miles, home, "random")) == [
        "Actually",
        "Brothers in Arms",
        "Now 4",
    ]
    assert len(albums(miles, home, "random", size="2")) == 2

    answer = call(miles, "getAlbumList", apiKey=home, type="alphabeticalByName")

    (first, *_) = answer["albumList"]["album"]
    assert first["title"] == "Actually"
    assert first["isDir"] is True
    assert first["id"].startswith("al-1-")


def test_album_lists_come_from_my_library_unless_asked(
    miles: TestClient, home: str
) -> None:
    hers = make_key(other_device(miles, "maud"), "Maud's iPad")

    assert albums(miles, hers, "newest") == []
    assert len(albums(miles, hers, "newest", musicFolderId="2")) == 3
    # Maud hasn't played anything.
    assert albums(miles, hers, "frequent", musicFolderId="2") == []


def test_wrong_album_list_requests_are_refused(miles: TestClient, home: str) -> None:
    assert failure(miles, "getAlbumList2", apiKey=home)["code"] == 10
    assert failure(miles, "getAlbumList2", apiKey=home, type="best")["code"] == 0
    refused = failure(miles, "getAlbumList2", apiKey=home, type="byYear")
    assert refused["code"] == 10
    refused = failure(miles, "getAlbumList2", apiKey=home, type="new", size="x")
    assert refused["code"] == 0


def test_search_finds_artists_albums_and_songs(miles: TestClient, home: str) -> None:
    answer = call(miles, "search3", apiKey=home, query="walk")["searchResult3"]

    assert [a["name"] for a in answer["artist"]] == ["Dire Straits"]
    assert [a["name"] for a in answer["album"]] == ["Brothers in Arms"]
    assert [s["title"] for s in answer["song"]] == ["Walk of Life"]


def test_an_empty_search_pages_through_everything(miles: TestClient, home: str) -> None:
    def titles(**params: str) -> list[str]:
        answer = call(miles, "search3", apiKey=home, **params)["searchResult3"]
        return [s["title"] for s in answer.get("song", [])]

    everything = titles(query='""', songCount="500")
    first, rest = titles(query="", songCount="2"), titles(query="", songOffset="2")

    assert len(everything) == 5
    assert first + rest == everything


def test_genres_random_songs_and_songs_by_genre(miles: TestClient, home: str) -> None:
    found = call(miles, "getGenres", apiKey=home)["genres"]["genre"]
    by_genre = call(miles, "getSongsByGenre", apiKey=home, genre="Rock", count="5")
    random = call(miles, "getRandomSongs", apiKey=home, size="50")
    old = call(miles, "getRandomSongs", apiKey=home, toYear="1984")

    assert found == [
        {"value": "Pop", "songCount": 2, "albumCount": 1},
        {"value": "Rock", "songCount": 2, "albumCount": 1},
        {"value": "Synth-pop", "songCount": 1, "albumCount": 1},
    ]
    assert [s["title"] for s in by_genre["songsByGenre"]["song"]] == [
        "So Far Away",
        "Walk of Life",
    ]
    assert len(random["randomSongs"]["song"]) == 5
    assert {s["title"] for s in old["randomSongs"]["song"]} == {"Relax", "Hello"}


def test_genres_in_xml_have_their_name_as_text(miles: TestClient, home: str) -> None:
    response = miles.get("/rest/getGenres", params={"apiKey": home})

    root = ET.fromstring(response.text)
    genres = [(g.text, g.attrib["songCount"]) for g in root.iter(f"{XMLNS}genre")]
    assert genres == [("Pop", "2"), ("Rock", "2"), ("Synth-pop", "1")]


def test_a_single_song_and_its_original_file_for_offline(
    miles: TestClient, home: str, settings: Settings
) -> None:
    walk = f"tr-{song(miles, 'Walk of Life')}"
    hers = make_key(other_device(miles, "maud"), "Maud's iPad")

    mine = call(miles, "getSong", apiKey=home, id=walk)["song"]
    theirs = call(miles, "getSong", apiKey=hers, id=walk)["song"]
    response = miles.get("/rest/download", params={"apiKey": hers, "id": walk})

    assert mine["title"] == "Walk of Life"
    assert mine["genre"] == "Rock"
    assert mine["playCount"] == 2
    assert "played" in mine
    # Maud doesn't have it, so its Album is the Collection's.
    assert mine["albumId"].startswith("al-1-")
    assert theirs["albumId"].startswith("al-2-")
    assert theirs["playCount"] == 0
    (path,) = [p for p in files_under(settings.music_root) if "Walk of Life" in p]
    assert response.status_code == 200
    assert response.content == (settings.music_root / path).read_bytes()
    assert failure(miles, "getSong", apiKey=home, id="tr-999")["code"] == 70


def test_older_apps_browse_by_folder(miles: TestClient, home: str) -> None:
    indexes = call(miles, "getIndexes", apiKey=home)["indexes"]
    artists = {a["name"]: a["id"] for i in indexes["index"] for a in i["artist"]}

    artist = call(miles, "getMusicDirectory", apiKey=home, id=artists["Dire Straits"])
    (album,) = artist["directory"]["child"]
    songs = call(miles, "getMusicDirectory", apiKey=home, id=album["id"])

    assert set(artists) == {"Compilations", "Dire Straits", "Pet Shop Boys"}
    assert artist["directory"]["name"] == "Dire Straits"
    assert album["isDir"] is True
    assert album["title"] == "Brothers in Arms"
    assert songs["directory"]["name"] == "Brothers in Arms"
    assert songs["directory"]["parent"] == artists["Dire Straits"]
    assert [s["title"] for s in songs["directory"]["child"]] == [
        "So Far Away",
        "Walk of Life",
    ]
    missing = failure(miles, "getMusicDirectory", apiKey=home, id="al-1-YQ")
    assert missing["code"] == 70


def test_artist_info_and_radio_are_empty(miles: TestClient, home: str) -> None:
    artists = call(miles, "getArtists", apiKey=home)["artists"]["index"]
    some_artist = artists[0]["artist"][0]["id"]

    info = call(miles, "getArtistInfo2", apiKey=home, id=some_artist)
    radio = call(miles, "getInternetRadioStations", apiKey=home)

    assert info["artistInfo2"] == {}
    assert radio["internetRadioStations"] == {}

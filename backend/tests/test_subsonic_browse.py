"""The OpenSubsonic seam: browsing My Library and the Collection, cover art
and streaming, the way a phone app does it.

Every JSON answer is checked against the pinned OpenSubsonic schema.
"""

import io
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import mutagen
from conftest import (
    BASE_URL,
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    inbox_ids,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from mutagen.id3 import APIC
from opensubsonic_client import Client
from opensubsonic_client.api.browsing import get_album, get_artist, get_artists
from PIL import Image
from subsonic_schema import call, failure, make_key

from songelier.settings import Settings

SO_FAR_AWAY = {**WALK_OF_LIFE, "title": "So Far Away", "tracknumber": "1/9"}
XMLNS = "{http://subsonic.org/restapi}"


def jpeg(size: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (size, size), "teal").save(out, "JPEG")
    return out.getvalue()


def with_cover(path: Path, picture: bytes) -> Path:
    audio = mutagen.File(path)
    assert audio is not None
    audio.tags.add(APIC(mime="image/jpeg", type=3, data=picture))  # type: ignore[union-attr]
    audio.save()
    return path


def import_music(michael: TestClient, make_audio: AudioFactory) -> None:
    """Brothers in Arms (two songs, one with a cover) and a two-artist
    Compilation, all in the Collection and in Michael's Library."""
    upload(
        michael,
        with_cover(make_audio("mp3", **WALK_OF_LIFE), jpeg(600)),
        make_audio("mp3", **SO_FAR_AWAY),
        make_audio(
            "mp3", title="Relax", artist="Frankie", album="Now 4", compilation="1"
        ),
        make_audio(
            "mp3", title="Hello", artist="Lionel", album="Now 4", compilation="1"
        ),
    )
    add_all(michael)


def song_id(client: TestClient, title: str) -> str:
    (track,) = [t for t in library(client)["tracks"] if t["title"] == title]
    return f"tr-{track['id']}"


def artists(client: TestClient, key: str, **params: str) -> dict[str, str]:
    """Artist names and ids, from every index letter."""
    answer = call(client, "getArtists", apiKey=key, **params)
    return {
        artist["name"]: artist["id"]
        for index in answer["artists"].get("index", [])
        for artist in index["artist"]
    }


def album_of(client: TestClient, key: str, artist_id: str) -> dict:
    """The artist's one Album, with its songs, as a phone app gets there."""
    artist = call(client, "getArtist", apiKey=key, id=artist_id)["artist"]
    (album,) = artist["album"]
    return call(client, "getAlbum", apiKey=key, id=album["id"])["album"]


def test_the_music_folders_are_my_library_and_the_collection(
    michael: TestClient,
) -> None:
    answer = call(michael, "getMusicFolders", apiKey=make_key(michael))

    assert answer["musicFolders"]["musicFolder"] == [
        {"id": 1, "name": "My Library"},
        {"id": 2, "name": "Collection"},
    ]


def test_a_phone_app_browses_artists_albums_and_songs(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    import_music(michael, make_audio)
    key = make_key(michael)

    found = artists(michael, key)
    album = album_of(michael, key, found["Dire Straits"])

    assert set(found) == {"Compilations", "Dire Straits"}
    assert album["name"] == "Brothers in Arms"
    assert album["artist"] == "Dire Straits"
    assert album["year"] == 1985
    assert album["songCount"] == 2
    assert album["coverArt"] == song_id(michael, "Walk of Life")
    assert [(s["track"], s["title"]) for s in album["song"]] == [
        (1, "So Far Away"),
        (3, "Walk of Life"),
    ]
    walk = album["song"][1]
    assert walk["id"] == song_id(michael, "Walk of Life")
    assert walk["albumId"] == album["id"]
    assert walk["artistId"] == found["Dire Straits"]
    assert walk["suffix"] == "mp3"
    assert walk["contentType"] == "audio/mpeg"
    assert walk["duration"] == 1
    assert "coverArt" not in album["song"][0]


def test_a_compilation_is_one_album_under_compilations(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    import_music(michael, make_audio)
    key = make_key(michael)

    album = album_of(michael, key, artists(michael, key)["Compilations"])

    assert album["name"] == "Now 4"
    assert album["isCompilation"] is True
    assert {(s["title"], s["artist"]) for s in album["song"]} == {
        ("Relax", "Frankie"),
        ("Hello", "Lionel"),
    }


def test_without_a_folder_a_phone_app_sees_my_library(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    """Mette's Library is empty; Michael's lacks one song of the Album."""
    import_music(michael, make_audio)
    so_far_away = int(song_id(michael, "So Far Away").removeprefix("tr-"))
    michael.post("/api/library/remove", json={"track_ids": [so_far_away]})
    mine = make_key(michael)
    hers = make_key(other_device(michael, "mette"), "Mette's iPad")

    assert artists(michael, hers) == {}
    assert artists(michael, hers, musicFolderId="1") == {}
    in_collection = artists(michael, hers, musicFolderId="2")
    assert set(in_collection) == {"Compilations", "Dire Straits"}
    whole = album_of(michael, hers, in_collection["Dire Straits"])
    assert [s["title"] for s in whole["song"]] == ["So Far Away", "Walk of Life"]
    in_library = album_of(michael, mine, artists(michael, mine)["Dire Straits"])
    assert [s["title"] for s in in_library["song"]] == ["Walk of Life"]
    assert in_library["songCount"] == 1


def test_my_own_ratings_plays_and_loves_come_along(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    import_music(michael, make_audio)
    walk = song_id(michael, "Walk of Life")
    number = int(walk.removeprefix("tr-"))
    michael.patch(f"/api/library/{number}", json={"rating": 4, "mark": "loved"})
    michael.post(f"/api/library/{number}/plays")
    key = make_key(michael)

    album = album_of(michael, key, artists(michael, key)["Dire Straits"])

    (song,) = [s for s in album["song"] if s["id"] == walk]
    assert song["userRating"] == 4
    assert song["playCount"] == 1
    assert "starred" in song


def test_cover_art_is_resized_but_never_enlarged(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    import_music(michael, make_audio)
    key = make_key(michael)
    album = album_of(michael, key, artists(michael, key)["Dire Straits"])

    def cover(**params: str) -> Image.Image:
        response = michael.get("/rest/getCoverArt", params={"apiKey": key, **params})
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/jpeg"
        return Image.open(io.BytesIO(response.content))

    assert cover(id=album["coverArt"]).size == (600, 600)
    assert cover(id=album["coverArt"], size="150").size == (150, 150)
    assert cover(id=album["coverArt"], size="2000").size == (600, 600)
    # An Album's id works too: its first song with artwork.
    assert cover(id=album["id"], size="300").size == (300, 300)
    missing = song_id(michael, "So Far Away")
    assert failure(michael, "getCoverArt", apiKey=key, id=missing)["code"] == 70


def test_a_song_streams_with_seeking(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    key = make_key(michael)
    (path,) = files_under(settings.music_root)
    data = (settings.music_root / path).read_bytes()
    params = {"apiKey": key, "id": song_id(michael, "Walk of Life")}

    whole = michael.get("/rest/stream", params=params)
    part = michael.get(
        "/rest/stream", params=params, headers={"Range": "bytes=100-199"}
    )

    assert whole.status_code == 200
    assert whole.headers["content-type"] == "audio/mpeg"
    assert whole.content == data
    assert part.status_code == 206
    assert part.headers["content-range"] == f"bytes 100-199/{len(data)}"
    assert part.content == data[100:200]


def test_apple_lossless_streams_as_it_is(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("alac", **WALK_OF_LIFE))
    add_all(michael)
    (path,) = files_under(settings.music_root)

    response = michael.get(
        "/rest/stream.view",
        params={"apiKey": make_key(michael), "id": song_id(michael, "Walk of Life")},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mp4"
    assert response.content == (settings.music_root / path).read_bytes()
    assert files_under(settings.transcode_cache) == []


def test_inbox_tracks_and_made_up_ids_are_out_of_reach(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, with_cover(make_audio("mp3", **WALK_OF_LIFE), jpeg(50)))
    (waiting,) = inbox_ids(michael)
    key = make_key(michael)

    assert artists(michael, key, musicFolderId="2") == {}
    for method in ("stream", "getCoverArt"):
        assert failure(michael, method, apiKey=key, id=f"tr-{waiting}")["code"] == 70
    for method, made_up in [
        ("getAlbum", "al-1-%%%"),
        ("getAlbum", "al-3-YQ"),
        ("getAlbum", "ar-1-YQ"),
        ("getArtist", "ar-2-YQ"),
        ("stream", "tr-x"),
        ("getArtists", ""),
    ]:
        params = {"id": made_up} if made_up else {"musicFolderId": "7"}
        assert failure(michael, method, apiKey=key, **params)["code"] == 70


def test_artists_in_xml(michael: TestClient, make_audio: AudioFactory) -> None:
    import_music(michael, make_audio)

    response = michael.get("/rest/getArtists", params={"apiKey": make_key(michael)})

    root = ET.fromstring(response.text)
    names = [
        (index.attrib["name"], artist.attrib["name"])
        for index in root.iter(f"{XMLNS}index")
        for artist in index.iter(f"{XMLNS}artist")
    ]
    assert names == [("C", "Compilations"), ("D", "Dire Straits")]


def test_a_client_generated_from_the_schema_browses_to_a_song(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    import_music(michael, make_audio)
    phone = TestClient(michael.app, base_url=BASE_URL)
    phone.params = {"apiKey": make_key(michael), "f": "json", "c": "tests"}
    client = Client(base_url=BASE_URL, raise_on_unexpected_status=True)
    client.set_httpx_client(phone)

    def answer(response: Any) -> dict:
        assert response.parsed is not None
        body = response.parsed.to_dict()["subsonic-response"]
        assert body["status"] == "ok", body
        return body

    index = answer(get_artists.sync_detailed(client=client))["artists"]["index"]
    straits = next(a for i in index for a in i["artist"] if a["name"] == "Dire Straits")
    artist = answer(get_artist.sync_detailed(client=client, id=straits["id"]))
    album = artist["artist"]["album"][0]
    songs = answer(get_album.sync_detailed(client=client, id=album["id"]))

    assert [s["title"] for s in songs["album"]["song"]] == [
        "So Far Away",
        "Walk of Life",
    ]


def test_a_head_request_gets_the_headers_without_the_file(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    """Some apps ask about a cover or song before fetching it."""
    import_music(michael, make_audio)
    params = {"apiKey": make_key(michael), "id": song_id(michael, "Walk of Life")}

    cover = michael.head("/rest/getCoverArt.view", params=params)
    audio = michael.head("/rest/stream", params=params)

    assert cover.status_code == 200
    assert cover.headers["content-type"] == "image/jpeg"
    assert cover.content == b""
    assert audio.status_code == 200
    assert int(audio.headers["content-length"]) > 0
    assert audio.content == b""

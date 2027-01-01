"""The HTTP API seam: Discover (ADR-0013), with the made-up sample source of
development, and with Jamendo, whose API is faked here."""

import io
import json
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import replace
from importlib.metadata import EntryPoint
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import BASE_URL, JPEG, AudioFactory, inbox, log_in
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from songelier.app import create_app, discover_sources
from songelier.music.discover import (
    SOURCES_GROUP,
    Discover,
    FoundAlbum,
    FoundSong,
    Search,
    Source,
)
from songelier.music.discover.downloads import tag_download
from songelier.music.discover.jamendo import JamendoSource
from songelier.music.discover.samples import SampleSource
from songelier.music.discover.web import Answer, Missing, Open, Unreachable
from songelier.people.members import create_member
from songelier.settings import Settings
from songelier.storage.audio_files import read_metadata

CLIENT_ID = "our-client-id"
BY_SA = "http://creativecommons.org/licenses/by-sa/3.0/"
BY_NC_ND = "http://creativecommons.org/licenses/by-nc-nd/3.0/"
GIF = b"GIF89a" + b"\x00" * 32
STORAGE = "prod-1.storage.jamendo.com"

# Two Albums as Jamendo has them: (id, name, artist, date, genre tag, songs).
# A song is (id, name, position, seconds, licence URL, downloadable).
ALBUMS = [
    (
        "101", "Harbour Lights", "The Lamps", "2019-05-02", "rock",
        [("201", "Low Tide", 1, 200, BY_SA, True),
         ("202", "High Water", 2, 180, BY_SA, True)],
    ),
    (
        "102", "Night Shift", "Mira &amp; the Owls", "2024-01-10", "jazz",
        [("203", "Neon", 1, 150, BY_NC_ND, True),
         ("204", "Dawn", 2, 160, BY_NC_ND, False)],
    ),
]  # fmt: skip


# Each song, and whether its artist allows downloading it.
DOWNLOADABLE = {song[0]: song[5] for album in ALBUMS for song in album[5]}
# Each Album's songs.
SONGS = {album[0]: [song[0] for song in album[5]] for album in ALBUMS}


def image(album_id: str) -> str:
    """The address Jamendo gives for an Album's cover, with its first song."""
    return (
        "https://usercontent.jamendo.com?type=album"
        f"&id={album_id}&width=300&trackid={SONGS[album_id][0]}"
    )


def answer(data: bytes, status: int = 200, headers: dict | None = None) -> Answer:
    return Answer(status, headers or {}, io.BytesIO(data))


class FakeJamendo:
    """Answers what JamendoSource asks, as Jamendo would, and records it."""

    def __init__(self, audio: bytes) -> None:
        self.audio = audio
        self.asked: list[tuple[str, dict[str, list[str]], Mapping[str, str]]] = []
        self.down = False
        self.code = 0  # Jamendo's error code; 0 is none
        self.cover = JPEG
        self.storage = STORAGE  # where it says songs can be heard

    def audio_url(self, song_id: str) -> str:
        return f"https://{self.storage}/?trackid={song_id}&format=mp32&from=app"

    def open(self, url: str, headers: Mapping[str, str]) -> Answer:
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        self.asked.append((parts.netloc + parts.path, query, headers))
        if self.down:
            raise Unreachable(503)
        if parts.netloc == "usercontent.jamendo.com":
            # Some Albums' covers are only there when asked with their song.
            songs = SONGS.get(query["id"][0], [])
            if query.get("trackid", [""])[0] not in songs:
                return answer(GIF)
            return answer(self.cover)
        if parts.netloc == STORAGE:
            return self.file(query["trackid"][0], headers)
        assert query["client_id"] == [CLIENT_ID]
        if parts.path == "/v3.0/tracks/file/":
            # Only songs that may be downloaded are there, even to hear.
            if not DOWNLOADABLE.get(query["id"][0]):
                raise Missing(404)
            return self.file(query["id"][0], headers)
        if parts.path == "/v3.0/tracks/" and "id" in query:
            ids = [i for i in query["id"][0].split(" ") if i in DOWNLOADABLE]
            results = [{"id": i, "audio": self.audio_url(i)} for i in ids]
        elif parts.path == "/v3.0/tracks/":
            results = self.tracks(query)
        elif parts.path == "/v3.0/albums/tracks/":
            ids = query["id"][0].split(" ")
            results = [self.album(album) for album in ALBUMS if album[0] in ids]
        elif parts.path == "/v3.0/albums/":
            ids = query["id"][0].split(" ")
            results = [{"id": i, "image": image(i)} for i in ids if i in SONGS]
        else:
            raise Missing(404)
        head = {"status": "success" if not self.code else "failed", "code": self.code}
        return answer(json.dumps({"headers": head, "results": results}).encode())

    def tracks(self, query: dict[str, list[str]]) -> list[dict]:
        """One song of each Album found, as with groupby=album_id."""
        found = []
        for album_id, name, artist, _, tag, songs in ALBUMS:
            text = query.get("search", [""])[0].lower()
            if text not in f"{name} {artist}".lower():
                continue
            if "tags" in query and query["tags"] != [tag]:
                continue
            if query.get("album_id", [album_id]) != [album_id]:
                continue
            if query.get("ccnc") == ["false"] and "-nc" in songs[0][4]:
                continue
            found.append(
                {
                    "id": songs[0][0],
                    "album_id": album_id,
                    "license_ccurl": songs[0][4],
                    "musicinfo": {"tags": {"genres": ["indie", tag]}},
                }
            )
        return found

    def album(self, album: tuple) -> dict:
        album_id, name, artist, date, _, songs = album
        return {
            "id": album_id,
            "name": name,
            "artist_name": artist,
            "releasedate": date,
            "image": image(album_id),
            "tracks": [
                {
                    "id": song_id,
                    "name": title,
                    "position": str(position),
                    "duration": str(seconds),
                    "license_ccurl": licence,
                    "audiodownload_allowed": allowed,
                    "audio": self.audio_url(song_id),
                }
                for song_id, title, position, seconds, licence, allowed in songs
            ],
        }

    def file(self, song_id: str, headers: Mapping[str, str]) -> Answer:
        if song_id not in DOWNLOADABLE:
            raise Missing(404)
        size = len(self.audio)
        if match := re.fullmatch(r"bytes=(\d+)-(\d*)", headers.get("Range", "")):
            start, end = int(match[1]), int(match[2] or size - 1)
            part = self.audio[start : end + 1]
            return answer(
                part,
                206,
                {
                    "content-length": str(len(part)),
                    "content-range": f"bytes {start}-{end}/{size}",
                },
            )
        return answer(self.audio, headers={"content-length": str(size)})


@pytest.fixture
def jamendo(make_audio: AudioFactory) -> FakeJamendo:
    # Jamendo's own tags, some of which a download keeps.
    song = make_audio("mp3", title="low_tide_final", genre="Indie")
    return FakeJamendo(song.read_bytes())


Connect = Callable[..., TestClient]


@pytest.fixture
def connect(settings: Settings) -> Iterator[Connect]:
    """A client logged in as miles, to an app with these sources."""
    clients: list[TestClient] = []

    def connect(*sources: Source) -> TestClient:
        app = create_app(settings)
        app.state.discover = Discover(sources)
        client = TestClient(app, base_url=BASE_URL).__enter__()
        clients.append(client)
        with Session(app.state.engine) as db:
            create_member(db, "miles", "correct horse battery")
            db.commit()
        log_in(client, "miles")
        return client

    yield connect
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def miles(connect: Connect, jamendo: FakeJamendo) -> TestClient:
    return connect(JamendoSource(CLIENT_ID, jamendo.open))


def found(client: TestClient, **params: str | bool) -> dict:
    response = client.get("/api/discover/albums", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def titles(client: TestClient, **params: str | bool) -> list[str]:
    return [album["title"] for album in found(client, **params)["albums"]]


# --- Discover and its sources ---------------------------------------------------


def test_needs_a_login(client: TestClient) -> None:
    assert client.get("/api/discover/albums").status_code == 401


def test_is_off_without_sources(connect: Connect) -> None:
    client = connect()
    assert client.get("/api/features").json()["discover"] is False
    response = client.get("/api/discover/albums")
    assert response.status_code == 400
    assert response.json()["detail"] == "Discover isn't set up on this server."


def test_made_up_albums_stand_in_during_development(client: TestClient) -> None:
    # The test app, like development, serves no web app of its own.
    assert client.get("/api/features").json()["discover"] is True
    log_in_as_maud(client)
    answer = found(client, search="fjell")
    assert [a["title"] for a in answer["albums"]] == ["Maps for Small Rooms"]
    assert answer["albums"][0]["source_name"] == "Made-up samples"
    cover = client.get("/api/discover/samples/albums/8/cover")
    assert cover.headers["content-type"] == "image/svg+xml"
    # They can't be played or downloaded.
    assert client.get("/api/discover/samples/songs/8-1/stream").status_code == 404
    download = client.post("/api/discover/samples/albums/8/download")
    assert download.status_code == 400


def log_in_as_maud(client: TestClient) -> None:
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        create_member(db, "maud", "correct horse battery")
        db.commit()
    log_in(client, "maud")


def test_searches_every_source_and_names_those_out_of_reach(
    connect: Connect, jamendo: FakeJamendo
) -> None:
    client = connect(JamendoSource(CLIENT_ID, jamendo.open), SampleSource())
    assert "Harbour Lights" in titles(client)
    assert "Glasshouse" in titles(client)

    jamendo.down = True
    answer = found(client)
    assert answer["unavailable"] == ["Jamendo"]
    assert "Glasshouse" in [a["title"] for a in answer["albums"]]


def test_asks_only_sources_that_know_the_genre(
    connect: Connect, jamendo: FakeJamendo
) -> None:
    client = connect(JamendoSource(CLIENT_ID, jamendo.open), SampleSource())
    assert "Folk" in found(client)["genres"]  # the samples'
    assert "Lounge" in found(client)["genres"]  # Jamendo's
    asked = len(jamendo.asked)
    assert titles(client, genre="Folk") == ["Low Tide Letters"]
    assert len(jamendo.asked) == asked


class UnlicensedSource(SampleSource):
    """The made-up Albums under no licence, as from a source without them."""

    key = "unlicensed"
    name = "Unlicensed"
    licensed = False

    def search(self, search: Search) -> list[FoundAlbum]:
        # It doesn't know which music is free for anything.
        return [
            self._bare(a) for a in super().search(replace(search, fully_free=False))
        ]

    def album(self, album_id: str) -> FoundAlbum | None:
        album = super().album(album_id)
        return None if album is None else self._bare(album)

    def _bare(self, album: FoundAlbum) -> FoundAlbum:
        songs = tuple(replace(song, licence=None) for song in album.songs)
        return replace(album, source=self.key, songs=songs)


def make_unlicensed(open_url: Open) -> Source | None:
    return UnlicensedSource()


def make_nothing(open_url: Open) -> Source | None:
    return None  # as a source that isn't set up


def test_shows_music_from_a_source_without_licences(connect: Connect) -> None:
    client = connect(SampleSource(), UnlicensedSource())
    answer = found(client, search="fjell")
    assert answer["sources"] == [
        {"name": "Made-up samples", "licensed": True},
        {"name": "Unlicensed", "licensed": False},
    ]
    samples, unlicensed = answer["albums"]
    assert (unlicensed["source_name"], unlicensed["licences"]) == ("Unlicensed", [])
    assert unlicensed["songs"][0]["licence"] is None
    album = client.get("/api/discover/unlicensed/albums/8").json()
    assert album["songs"][0]["licence"] is None

    # Music under no licence isn't free for anything.
    free = found(client, search="fjell", fully_free=True)["albums"]
    assert [album["source"] for album in free] == ["samples"]


def test_takes_sources_from_installed_packages(settings: Settings) -> None:
    installed = [
        EntryPoint("off", f"{__name__}:make_nothing", SOURCES_GROUP),
        EntryPoint("unlicensed", f"{__name__}:make_unlicensed", SOURCES_GROUP),
    ]
    sources = discover_sources(settings, lambda: installed)
    # Only the one that is set up; the made-up Albums don't stand in.
    assert [source.name for source in sources] == ["Unlicensed"]
    assert [source.name for source in discover_sources(settings, list)] == [
        "Made-up samples"
    ]
    # Two by the same name can't both be asked.
    with pytest.raises(ValueError, match="unlicensed"):
        discover_sources(settings, lambda: installed + installed)


# --- Jamendo --------------------------------------------------------------------


def test_finds_albums_on_jamendo(miles: TestClient, jamendo: FakeJamendo) -> None:
    albums = found(miles, search="harbour")["albums"]
    assert len(albums) == 1
    album = albums[0]
    songs = album.pop("songs")
    assert album == {
        "source": "jamendo",
        "source_name": "Jamendo",
        "id": "101",
        "title": "Harbour Lights",
        "artist": "The Lamps",
        "year": 2019,
        "genre": "Rock",
        "licences": [{"name": "CC BY-SA", "url": BY_SA, "fully_free": True}],
        "downloadable": True,
        "page": "https://www.jamendo.com/album/101",
    }
    assert [(s["id"], s["title"], s["number"], s["seconds"]) for s in songs] == [
        ("201", "Low Tide", 1, 200),
        ("202", "High Water", 2, 180),
    ]
    search = jamendo.asked[0][1]
    assert search["search"] == ["harbour"]
    assert search["groupby"] == ["album_id"]


def test_narrows_jamendo_down_by_genre_and_licence(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    assert titles(miles, genre="Jazz") == ["Night Shift"]
    assert jamendo.asked[0][1]["tags"] == ["jazz"]
    assert titles(miles, fully_free=True) == ["Harbour Lights"]
    query = jamendo.asked[-2][1]
    assert query["ccnc"] == query["ccnd"] == ["false"]


def test_says_when_jamendo_cant_be_reached(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    jamendo.code = 5  # a wrong client id
    answer = found(miles)
    assert (answer["albums"], answer["unavailable"]) == ([], ["Jamendo"])

    jamendo.code, jamendo.down = 0, True
    response = miles.get("/api/discover/jamendo/albums/101")
    assert response.status_code == 502
    message = response.json()["detail"]
    assert message == "Can't reach Jamendo right now. Try again later."


def test_shows_one_album_and_its_cover(miles: TestClient, jamendo: FakeJamendo) -> None:
    album = miles.get("/api/discover/jamendo/albums/102").json()
    assert album["genre"] == "Jazz"
    assert [s["downloadable"] for s in album["songs"]] == [True, False]
    assert miles.get("/api/discover/jamendo/albums/999").status_code == 404
    assert miles.get("/api/discover/jamendo/albums/../x").status_code == 404

    cover = miles.get("/api/discover/jamendo/albums/101/cover")
    assert cover.content == JPEG
    assert cover.headers["content-type"] == "image/jpeg"
    jamendo.cover = GIF  # Jamendo's own, for an Album without a cover
    assert miles.get("/api/discover/jamendo/albums/101/cover").status_code == 404


def test_asks_for_a_cover_with_one_of_the_albums_songs(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    def albums_asked() -> int:
        return sum(1 for path, _, _ in jamendo.asked if path.endswith("/albums/"))

    # An Album found already: Jamendo said which song with it.
    found(miles)
    assert miles.get("/api/discover/jamendo/albums/102/cover").content == JPEG
    assert albums_asked() == 0

    # One not found yet, such as after a restart: Jamendo is asked which song,
    # once.
    restarted = JamendoSource(CLIENT_ID, jamendo.open)
    for _ in range(2):
        cover = restarted.cover("101")
        assert cover is not None and cover.data == JPEG
    assert albums_asked() == 1


def test_previews_songs_through_the_server(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    whole = miles.get("/api/discover/jamendo/songs/201/stream")
    assert whole.status_code == 200
    assert whole.content == jamendo.audio
    assert whole.headers["content-type"] == "audio/mpeg"

    part = miles.get(
        "/api/discover/jamendo/songs/201/stream", headers={"Range": "bytes=10-19"}
    )
    assert part.status_code == 206
    assert part.content == jamendo.audio[10:20]
    assert part.headers["content-range"] == f"bytes 10-19/{len(jamendo.audio)}"

    assert miles.get("/api/discover/jamendo/songs/999/stream").status_code == 404


def test_previews_songs_that_cant_be_downloaded(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    found(miles, search="night")
    asked = len(jamendo.asked)
    # Dawn's artist doesn't allow downloading it, but it can be heard.
    dawn = miles.get("/api/discover/jamendo/songs/204/stream")
    assert dawn.status_code == 200
    assert dawn.content == jamendo.audio
    # Where to hear it came with its Album: Jamendo isn't asked again.
    assert [where for where, _, _ in jamendo.asked[asked:]] == [f"{STORAGE}/"]


def test_hears_songs_only_from_jamendos_storage(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    jamendo.storage = "example.com"
    album = miles.get("/api/discover/jamendo/albums/101").json()
    assert [song["playable"] for song in album["songs"]] == [False, False]
    assert miles.get("/api/discover/jamendo/songs/201/stream").status_code == 404
    assert not [where for where, _, _ in jamendo.asked if "example.com" in where]


def test_downloads_an_album_into_the_inbox(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    response = miles.post("/api/discover/jamendo/albums/102/download")
    assert response.status_code == 202
    job = miles.get(f"/api/jobs/{response.json()['id']}").json()
    assert job["status"] == "done", job["error"]
    assert job["result"]["title"] == "Night Shift"
    assert job["result"]["added"] == 1
    # Dawn's artist doesn't allow downloading it.
    assert job["result"]["skipped"] == [
        {"name": "Dawn", "reason": "Its artist doesn't allow downloading it."}
    ]

    albums = inbox(miles)["albums"]
    # Jamendo writes some names as in HTML.
    assert [(a["album"], a["artist"]) for a in albums] == [
        ("Night Shift", "Mira & the Owls")
    ]
    song = albums[0]["tracks"][0]
    assert song["title"] == "Neon"
    assert song["album_artist"] == "Mira & the Owls"
    assert (song["track_number"], song["track_count"]) == (1, 2)
    assert (song["disc_number"], song["disc_count"]) == (1, 1)
    assert song["year"] == 2024
    assert song["genre"] == "Jazz"
    assert song["has_artwork"] is True  # the Album's cover
    assert song["source_name"] == "01 Neon.mp3"


def test_tags_songs_with_their_discs(make_audio: AudioFactory) -> None:
    songs = tuple(
        FoundSong(str(n), f"Part {n}", number, 60, None, True, True, disc)
        for n, (disc, number) in enumerate([(1, 1), (1, 2), (2, 1)], start=1)
    )
    album = FoundAlbum("tidy", "1", "Both Sides", "Kite", 2020, "", songs, "")
    path = make_audio("mp3", discnumber="1")
    tag_download(path, album, songs[2])
    tags = read_metadata(path.parent / "2-01 Part 3.mp3")
    assert tags is not None
    assert (tags.disc_number, tags.disc_count) == (2, 2)
    assert (tags.track_number, tags.track_count) == (1, 1)


def test_downloads_only_what_may_be_downloaded(
    miles: TestClient, jamendo: FakeJamendo, settings: Settings
) -> None:
    jamendo_down = miles.post("/api/discover/jamendo/albums/999/download")
    assert jamendo_down.status_code == 404
    assert miles.post("/api/discover/nowhere/albums/101/download").status_code == 404
    assert inbox(miles)["count"] == 0
    assert not list(Path(settings.inbox_dir).glob(".staging/*"))


def test_downloads_one_song_of_an_album(
    miles: TestClient, jamendo: FakeJamendo
) -> None:
    response = miles.post("/api/discover/jamendo/albums/101/songs/202/download")
    assert response.status_code == 202
    job = miles.get(f"/api/jobs/{response.json()['id']}").json()
    assert job["status"] == "done", job["error"]
    result = job["result"]
    assert (result["album"], result["song"], result["title"]) == (
        "101",
        "202",
        "High Water",
    )
    assert (result["added"], result["skipped"]) == (1, [])

    # Only that song, tagged as part of its Album, with the Album's cover.
    albums = inbox(miles)["albums"]
    assert [a["album"] for a in albums] == ["Harbour Lights"]
    [song] = albums[0]["tracks"]
    assert (song["title"], song["track_number"]) == ("High Water", 2)
    assert song["has_artwork"] is True
    downloaded = [query["id"] for path, query, _ in jamendo.asked if "file" in path]
    assert downloaded == [["202"]]


def test_downloads_only_songs_that_may_be_downloaded(miles: TestClient) -> None:
    # Dawn's artist doesn't allow downloading it.
    dawn = miles.post("/api/discover/jamendo/albums/102/songs/204/download")
    assert dawn.status_code == 400
    assert dawn.json()["detail"] == "Its artist doesn't allow downloading this song."
    # A song of another Album.
    other = miles.post("/api/discover/jamendo/albums/102/songs/201/download")
    assert other.status_code == 404
    assert inbox(miles)["count"] == 0

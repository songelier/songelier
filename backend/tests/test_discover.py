"""The HTTP API seam: Discover's prototype, with its made-up sample source."""

from fastapi.testclient import TestClient


def titles(client: TestClient, **params: str | bool) -> list[str]:
    response = client.get("/api/discover/albums", params=params)
    assert response.status_code == 200
    return [album["title"] for album in response.json()["albums"]]


def test_needs_a_login(client: TestClient) -> None:
    assert client.get("/api/discover/albums").status_code == 401


def test_offers_albums_and_genres(miles: TestClient) -> None:
    answer = miles.get("/api/discover/albums").json()
    assert len(answer["albums"]) == 8
    assert "Jazz" in answer["genres"]
    album = next(a for a in answer["albums"] if a["title"] == "Slow Light")
    assert album == {
        "id": "s3",
        "title": "Slow Light",
        "artist": "Pellucid",
        "year": 2022,
        "genre": "Ambient",
        "licence": "CC0",
        "source": "Internet Archive",
        "songs": 6,
        "seconds": 52 * 60,
    }


def test_searches_titles_and_artists(miles: TestClient) -> None:
    assert titles(miles, search="FJELL") == ["Maps for Small Rooms"]
    assert titles(miles, search="glass") == ["Glasshouse"]
    assert titles(miles, search="nothing like it") == []


def test_narrows_by_genre_and_licence(miles: TestClient) -> None:
    assert titles(miles, genre="Jazz") == ["Blue Hour Sessions"]
    free = titles(miles, fully_free=True)
    assert "Slow Light" in free  # CC0
    assert "Glasshouse" not in free  # CC BY-NC
    assert "Paper Planets" not in free  # CC BY-ND
    assert titles(miles, genre="Rock", fully_free=True) == []


def test_serves_covers(miles: TestClient) -> None:
    response = miles.get("/api/discover/albums/s1/cover")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/svg+xml"
    assert b"<svg" in response.content
    assert miles.get("/api/discover/albums/nope/cover").status_code == 404

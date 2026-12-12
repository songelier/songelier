from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.explicit_status import ExplicitStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist_id3 import ArtistID3
    from ..models.child import Child
    from ..models.disc_title import DiscTitle
    from ..models.item_date import ItemDate
    from ..models.item_genre import ItemGenre
    from ..models.record_label import RecordLabel


T = TypeVar("T", bound="AlbumID3")


@_attrs_define
class AlbumID3:
    """Album with songs.

    Attributes:
        id (str): The id of the album
        name (str): The album name.
        song_count (int): Number of songs
        duration (int): Total duration of the album in seconds
        created (datetime.datetime): Date the album was added. [ISO 8601]
        version (str | Unset): The album version name (Remastered, Anniversary Box Set, …).
        artist (str | Unset): Artist name.
        artist_id (str | Unset): The id of the artist
        cover_art (str | Unset): A covertArt id.
        play_count (int | Unset): Number of play of the album
        starred (datetime.datetime | Unset): Date the album was added. [ISO 8601]
        year (int | Unset): The album year
        genre (str | Unset): The album genre
        played (datetime.datetime | Unset): Date the album was last played. [ISO 8601]
        user_rating (int | Unset): The user rating of the album. [1-5]
        record_labels (list[RecordLabel] | Unset): The labels producing the album.
        music_brainz_id (str | Unset): The album MusicBrainzID.
        genres (list[ItemGenre] | Unset): The list of all genres of the album.
        artists (list[ArtistID3] | Unset): The list of all album artists of the album.
        display_artist (str | Unset): The single value display artist.
        release_types (list[str] | Unset): The types of this album release. (Album, Compilation, EP, Remix, …).
        moods (list[str] | Unset): The list of all moods of the album.
        sort_name (str | Unset): The album sort name.
        original_release_date (ItemDate | Unset): A date for a media item that may be just a year, or year-month, or
            full date.
        release_date (ItemDate | Unset): A date for a media item that may be just a year, or year-month, or full date.
        is_compilation (bool | Unset): True if the album is a compilation.
        explicit_status (ExplicitStatus | Unset): Returns “explicit”, “clean” or “”. (For songs extracted from tags
            “ITUNESADVISORY”: 1 = explicit, 2 = clean, MP4 “rtng”: 1 or 4 = explicit, 2 = clean. See `albumID3` for albums)
        disc_titles (list[DiscTitle] | Unset): The list of all disc titles of the album.
        song (list[Child] | Unset): The list of songs
    """

    id: str
    name: str
    song_count: int
    duration: int
    created: datetime.datetime
    version: str | Unset = UNSET
    artist: str | Unset = UNSET
    artist_id: str | Unset = UNSET
    cover_art: str | Unset = UNSET
    play_count: int | Unset = UNSET
    starred: datetime.datetime | Unset = UNSET
    year: int | Unset = UNSET
    genre: str | Unset = UNSET
    played: datetime.datetime | Unset = UNSET
    user_rating: int | Unset = UNSET
    record_labels: list[RecordLabel] | Unset = UNSET
    music_brainz_id: str | Unset = UNSET
    genres: list[ItemGenre] | Unset = UNSET
    artists: list[ArtistID3] | Unset = UNSET
    display_artist: str | Unset = UNSET
    release_types: list[str] | Unset = UNSET
    moods: list[str] | Unset = UNSET
    sort_name: str | Unset = UNSET
    original_release_date: ItemDate | Unset = UNSET
    release_date: ItemDate | Unset = UNSET
    is_compilation: bool | Unset = UNSET
    explicit_status: ExplicitStatus | Unset = UNSET
    disc_titles: list[DiscTitle] | Unset = UNSET
    song: list[Child] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        song_count = self.song_count

        duration = self.duration

        created = self.created.isoformat()

        version = self.version

        artist = self.artist

        artist_id = self.artist_id

        cover_art = self.cover_art

        play_count = self.play_count

        starred: str | Unset = UNSET
        if not isinstance(self.starred, Unset):
            starred = self.starred.isoformat()

        year = self.year

        genre = self.genre

        played: str | Unset = UNSET
        if not isinstance(self.played, Unset):
            played = self.played.isoformat()

        user_rating = self.user_rating

        record_labels: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.record_labels, Unset):
            record_labels = []
            for record_labels_item_data in self.record_labels:
                record_labels_item = record_labels_item_data.to_dict()
                record_labels.append(record_labels_item)

        music_brainz_id = self.music_brainz_id

        genres: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.genres, Unset):
            genres = []
            for genres_item_data in self.genres:
                genres_item = genres_item_data.to_dict()
                genres.append(genres_item)

        artists: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.artists, Unset):
            artists = []
            for artists_item_data in self.artists:
                artists_item = artists_item_data.to_dict()
                artists.append(artists_item)

        display_artist = self.display_artist

        release_types: list[str] | Unset = UNSET
        if not isinstance(self.release_types, Unset):
            release_types = self.release_types

        moods: list[str] | Unset = UNSET
        if not isinstance(self.moods, Unset):
            moods = self.moods

        sort_name = self.sort_name

        original_release_date: dict[str, Any] | Unset = UNSET
        if not isinstance(self.original_release_date, Unset):
            original_release_date = self.original_release_date.to_dict()

        release_date: dict[str, Any] | Unset = UNSET
        if not isinstance(self.release_date, Unset):
            release_date = self.release_date.to_dict()

        is_compilation = self.is_compilation

        explicit_status: str | Unset = UNSET
        if not isinstance(self.explicit_status, Unset):
            explicit_status = self.explicit_status.value

        disc_titles: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.disc_titles, Unset):
            disc_titles = []
            for disc_titles_item_data in self.disc_titles:
                disc_titles_item = disc_titles_item_data.to_dict()
                disc_titles.append(disc_titles_item)

        song: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.song, Unset):
            song = []
            for song_item_data in self.song:
                song_item = song_item_data.to_dict()
                song.append(song_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "name": name,
                "songCount": song_count,
                "duration": duration,
                "created": created,
            }
        )
        if version is not UNSET:
            field_dict["version"] = version
        if artist is not UNSET:
            field_dict["artist"] = artist
        if artist_id is not UNSET:
            field_dict["artistId"] = artist_id
        if cover_art is not UNSET:
            field_dict["coverArt"] = cover_art
        if play_count is not UNSET:
            field_dict["playCount"] = play_count
        if starred is not UNSET:
            field_dict["starred"] = starred
        if year is not UNSET:
            field_dict["year"] = year
        if genre is not UNSET:
            field_dict["genre"] = genre
        if played is not UNSET:
            field_dict["played"] = played
        if user_rating is not UNSET:
            field_dict["userRating"] = user_rating
        if record_labels is not UNSET:
            field_dict["recordLabels"] = record_labels
        if music_brainz_id is not UNSET:
            field_dict["musicBrainzId"] = music_brainz_id
        if genres is not UNSET:
            field_dict["genres"] = genres
        if artists is not UNSET:
            field_dict["artists"] = artists
        if display_artist is not UNSET:
            field_dict["displayArtist"] = display_artist
        if release_types is not UNSET:
            field_dict["releaseTypes"] = release_types
        if moods is not UNSET:
            field_dict["moods"] = moods
        if sort_name is not UNSET:
            field_dict["sortName"] = sort_name
        if original_release_date is not UNSET:
            field_dict["originalReleaseDate"] = original_release_date
        if release_date is not UNSET:
            field_dict["releaseDate"] = release_date
        if is_compilation is not UNSET:
            field_dict["isCompilation"] = is_compilation
        if explicit_status is not UNSET:
            field_dict["explicitStatus"] = explicit_status
        if disc_titles is not UNSET:
            field_dict["discTitles"] = disc_titles
        if song is not UNSET:
            field_dict["song"] = song

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.artist_id3 import ArtistID3  # noqa: PLC0415
        from ..models.child import Child  # noqa: PLC0415
        from ..models.disc_title import DiscTitle  # noqa: PLC0415
        from ..models.item_date import ItemDate  # noqa: PLC0415
        from ..models.item_genre import ItemGenre  # noqa: PLC0415
        from ..models.record_label import RecordLabel  # noqa: PLC0415

        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        song_count = d.pop("songCount")

        duration = d.pop("duration")

        created = datetime.datetime.fromisoformat(d.pop("created"))

        version = d.pop("version", UNSET)

        artist = d.pop("artist", UNSET)

        artist_id = d.pop("artistId", UNSET)

        cover_art = d.pop("coverArt", UNSET)

        play_count = d.pop("playCount", UNSET)

        _starred = d.pop("starred", UNSET)
        starred: datetime.datetime | Unset
        if isinstance(_starred, Unset):
            starred = UNSET
        else:
            starred = datetime.datetime.fromisoformat(_starred)

        year = d.pop("year", UNSET)

        genre = d.pop("genre", UNSET)

        _played = d.pop("played", UNSET)
        played: datetime.datetime | Unset
        if isinstance(_played, Unset):
            played = UNSET
        else:
            played = datetime.datetime.fromisoformat(_played)

        user_rating = d.pop("userRating", UNSET)

        _record_labels = d.pop("recordLabels", UNSET)
        record_labels: list[RecordLabel] | Unset = UNSET
        if _record_labels is not UNSET:
            record_labels = []
            for record_labels_item_data in _record_labels:
                record_labels_item = RecordLabel.from_dict(record_labels_item_data)

                record_labels.append(record_labels_item)

        music_brainz_id = d.pop("musicBrainzId", UNSET)

        _genres = d.pop("genres", UNSET)
        genres: list[ItemGenre] | Unset = UNSET
        if _genres is not UNSET:
            genres = []
            for genres_item_data in _genres:
                genres_item = ItemGenre.from_dict(genres_item_data)

                genres.append(genres_item)

        _artists = d.pop("artists", UNSET)
        artists: list[ArtistID3] | Unset = UNSET
        if _artists is not UNSET:
            artists = []
            for artists_item_data in _artists:
                artists_item = ArtistID3.from_dict(artists_item_data)

                artists.append(artists_item)

        display_artist = d.pop("displayArtist", UNSET)

        release_types = cast(list[str], d.pop("releaseTypes", UNSET))

        moods = cast(list[str], d.pop("moods", UNSET))

        sort_name = d.pop("sortName", UNSET)

        _original_release_date = d.pop("originalReleaseDate", UNSET)
        original_release_date: ItemDate | Unset
        if isinstance(_original_release_date, Unset):
            original_release_date = UNSET
        else:
            original_release_date = ItemDate.from_dict(_original_release_date)

        _release_date = d.pop("releaseDate", UNSET)
        release_date: ItemDate | Unset
        if isinstance(_release_date, Unset):
            release_date = UNSET
        else:
            release_date = ItemDate.from_dict(_release_date)

        is_compilation = d.pop("isCompilation", UNSET)

        _explicit_status = d.pop("explicitStatus", UNSET)
        explicit_status: ExplicitStatus | Unset
        if isinstance(_explicit_status, Unset):
            explicit_status = UNSET
        else:
            explicit_status = ExplicitStatus(_explicit_status)

        _disc_titles = d.pop("discTitles", UNSET)
        disc_titles: list[DiscTitle] | Unset = UNSET
        if _disc_titles is not UNSET:
            disc_titles = []
            for disc_titles_item_data in _disc_titles:
                disc_titles_item = DiscTitle.from_dict(disc_titles_item_data)

                disc_titles.append(disc_titles_item)

        _song = d.pop("song", UNSET)
        song: list[Child] | Unset = UNSET
        if _song is not UNSET:
            song = []
            for song_item_data in _song:
                song_item = Child.from_dict(song_item_data)

                song.append(song_item)

        album_id3 = cls(
            id=id,
            name=name,
            song_count=song_count,
            duration=duration,
            created=created,
            version=version,
            artist=artist,
            artist_id=artist_id,
            cover_art=cover_art,
            play_count=play_count,
            starred=starred,
            year=year,
            genre=genre,
            played=played,
            user_rating=user_rating,
            record_labels=record_labels,
            music_brainz_id=music_brainz_id,
            genres=genres,
            artists=artists,
            display_artist=display_artist,
            release_types=release_types,
            moods=moods,
            sort_name=sort_name,
            original_release_date=original_release_date,
            release_date=release_date,
            is_compilation=is_compilation,
            explicit_status=explicit_status,
            disc_titles=disc_titles,
            song=song,
        )

        album_id3.additional_properties = d
        return album_id3

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties

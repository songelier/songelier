from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.explicit_status import ExplicitStatus
from ..models.generic_media_type import GenericMediaType
from ..models.media_type import MediaType
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist_id3 import ArtistID3
    from ..models.child_movements_item import ChildMovementsItem
    from ..models.child_works_item import ChildWorksItem
    from ..models.contributor import Contributor
    from ..models.item_genre import ItemGenre
    from ..models.replay_gain import ReplayGain


T = TypeVar("T", bound="Child")


@_attrs_define
class Child:
    """A media.

    Attributes:
        id (str): The id of the media.
        is_dir (bool): The media is a directory
        title (str): The media name.
        parent (str | Unset): The id of the parent (folder/album)
        album (str | Unset): The album name.
        artist (str | Unset): The artist name.
        track (int | Unset): The track number.
        year (int | Unset): The media year.
        genre (str | Unset): The media genre
        cover_art (str | Unset): The coverArt id.
        size (int | Unset): A file size of the media.
        content_type (str | Unset): The mimeType of the media.
        suffix (str | Unset): The file suffix of the media.
        transcoded_content_type (str | Unset): The transcoded mediaType if transcoding should happen.
        transcoded_suffix (str | Unset): The file suffix of the transcoded media.
        duration (int | Unset): The duration of the media in seconds.
        bit_rate (int | Unset): The bitrate of the media.
        bit_depth (int | Unset): The bit depth of the media.
        sampling_rate (int | Unset): The sampling rate of the media.
        channel_count (int | Unset): The number of channels of the media.
        path (str | Unset): The full path of the media.
        is_video (bool | Unset): Media is a video
        user_rating (int | Unset): The user rating of the media [1-5]
        average_rating (float | Unset): The average rating of the media [1.0-5.0]
        play_count (int | Unset): The play count.
        disc_number (int | Unset): The disc number.
        created (datetime.datetime | Unset): Date the media was created. [ISO 8601]
        starred (datetime.datetime | Unset): Date the media was starred. [ISO 8601]
        album_id (str | Unset): The corresponding album id
        artist_id (str | Unset): The corresponding artist id
        type_ (GenericMediaType | Unset): The generic type of media [music/podcast/audiobook/video]
        media_type (MediaType | Unset): Note: If you support `musicBrainzId` you must support this field to ensure
            clients knows what the ID refers to.
        bookmark_position (int | Unset): The bookmark position in seconds
        original_width (int | Unset): The video original Width
        original_height (int | Unset): The video original Height
        played (datetime.datetime | Unset): Date the album was last played. [ISO 8601]
        bpm (int | Unset): The BPM of the song.
        comment (str | Unset): The comment tag of the song.
        sort_name (str | Unset): The song sort name.
        music_brainz_id (str | Unset): The track MusicBrainzID.
        isrc (list[str] | Unset): The track ISRC(s). Example: ['USSM18300073', 'DELV42300297'].
        genres (list[ItemGenre] | Unset): The list of all genres of the song.
        artists (list[ArtistID3] | Unset): The list of all song artists of the song. (Note: Only the required
            `ArtistID3` fields should be returned by default)
        display_artist (str | Unset): The single value display artist.
        album_artists (list[ArtistID3] | Unset): The list of all album artists of the song. (Note: Only the required
            `ArtistID3` fields should be returned by default)
        display_album_artist (str | Unset): The single value display album artist.
        contributors (list[Contributor] | Unset): The list of all contributor artists of the song.
        display_composer (str | Unset): The single value display composer.
        moods (list[str] | Unset): The list of all moods of the song.
        replay_gain (ReplayGain | Unset): The replay gain data of a song. Note: If the data is not present the field
            must be ommited in the answer. (But the replayGain field on Child must always be present)
        explicit_status (ExplicitStatus | Unset): Returns “explicit”, “clean” or “”. (For songs extracted from tags
            “ITUNESADVISORY”: 1 = explicit, 2 = clean, MP4 “rtng”: 1 or 4 = explicit, 2 = clean. See `albumID3` for albums)
        works (list[ChildWorksItem] | Unset): The list of works associated with the song.
        movements (list[ChildMovementsItem] | Unset): The list of movements associated with the song.
        groupings (list[str] | Unset): The list of groupings associated with the song.
    """

    id: str
    is_dir: bool
    title: str
    parent: str | Unset = UNSET
    album: str | Unset = UNSET
    artist: str | Unset = UNSET
    track: int | Unset = UNSET
    year: int | Unset = UNSET
    genre: str | Unset = UNSET
    cover_art: str | Unset = UNSET
    size: int | Unset = UNSET
    content_type: str | Unset = UNSET
    suffix: str | Unset = UNSET
    transcoded_content_type: str | Unset = UNSET
    transcoded_suffix: str | Unset = UNSET
    duration: int | Unset = UNSET
    bit_rate: int | Unset = UNSET
    bit_depth: int | Unset = UNSET
    sampling_rate: int | Unset = UNSET
    channel_count: int | Unset = UNSET
    path: str | Unset = UNSET
    is_video: bool | Unset = UNSET
    user_rating: int | Unset = UNSET
    average_rating: float | Unset = UNSET
    play_count: int | Unset = UNSET
    disc_number: int | Unset = UNSET
    created: datetime.datetime | Unset = UNSET
    starred: datetime.datetime | Unset = UNSET
    album_id: str | Unset = UNSET
    artist_id: str | Unset = UNSET
    type_: GenericMediaType | Unset = UNSET
    media_type: MediaType | Unset = UNSET
    bookmark_position: int | Unset = UNSET
    original_width: int | Unset = UNSET
    original_height: int | Unset = UNSET
    played: datetime.datetime | Unset = UNSET
    bpm: int | Unset = UNSET
    comment: str | Unset = UNSET
    sort_name: str | Unset = UNSET
    music_brainz_id: str | Unset = UNSET
    isrc: list[str] | Unset = UNSET
    genres: list[ItemGenre] | Unset = UNSET
    artists: list[ArtistID3] | Unset = UNSET
    display_artist: str | Unset = UNSET
    album_artists: list[ArtistID3] | Unset = UNSET
    display_album_artist: str | Unset = UNSET
    contributors: list[Contributor] | Unset = UNSET
    display_composer: str | Unset = UNSET
    moods: list[str] | Unset = UNSET
    replay_gain: ReplayGain | Unset = UNSET
    explicit_status: ExplicitStatus | Unset = UNSET
    works: list[ChildWorksItem] | Unset = UNSET
    movements: list[ChildMovementsItem] | Unset = UNSET
    groupings: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        is_dir = self.is_dir

        title = self.title

        parent = self.parent

        album = self.album

        artist = self.artist

        track = self.track

        year = self.year

        genre = self.genre

        cover_art = self.cover_art

        size = self.size

        content_type = self.content_type

        suffix = self.suffix

        transcoded_content_type = self.transcoded_content_type

        transcoded_suffix = self.transcoded_suffix

        duration = self.duration

        bit_rate = self.bit_rate

        bit_depth = self.bit_depth

        sampling_rate = self.sampling_rate

        channel_count = self.channel_count

        path = self.path

        is_video = self.is_video

        user_rating = self.user_rating

        average_rating = self.average_rating

        play_count = self.play_count

        disc_number = self.disc_number

        created: str | Unset = UNSET
        if not isinstance(self.created, Unset):
            created = self.created.isoformat()

        starred: str | Unset = UNSET
        if not isinstance(self.starred, Unset):
            starred = self.starred.isoformat()

        album_id = self.album_id

        artist_id = self.artist_id

        type_: str | Unset = UNSET
        if not isinstance(self.type_, Unset):
            type_ = self.type_.value

        media_type: str | Unset = UNSET
        if not isinstance(self.media_type, Unset):
            media_type = self.media_type.value

        bookmark_position = self.bookmark_position

        original_width = self.original_width

        original_height = self.original_height

        played: str | Unset = UNSET
        if not isinstance(self.played, Unset):
            played = self.played.isoformat()

        bpm = self.bpm

        comment = self.comment

        sort_name = self.sort_name

        music_brainz_id = self.music_brainz_id

        isrc: list[str] | Unset = UNSET
        if not isinstance(self.isrc, Unset):
            isrc = self.isrc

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

        album_artists: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.album_artists, Unset):
            album_artists = []
            for album_artists_item_data in self.album_artists:
                album_artists_item = album_artists_item_data.to_dict()
                album_artists.append(album_artists_item)

        display_album_artist = self.display_album_artist

        contributors: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.contributors, Unset):
            contributors = []
            for contributors_item_data in self.contributors:
                contributors_item = contributors_item_data.to_dict()
                contributors.append(contributors_item)

        display_composer = self.display_composer

        moods: list[str] | Unset = UNSET
        if not isinstance(self.moods, Unset):
            moods = self.moods

        replay_gain: dict[str, Any] | Unset = UNSET
        if not isinstance(self.replay_gain, Unset):
            replay_gain = self.replay_gain.to_dict()

        explicit_status: str | Unset = UNSET
        if not isinstance(self.explicit_status, Unset):
            explicit_status = self.explicit_status.value

        works: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.works, Unset):
            works = []
            for works_item_data in self.works:
                works_item = works_item_data.to_dict()
                works.append(works_item)

        movements: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.movements, Unset):
            movements = []
            for movements_item_data in self.movements:
                movements_item = movements_item_data.to_dict()
                movements.append(movements_item)

        groupings: list[str] | Unset = UNSET
        if not isinstance(self.groupings, Unset):
            groupings = self.groupings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "isDir": is_dir,
                "title": title,
            }
        )
        if parent is not UNSET:
            field_dict["parent"] = parent
        if album is not UNSET:
            field_dict["album"] = album
        if artist is not UNSET:
            field_dict["artist"] = artist
        if track is not UNSET:
            field_dict["track"] = track
        if year is not UNSET:
            field_dict["year"] = year
        if genre is not UNSET:
            field_dict["genre"] = genre
        if cover_art is not UNSET:
            field_dict["coverArt"] = cover_art
        if size is not UNSET:
            field_dict["size"] = size
        if content_type is not UNSET:
            field_dict["contentType"] = content_type
        if suffix is not UNSET:
            field_dict["suffix"] = suffix
        if transcoded_content_type is not UNSET:
            field_dict["transcodedContentType"] = transcoded_content_type
        if transcoded_suffix is not UNSET:
            field_dict["transcodedSuffix"] = transcoded_suffix
        if duration is not UNSET:
            field_dict["duration"] = duration
        if bit_rate is not UNSET:
            field_dict["bitRate"] = bit_rate
        if bit_depth is not UNSET:
            field_dict["bitDepth"] = bit_depth
        if sampling_rate is not UNSET:
            field_dict["samplingRate"] = sampling_rate
        if channel_count is not UNSET:
            field_dict["channelCount"] = channel_count
        if path is not UNSET:
            field_dict["path"] = path
        if is_video is not UNSET:
            field_dict["isVideo"] = is_video
        if user_rating is not UNSET:
            field_dict["userRating"] = user_rating
        if average_rating is not UNSET:
            field_dict["averageRating"] = average_rating
        if play_count is not UNSET:
            field_dict["playCount"] = play_count
        if disc_number is not UNSET:
            field_dict["discNumber"] = disc_number
        if created is not UNSET:
            field_dict["created"] = created
        if starred is not UNSET:
            field_dict["starred"] = starred
        if album_id is not UNSET:
            field_dict["albumId"] = album_id
        if artist_id is not UNSET:
            field_dict["artistId"] = artist_id
        if type_ is not UNSET:
            field_dict["type"] = type_
        if media_type is not UNSET:
            field_dict["mediaType"] = media_type
        if bookmark_position is not UNSET:
            field_dict["bookmarkPosition"] = bookmark_position
        if original_width is not UNSET:
            field_dict["originalWidth"] = original_width
        if original_height is not UNSET:
            field_dict["originalHeight"] = original_height
        if played is not UNSET:
            field_dict["played"] = played
        if bpm is not UNSET:
            field_dict["bpm"] = bpm
        if comment is not UNSET:
            field_dict["comment"] = comment
        if sort_name is not UNSET:
            field_dict["sortName"] = sort_name
        if music_brainz_id is not UNSET:
            field_dict["musicBrainzId"] = music_brainz_id
        if isrc is not UNSET:
            field_dict["isrc"] = isrc
        if genres is not UNSET:
            field_dict["genres"] = genres
        if artists is not UNSET:
            field_dict["artists"] = artists
        if display_artist is not UNSET:
            field_dict["displayArtist"] = display_artist
        if album_artists is not UNSET:
            field_dict["albumArtists"] = album_artists
        if display_album_artist is not UNSET:
            field_dict["displayAlbumArtist"] = display_album_artist
        if contributors is not UNSET:
            field_dict["contributors"] = contributors
        if display_composer is not UNSET:
            field_dict["displayComposer"] = display_composer
        if moods is not UNSET:
            field_dict["moods"] = moods
        if replay_gain is not UNSET:
            field_dict["replayGain"] = replay_gain
        if explicit_status is not UNSET:
            field_dict["explicitStatus"] = explicit_status
        if works is not UNSET:
            field_dict["works"] = works
        if movements is not UNSET:
            field_dict["movements"] = movements
        if groupings is not UNSET:
            field_dict["groupings"] = groupings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.artist_id3 import ArtistID3  # noqa: PLC0415
        from ..models.child_movements_item import ChildMovementsItem  # noqa: PLC0415
        from ..models.child_works_item import ChildWorksItem  # noqa: PLC0415
        from ..models.contributor import Contributor  # noqa: PLC0415
        from ..models.item_genre import ItemGenre  # noqa: PLC0415
        from ..models.replay_gain import ReplayGain  # noqa: PLC0415

        d = dict(src_dict)
        id = d.pop("id")

        is_dir = d.pop("isDir")

        title = d.pop("title")

        parent = d.pop("parent", UNSET)

        album = d.pop("album", UNSET)

        artist = d.pop("artist", UNSET)

        track = d.pop("track", UNSET)

        year = d.pop("year", UNSET)

        genre = d.pop("genre", UNSET)

        cover_art = d.pop("coverArt", UNSET)

        size = d.pop("size", UNSET)

        content_type = d.pop("contentType", UNSET)

        suffix = d.pop("suffix", UNSET)

        transcoded_content_type = d.pop("transcodedContentType", UNSET)

        transcoded_suffix = d.pop("transcodedSuffix", UNSET)

        duration = d.pop("duration", UNSET)

        bit_rate = d.pop("bitRate", UNSET)

        bit_depth = d.pop("bitDepth", UNSET)

        sampling_rate = d.pop("samplingRate", UNSET)

        channel_count = d.pop("channelCount", UNSET)

        path = d.pop("path", UNSET)

        is_video = d.pop("isVideo", UNSET)

        user_rating = d.pop("userRating", UNSET)

        average_rating = d.pop("averageRating", UNSET)

        play_count = d.pop("playCount", UNSET)

        disc_number = d.pop("discNumber", UNSET)

        _created = d.pop("created", UNSET)
        created: datetime.datetime | Unset
        if isinstance(_created, Unset):
            created = UNSET
        else:
            created = datetime.datetime.fromisoformat(_created)

        _starred = d.pop("starred", UNSET)
        starred: datetime.datetime | Unset
        if isinstance(_starred, Unset):
            starred = UNSET
        else:
            starred = datetime.datetime.fromisoformat(_starred)

        album_id = d.pop("albumId", UNSET)

        artist_id = d.pop("artistId", UNSET)

        _type_ = d.pop("type", UNSET)
        type_: GenericMediaType | Unset
        if isinstance(_type_, Unset):
            type_ = UNSET
        else:
            type_ = GenericMediaType(_type_)

        _media_type = d.pop("mediaType", UNSET)
        media_type: MediaType | Unset
        if isinstance(_media_type, Unset):
            media_type = UNSET
        else:
            media_type = MediaType(_media_type)

        bookmark_position = d.pop("bookmarkPosition", UNSET)

        original_width = d.pop("originalWidth", UNSET)

        original_height = d.pop("originalHeight", UNSET)

        _played = d.pop("played", UNSET)
        played: datetime.datetime | Unset
        if isinstance(_played, Unset):
            played = UNSET
        else:
            played = datetime.datetime.fromisoformat(_played)

        bpm = d.pop("bpm", UNSET)

        comment = d.pop("comment", UNSET)

        sort_name = d.pop("sortName", UNSET)

        music_brainz_id = d.pop("musicBrainzId", UNSET)

        isrc = cast(list[str], d.pop("isrc", UNSET))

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

        _album_artists = d.pop("albumArtists", UNSET)
        album_artists: list[ArtistID3] | Unset = UNSET
        if _album_artists is not UNSET:
            album_artists = []
            for album_artists_item_data in _album_artists:
                album_artists_item = ArtistID3.from_dict(album_artists_item_data)

                album_artists.append(album_artists_item)

        display_album_artist = d.pop("displayAlbumArtist", UNSET)

        _contributors = d.pop("contributors", UNSET)
        contributors: list[Contributor] | Unset = UNSET
        if _contributors is not UNSET:
            contributors = []
            for contributors_item_data in _contributors:
                contributors_item = Contributor.from_dict(contributors_item_data)

                contributors.append(contributors_item)

        display_composer = d.pop("displayComposer", UNSET)

        moods = cast(list[str], d.pop("moods", UNSET))

        _replay_gain = d.pop("replayGain", UNSET)
        replay_gain: ReplayGain | Unset
        if isinstance(_replay_gain, Unset):
            replay_gain = UNSET
        else:
            replay_gain = ReplayGain.from_dict(_replay_gain)

        _explicit_status = d.pop("explicitStatus", UNSET)
        explicit_status: ExplicitStatus | Unset
        if isinstance(_explicit_status, Unset):
            explicit_status = UNSET
        else:
            explicit_status = ExplicitStatus(_explicit_status)

        _works = d.pop("works", UNSET)
        works: list[ChildWorksItem] | Unset = UNSET
        if _works is not UNSET:
            works = []
            for works_item_data in _works:
                works_item = ChildWorksItem.from_dict(works_item_data)

                works.append(works_item)

        _movements = d.pop("movements", UNSET)
        movements: list[ChildMovementsItem] | Unset = UNSET
        if _movements is not UNSET:
            movements = []
            for movements_item_data in _movements:
                movements_item = ChildMovementsItem.from_dict(movements_item_data)

                movements.append(movements_item)

        groupings = cast(list[str], d.pop("groupings", UNSET))

        child = cls(
            id=id,
            is_dir=is_dir,
            title=title,
            parent=parent,
            album=album,
            artist=artist,
            track=track,
            year=year,
            genre=genre,
            cover_art=cover_art,
            size=size,
            content_type=content_type,
            suffix=suffix,
            transcoded_content_type=transcoded_content_type,
            transcoded_suffix=transcoded_suffix,
            duration=duration,
            bit_rate=bit_rate,
            bit_depth=bit_depth,
            sampling_rate=sampling_rate,
            channel_count=channel_count,
            path=path,
            is_video=is_video,
            user_rating=user_rating,
            average_rating=average_rating,
            play_count=play_count,
            disc_number=disc_number,
            created=created,
            starred=starred,
            album_id=album_id,
            artist_id=artist_id,
            type_=type_,
            media_type=media_type,
            bookmark_position=bookmark_position,
            original_width=original_width,
            original_height=original_height,
            played=played,
            bpm=bpm,
            comment=comment,
            sort_name=sort_name,
            music_brainz_id=music_brainz_id,
            isrc=isrc,
            genres=genres,
            artists=artists,
            display_artist=display_artist,
            album_artists=album_artists,
            display_album_artist=display_album_artist,
            contributors=contributors,
            display_composer=display_composer,
            moods=moods,
            replay_gain=replay_gain,
            explicit_status=explicit_status,
            works=works,
            movements=movements,
            groupings=groupings,
        )

        child.additional_properties = d
        return child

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

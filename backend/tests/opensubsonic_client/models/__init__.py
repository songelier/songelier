"""Contains all the data models used in inputs/outputs"""

from .album_id3 import AlbumID3
from .album_id3_with_songs import AlbumID3WithSongs
from .album_list import AlbumList
from .album_list_2 import AlbumList2
from .album_list_type import AlbumListType
from .artist import Artist
from .artist_id3 import ArtistID3
from .artist_info_2 import ArtistInfo2
from .artist_with_albums_id3 import ArtistWithAlbumsID3
from .artists_id3 import ArtistsID3
from .child import Child
from .child_movements_item import ChildMovementsItem
from .child_works_item import ChildWorksItem
from .contributor import Contributor
from .create_playlist_response import CreatePlaylistResponse
from .create_playlist_success_response import CreatePlaylistSuccessResponse
from .directory import Directory
from .disc_title import DiscTitle
from .explicit_status import ExplicitStatus
from .generic_media_type import GenericMediaType
from .genre import Genre
from .genres import Genres
from .get_album_list_2_response import GetAlbumList2Response
from .get_album_list_2_success_response import GetAlbumList2SuccessResponse
from .get_album_list_response import GetAlbumListResponse
from .get_album_list_success_response import GetAlbumListSuccessResponse
from .get_album_response import GetAlbumResponse
from .get_album_success_response import GetAlbumSuccessResponse
from .get_artist_info_2_response import GetArtistInfo2Response
from .get_artist_info_2_success_response import GetArtistInfo2SuccessResponse
from .get_artist_response import GetArtistResponse
from .get_artist_success_response import GetArtistSuccessResponse
from .get_artists_response import GetArtistsResponse
from .get_artists_success_response import GetArtistsSuccessResponse
from .get_genres_response import GetGenresResponse
from .get_genres_success_response import GetGenresSuccessResponse
from .get_indexes_response import GetIndexesResponse
from .get_indexes_success_response import GetIndexesSuccessResponse
from .get_internet_radio_stations_response import GetInternetRadioStationsResponse
from .get_internet_radio_stations_success_response import (
    GetInternetRadioStationsSuccessResponse,
)
from .get_license_response import GetLicenseResponse
from .get_license_success_response import GetLicenseSuccessResponse
from .get_music_directory_response import GetMusicDirectoryResponse
from .get_music_directory_success_response import GetMusicDirectorySuccessResponse
from .get_music_folders_response import GetMusicFoldersResponse
from .get_music_folders_success_response import GetMusicFoldersSuccessResponse
from .get_open_subsonic_extensions_response import GetOpenSubsonicExtensionsResponse
from .get_open_subsonic_extensions_success_response import (
    GetOpenSubsonicExtensionsSuccessResponse,
)
from .get_playlist_response import GetPlaylistResponse
from .get_playlist_success_response import GetPlaylistSuccessResponse
from .get_playlists_response import GetPlaylistsResponse
from .get_playlists_success_response import GetPlaylistsSuccessResponse
from .get_random_songs_response import GetRandomSongsResponse
from .get_random_songs_success_response import GetRandomSongsSuccessResponse
from .get_song_response import GetSongResponse
from .get_song_success_response import GetSongSuccessResponse
from .get_songs_by_genre_response import GetSongsByGenreResponse
from .get_songs_by_genre_success_response import GetSongsByGenreSuccessResponse
from .get_starred_2_response import GetStarred2Response
from .get_starred_2_success_response import GetStarred2SuccessResponse
from .get_starred_response import GetStarredResponse
from .get_starred_success_response import GetStarredSuccessResponse
from .get_token_info_response import GetTokenInfoResponse
from .get_token_info_success_response import GetTokenInfoSuccessResponse
from .get_user_response import GetUserResponse
from .get_user_success_response import GetUserSuccessResponse
from .index import Index
from .index_id3 import IndexID3
from .indexes import Indexes
from .internet_radio_station import InternetRadioStation
from .internet_radio_stations import InternetRadioStations
from .item_date import ItemDate
from .item_genre import ItemGenre
from .license_ import License
from .media_type import MediaType
from .music_folder import MusicFolder
from .music_folders import MusicFolders
from .open_subsonic_extension import OpenSubsonicExtension
from .playlist import Playlist
from .playlist_with_songs import PlaylistWithSongs
from .playlists import Playlists
from .post_create_playlist_body import PostCreatePlaylistBody
from .post_delete_playlist_body import PostDeletePlaylistBody
from .post_download_body import PostDownloadBody
from .post_get_album_body import PostGetAlbumBody
from .post_get_album_list_2_body import PostGetAlbumList2Body
from .post_get_album_list_body import PostGetAlbumListBody
from .post_get_artist_body import PostGetArtistBody
from .post_get_artist_info_2_body import PostGetArtistInfo2Body
from .post_get_artists_body import PostGetArtistsBody
from .post_get_cover_art_body import PostGetCoverArtBody
from .post_get_genres_body import PostGetGenresBody
from .post_get_indexes_body import PostGetIndexesBody
from .post_get_internet_radio_stations_body import PostGetInternetRadioStationsBody
from .post_get_license_body import PostGetLicenseBody
from .post_get_music_directory_body import PostGetMusicDirectoryBody
from .post_get_music_folders_body import PostGetMusicFoldersBody
from .post_get_open_subsonic_extensions_body import PostGetOpenSubsonicExtensionsBody
from .post_get_playlist_body import PostGetPlaylistBody
from .post_get_playlists_body import PostGetPlaylistsBody
from .post_get_random_songs_body import PostGetRandomSongsBody
from .post_get_song_body import PostGetSongBody
from .post_get_songs_by_genre_body import PostGetSongsByGenreBody
from .post_get_starred_2_body import PostGetStarred2Body
from .post_get_starred_body import PostGetStarredBody
from .post_get_user_body import PostGetUserBody
from .post_ping_body import PostPingBody
from .post_scrobble_body import PostScrobbleBody
from .post_search_3_body import PostSearch3Body
from .post_set_rating_body import PostSetRatingBody
from .post_star_body import PostStarBody
from .post_stream_body import PostStreamBody
from .post_token_info_body import PostTokenInfoBody
from .post_unstar_body import PostUnstarBody
from .post_update_playlist_body import PostUpdatePlaylistBody
from .record_label import RecordLabel
from .replay_gain import ReplayGain
from .search_3_response import Search3Response
from .search_3_success_response import Search3SuccessResponse
from .search_result_3 import SearchResult3
from .songs import Songs
from .starred import Starred
from .starred_2 import Starred2
from .subsonic_base_response import SubsonicBaseResponse
from .subsonic_error import SubsonicError
from .subsonic_error_code import SubsonicErrorCode
from .subsonic_failure_response import SubsonicFailureResponse
from .subsonic_failure_response_status import SubsonicFailureResponseStatus
from .subsonic_response import SubsonicResponse
from .subsonic_success_response import SubsonicSuccessResponse
from .subsonic_success_response_status import SubsonicSuccessResponseStatus
from .token_info import TokenInfo
from .user import User

__all__ = (
    "AlbumID3",
    "AlbumID3WithSongs",
    "AlbumList",
    "AlbumList2",
    "AlbumListType",
    "Artist",
    "ArtistID3",
    "ArtistInfo2",
    "ArtistsID3",
    "ArtistWithAlbumsID3",
    "Child",
    "ChildMovementsItem",
    "ChildWorksItem",
    "Contributor",
    "CreatePlaylistResponse",
    "CreatePlaylistSuccessResponse",
    "Directory",
    "DiscTitle",
    "ExplicitStatus",
    "GenericMediaType",
    "Genre",
    "Genres",
    "GetAlbumList2Response",
    "GetAlbumList2SuccessResponse",
    "GetAlbumListResponse",
    "GetAlbumListSuccessResponse",
    "GetAlbumResponse",
    "GetAlbumSuccessResponse",
    "GetArtistInfo2Response",
    "GetArtistInfo2SuccessResponse",
    "GetArtistResponse",
    "GetArtistsResponse",
    "GetArtistsSuccessResponse",
    "GetArtistSuccessResponse",
    "GetGenresResponse",
    "GetGenresSuccessResponse",
    "GetIndexesResponse",
    "GetIndexesSuccessResponse",
    "GetInternetRadioStationsResponse",
    "GetInternetRadioStationsSuccessResponse",
    "GetLicenseResponse",
    "GetLicenseSuccessResponse",
    "GetMusicDirectoryResponse",
    "GetMusicDirectorySuccessResponse",
    "GetMusicFoldersResponse",
    "GetMusicFoldersSuccessResponse",
    "GetOpenSubsonicExtensionsResponse",
    "GetOpenSubsonicExtensionsSuccessResponse",
    "GetPlaylistResponse",
    "GetPlaylistsResponse",
    "GetPlaylistsSuccessResponse",
    "GetPlaylistSuccessResponse",
    "GetRandomSongsResponse",
    "GetRandomSongsSuccessResponse",
    "GetSongResponse",
    "GetSongsByGenreResponse",
    "GetSongsByGenreSuccessResponse",
    "GetSongSuccessResponse",
    "GetStarred2Response",
    "GetStarred2SuccessResponse",
    "GetStarredResponse",
    "GetStarredSuccessResponse",
    "GetTokenInfoResponse",
    "GetTokenInfoSuccessResponse",
    "GetUserResponse",
    "GetUserSuccessResponse",
    "Index",
    "Indexes",
    "IndexID3",
    "InternetRadioStation",
    "InternetRadioStations",
    "ItemDate",
    "ItemGenre",
    "License",
    "MediaType",
    "MusicFolder",
    "MusicFolders",
    "OpenSubsonicExtension",
    "Playlist",
    "Playlists",
    "PlaylistWithSongs",
    "PostCreatePlaylistBody",
    "PostDeletePlaylistBody",
    "PostDownloadBody",
    "PostGetAlbumBody",
    "PostGetAlbumList2Body",
    "PostGetAlbumListBody",
    "PostGetArtistBody",
    "PostGetArtistInfo2Body",
    "PostGetArtistsBody",
    "PostGetCoverArtBody",
    "PostGetGenresBody",
    "PostGetIndexesBody",
    "PostGetInternetRadioStationsBody",
    "PostGetLicenseBody",
    "PostGetMusicDirectoryBody",
    "PostGetMusicFoldersBody",
    "PostGetOpenSubsonicExtensionsBody",
    "PostGetPlaylistBody",
    "PostGetPlaylistsBody",
    "PostGetRandomSongsBody",
    "PostGetSongBody",
    "PostGetSongsByGenreBody",
    "PostGetStarred2Body",
    "PostGetStarredBody",
    "PostGetUserBody",
    "PostPingBody",
    "PostScrobbleBody",
    "PostSearch3Body",
    "PostSetRatingBody",
    "PostStarBody",
    "PostStreamBody",
    "PostTokenInfoBody",
    "PostUnstarBody",
    "PostUpdatePlaylistBody",
    "RecordLabel",
    "ReplayGain",
    "Search3Response",
    "Search3SuccessResponse",
    "SearchResult3",
    "Songs",
    "Starred",
    "Starred2",
    "SubsonicBaseResponse",
    "SubsonicError",
    "SubsonicErrorCode",
    "SubsonicFailureResponse",
    "SubsonicFailureResponseStatus",
    "SubsonicResponse",
    "SubsonicSuccessResponse",
    "SubsonicSuccessResponseStatus",
    "TokenInfo",
    "User",
)

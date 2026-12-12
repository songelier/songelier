<script setup lang="ts">
// Songs shown Album by Album, as desktop players' album lists did: the cover on the
// left with Play (in the Collection, "+" to add it to my Library) and a menu
// of actions on the whole Album, the Album's songs
// on the right in track order. Presentational, like SongTable: the parent
// owns the songs (already in Album order), the selection and the actions.
// On a phone, several Albums are a grid of covers, each leading to its page.
import { Check, Ellipsis, Play, Plus, Volume2 } from '@lucide/vue'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import ActionMenu from './ActionMenu.vue'
import AlbumTile from './AlbumTile.vue'
import MarkButton from './MarkButton.vue'
import MenuButton, { type MenuItem } from './MenuButton.vue'
import PhoneAlbum from './PhoneAlbum.vue'
import PlayButton from './PlayButton.vue'
import StarRating from './StarRating.vue'
import {
  albumGroups,
  artistKeyOf,
  artworkUrl,
  formatDuration,
  listLength,
  type Mark,
  songCount,
  type SongRow,
} from '@/music'
import { isPhone } from '@/phone'
import { useRowMenu } from '@/rowMenu'
import { grouped } from '@/songActions'
import type { SelectGesture } from '@/selection'
import type { Scope } from '@/stores/browse'
import type { SongFilter } from '@/stores/trackList'

const props = defineProps<{
  songs: SongRow[]
  scope: Scope
  /** The page shows one Album or artist: don't link to it again. */
  filter?: SongFilter
  selectedIds?: Set<string>
  playingId?: string
  /** An Admin in the Collection: Albums can be deleted for everyone. */
  canDelete?: boolean
  /** The actions on the selected songs, for each song's menu. */
  songMenu?: MenuItem[]
  /** My Playlists, for the Album's Add to Playlist. */
  playlists?: { id: number; name: string }[]
}>()

const emit = defineEmits<{
  select: [id: string, gesture: SelectGesture]
  play: [id: string]
  addToLibrary: [id: string]
  rate: [id: string, stars: number]
  mark: [id: string, mark: Mark | null]
  playAlbum: [key: string]
  playNext: [key: string]
  addToUpNext: [key: string]
  addAlbum: [key: string]
  removeAlbum: [key: string]
  editAlbum: [key: string]
  deleteAlbum: [key: string]
  /** Add the whole Album to a Playlist, or to a new one (null). */
  addAlbumToPlaylist: [key: string, playlistId: number | null]
}>()

const rowMenu = useRowMenu(
  (key) => !!props.selectedIds?.has(key),
  (key) => emit('select', key, { toggle: false, range: false }),
)

const collection = computed(() => props.scope === 'collection')

const albums = computed(() =>
  albumGroups(props.songs).map(({ key, songs }) => {
    const first = songs[0]!
    const inLibrary = songs.filter((s) => s.inLibrary).length
    const discs = [...new Set(songs.map((s) => s.discNumber ?? 1))]
    const year = songs.find((s) => s.year)?.year
    const seconds = songs.reduce((sum, s) => sum + s.seconds, 0)
    return {
      key,
      title: first.album || 'Unknown Album',
      artist: first.albumArtist || 'Unknown Artist',
      cover: songs.find((s) => s.hasArtwork),
      details: [
        year ? String(year) : '',
        `${songCount(songs.length)}, ${listLength(seconds)}`,
        !collection.value || inLibrary === 0
          ? ''
          : inLibrary === songs.length
            ? 'In my Library'
            : `${inLibrary} of ${songCount(songs.length)} in my Library`,
      ].filter(Boolean),
      // Compilations and guest artists: show each song's artist.
      showArtists: songs.some((s) => s.artist !== first.albumArtist),
      discs: discs.map((disc) => ({
        disc,
        label: discs.length > 1 ? `Disc ${disc}` : '',
        songs: songs.filter((s) => (s.discNumber ?? 1) === disc),
      })),
      /** Collection: how many songs aren't in my Library yet. */
      missing: songs.length - inLibrary,
      menu: menu(key, inLibrary, songs.length),
    }
  }),
)

// Grouped like a song's menu (songActions.ts): playing, my Library and
// Playlists, then changing or deleting the Album for everyone.
function menu(key: string, inLibrary: number, songs: number): MenuItem[] {
  const playlists = props.playlists
  const groups: (MenuItem | false | undefined)[][] = [
    [
      { label: 'Play next', action: () => emit('playNext', key) },
      { label: 'Add to Up Next', action: () => emit('addToUpNext', key) },
    ],
    [
      playlists && {
        label: 'Add to Playlist',
        items: [
          ...playlists.map((p) => ({
            label: p.name,
            action: () => emit('addAlbumToPlaylist', key, p.id),
          })),
          {
            label: 'New Playlist from Album',
            divider: playlists.length > 0,
            action: () => emit('addAlbumToPlaylist', key, null),
          },
        ],
      },
      collection.value &&
        inLibrary < songs && {
          label: 'Add Album to my Library',
          action: () => emit('addAlbum', key),
        },
      inLibrary > 0 && {
        label: 'Remove Album from my Library',
        danger: true,
        action: () => emit('removeAlbum', key),
      },
    ],
    [
      // Shared metadata is edited in the Collection only.
      collection.value && { label: 'Edit Album…', action: () => emit('editAlbum', key) },
      collection.value &&
        props.canDelete && {
          label: 'Delete Album from the Collection…',
          danger: true,
          action: () => emit('deleteAlbum', key),
        },
    ],
  ]
  return grouped(groups)
}

function select(id: string, event: MouseEvent) {
  emit('select', id, { toggle: event.metaKey || event.ctrlKey, range: event.shiftKey })
}
</script>

<template>
  <div v-if="isPhone && filter?.album">
    <PhoneAlbum
      v-for="album in albums"
      :key="album.key"
      :album="album"
      :artist-page="{ name: `${scope}-artist`, params: { artist: artistKeyOf(album.key) } }"
      :collection="collection"
      :playing-id="playingId"
      :song-menu="songMenu ?? []"
      @play-album="emit('playAlbum', album.key)"
      @add-album="emit('addAlbum', album.key)"
      @play="(id) => emit('play', id)"
      @select="(id, gesture) => emit('select', id, gesture)"
      @add-to-library="(id) => emit('addToLibrary', id)"
    />
  </div>
  <ul
    v-else-if="isPhone"
    class="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-4 p-4"
    aria-label="Albums"
  >
    <li v-for="album in albums" :key="album.key" class="min-w-0">
      <RouterLink
        :to="{ name: `${scope}-album`, params: { album: album.key } }"
        class="block active:opacity-70"
      >
        <AlbumTile
          :title="album.title"
          :artist="album.artist"
          :artwork-url="album.cover && artworkUrl(album.cover, 'medium')"
        />
      </RouterLink>
    </li>
  </ul>
  <div v-else>
    <article
      v-for="album in albums"
      :key="album.key"
      class="grid grid-cols-[minmax(120px,200px)_1fr] gap-6 border-b border-line px-5 py-6 last:border-b-0"
      :aria-label="`${album.title} by ${album.artist}`"
    >
      <div class="sticky top-4 self-start">
        <!-- Clicking the cover plays the Album; pointing at it shows a Play.
             For the mouse only: the Play button below does the same for
             keyboards and screen readers. -->
        <div
          class="group relative cursor-pointer overflow-hidden rounded-md shadow-sm"
          @click="emit('playAlbum', album.key)"
        >
          <img
            v-if="album.cover"
            :src="artworkUrl(album.cover, 'medium')"
            alt=""
            loading="lazy"
            class="aspect-square w-full bg-mist object-cover"
          />
          <div
            v-else
            class="grid aspect-square w-full place-items-center bg-member-soft font-display text-5xl font-bold text-member"
            aria-hidden="true"
          >
            {{ album.title.charAt(0) }}
          </div>
          <div
            class="absolute inset-0 grid place-items-center bg-black/25 opacity-0 transition-opacity group-hover:opacity-100"
            aria-hidden="true"
          >
            <span
              class="grid size-14 place-items-center rounded-full bg-member text-on-member shadow-lg"
            >
              <Play :size="26" fill="currentColor" class="translate-x-0.5" />
            </span>
          </div>
        </div>
        <div class="mt-3 flex gap-2">
          <PlayButton :label="`Play ${album.title}`" @click="emit('playAlbum', album.key)" />
          <template v-if="collection">
            <button
              v-if="album.missing"
              class="grid size-10 place-items-center rounded-full border border-line bg-panel text-member hover:bg-member-soft"
              :aria-label="`Add ${album.title} to my Library`"
              :title="`Add the ${songCount(album.missing)} not in my Library yet`"
              @click="emit('addAlbum', album.key)"
            >
              <Plus :size="18" :stroke-width="2.5" aria-hidden="true" />
            </button>
            <span
              v-else
              class="grid size-10 place-items-center rounded-full border border-line text-muted"
              role="img"
              :aria-label="`${album.title} is in my Library`"
              :title="`${album.title} is in my Library`"
            >
              <Check :size="18" :stroke-width="2.5" aria-hidden="true" />
            </span>
          </template>
          <MenuButton :label="`More for ${album.title}`" :items="album.menu" />
        </div>
        <p v-if="!filter?.artist" class="mt-3 leading-snug">
          <RouterLink
            :to="{ name: `${scope}-artist`, params: { artist: artistKeyOf(album.key) } }"
            class="text-member underline-offset-2 hover:underline"
            >{{ album.artist }}</RouterLink
          >
        </p>
        <p
          v-for="(line, i) in album.details"
          :key="line"
          class="text-sm leading-snug text-muted"
          :class="{ 'mt-3': i === 0 && filter?.artist }"
        >
          {{ line }}
        </p>
      </div>

      <div class="min-w-0">
        <header class="mb-2">
          <h2 class="font-display text-xl leading-tight font-bold tracking-tight">
            <span v-if="filter?.album">{{ album.title }}</span>
            <RouterLink
              v-else
              :to="{ name: `${scope}-album`, params: { album: album.key } }"
              class="underline-offset-2 hover:underline"
              >{{ album.title }}</RouterLink
            >
          </h2>
        </header>

        <table class="song-rows w-full table-fixed border-collapse text-sm select-none">
          <colgroup>
            <col class="w-8" />
            <col class="w-12" />
            <col />
            <col v-if="album.showArtists" class="w-[32%]" />
            <col class="w-32" />
            <col class="w-16" />
            <col v-if="songMenu" class="w-10" />
          </colgroup>
          <template v-for="part in album.discs" :key="part.disc">
            <tbody v-if="part.label">
              <tr class="disc">
                <th :colspan="(album.showArtists ? 6 : 5) + (songMenu ? 1 : 0)">
                  {{ part.label }}
                </th>
              </tr>
            </tbody>
            <tbody>
              <tr
                v-for="song in part.songs"
                :key="song.id"
                :data-key="song.id"
                draggable="true"
                :class="{
                  selected: selectedIds?.has(song.id),
                  playing: song.id === playingId,
                }"
                @mousedown="$event.shiftKey && $event.preventDefault()"
                @click="select(song.id, $event)"
                @dblclick="emit('play', song.id)"
                @contextmenu="songMenu && rowMenu.fromPointer(song.id, $event)"
              >
                <td class="status">
                  <Volume2 v-if="song.id === playingId" :size="14" aria-label="Playing" />
                  <Check
                    v-else-if="collection && song.inLibrary"
                    :size="14"
                    class="in-library"
                    aria-label="In my Library"
                  />
                  <button
                    v-else-if="collection"
                    class="add-button"
                    :aria-label="`Add ${song.title} to my Library`"
                    @click.stop="emit('addToLibrary', song.id)"
                  >
                    <Plus :size="14" aria-hidden="true" />
                  </button>
                </td>
                <td class="numeric muted-cell">{{ song.trackNumber ?? '' }}</td>
                <td class="title">{{ song.title }}</td>
                <td v-if="album.showArtists" class="muted-cell">{{ song.artist }}</td>
                <td class="rating">
                  <span class="flex items-center gap-1">
                    <MarkButton
                      :mark="song.mark ?? null"
                      :title="song.title"
                      :editable="!collection"
                      @mark="emit('mark', song.id, $event)"
                    />
                    <StarRating
                      :value="song.rating"
                      :editable="!collection"
                      :label="`Rating for “${song.title}”`"
                      @rate="emit('rate', song.id, $event)"
                      @dblclick.stop
                    />
                  </span>
                </td>
                <td class="numeric muted-cell">{{ formatDuration(song.seconds) }}</td>
                <td v-if="songMenu">
                  <button
                    class="row-menu"
                    :aria-label="`Actions for ${song.title}`"
                    aria-haspopup="menu"
                    :aria-expanded="rowMenu.isOpenOn(song.id)"
                    @click.stop="rowMenu.fromButton(song.id, $event.currentTarget as HTMLElement)"
                    @keydown="rowMenu.fromKey(song.id, $event)"
                    @dblclick.stop
                  >
                    <Ellipsis :size="16" aria-hidden="true" />
                  </button>
                </td>
              </tr>
            </tbody>
          </template>
        </table>
      </div>
    </article>
    <Teleport to="body">
      <ActionMenu
        v-if="songMenu && rowMenu.at.value"
        :items="songMenu"
        label="Actions"
        :at="rowMenu.at.value"
        :ignore="rowMenu.opener.value ?? undefined"
        focus="first"
        @close="rowMenu.close"
      />
    </Teleport>
  </div>
</template>

<style scoped>
.disc th {
  height: 34px;
  padding: 8px 10px 0;
  text-align: left;
  font-size: 13px;
  font-weight: 700;
  color: var(--muted);
}
</style>

<script setup lang="ts">
// Everything by one album artist: the actions on all of it, then their
// Albums, Album by Album.
import { Play, Plus, Trash2 } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { api } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import GroupIntro from '@/components/GroupIntro.vue'
import TrackListPage from '@/components/TrackListPage.vue'
import { listLength, songCount } from '@/music'
import { type ArtistRow, browseRoute, type Scope } from '@/stores/browse'
import { usePlayerStore } from '@/stores/player'
import { addAllToLibrary, removeAllFromLibrary } from '@/stores/songChanges'
import {
  filterParams,
  UNREACHABLE,
  useCollectionPartStore,
  useLibraryPartStore,
} from '@/stores/trackList'

const props = defineProps<{ scope: Scope; artistKey: string }>()
const router = useRouter()
const player = usePlayerStore()
const songs = props.scope === 'collection' ? useCollectionPartStore() : useLibraryPartStore()

const artist = ref<ArtistRow>()
const error = ref<string | null>(null)
const busy = ref(false)

async function loadArtist(): Promise<void> {
  try {
    const { artists } = await api<{ artists: ArtistRow[] }>(
      `/${props.scope}/artists?${filterParams({ artist: props.artistKey })}`,
    )
    artist.value = artists[0]
    // Nothing of theirs left here, e.g. after removing it from my Library.
    if (!artist.value) await router.replace(browseRoute(props.scope, 'artists'))
  } catch {
    error.value = UNREACHABLE
  }
}
watch(() => props.artistKey, loadArtist, { immediate: true })

const details = computed(() => {
  const a = artist.value
  if (!a) return []
  const albumCount = `${a.albums} ${a.albums === 1 ? 'Album' : 'Albums'}`
  const lines = [`${albumCount}, ${songCount(a.songs)}, ${listLength(a.seconds)}`]
  if (props.scope === 'collection' && a.in_library > 0)
    lines.push(
      a.in_library === a.songs ? 'All in my Library' : `${songCount(a.in_library)} in my Library`,
    )
  return lines
})

async function change(action: () => Promise<string | null>): Promise<void> {
  busy.value = true
  error.value = await action()
  await loadArtist()
  busy.value = false
}

async function play(): Promise<void> {
  const first = songs.rows[0]
  if (first && artist.value) player.playList(songs.rows, first.id, artist.value.name, songs.allIds)
}
</script>

<template>
  <TrackListPage
    :scope="scope"
    :filter="{ artist: artistKey }"
    layout="albums"
    :playing-from="artist?.name"
    @changed="loadArtist"
  >
    <template #intro>
      <GroupIntro v-if="artist" :title="artist.name || 'Unknown Artist'" :details="details">
        <BaseButton
          variant="primary"
          :disabled="!songs.rows.length"
          :aria-label="`Play everything by ${artist.name}`"
          @click="play"
        >
          <Play :size="16" aria-hidden="true" /> Play all
        </BaseButton>
        <BaseButton
          v-if="scope === 'collection' && artist.in_library < artist.songs"
          :disabled="busy"
          @click="change(() => addAllToLibrary({ artist: artistKey }))"
        >
          <Plus :size="16" aria-hidden="true" /> Add everything to my Library
        </BaseButton>
        <BaseButton
          v-if="artist.in_library > 0"
          variant="danger"
          :disabled="busy"
          :title="`Remove every song by ${artist.name} from my Library. They stay in the Collection.`"
          @click="change(() => removeAllFromLibrary({ artist: artistKey }))"
        >
          <Trash2 :size="16" aria-hidden="true" /> Remove all
        </BaseButton>
        <p v-if="error" class="text-[15px] text-danger" role="alert">{{ error }}</p>
      </GroupIntro>
    </template>
  </TrackListPage>
</template>

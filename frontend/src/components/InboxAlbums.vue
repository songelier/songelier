<script setup lang="ts">
// The Inbox shown Album by Album, like the Albums view: the cover on the left
// with Add to Collection and a menu of the Album's actions, what's wrong with
// it below; the songs on the right, with what's wrong with each. Songs are
// selected as in the song lists; double-click one to edit its tags.
// Presentational: the parent owns the selection and the actions.
import { TriangleAlert } from '@lucide/vue'
import { computed, ref } from 'vue'

import BaseButton from './BaseButton.vue'
import MenuButton from './MenuButton.vue'
import { coverUrl, formatDuration, listLength, songCount } from '@/music'
import { isPhone } from '@/phone'
import type { SelectGesture } from '@/selection'
import type { InboxAlbum } from '@/stores/inbox'

const props = defineProps<{
  albums: InboxAlbum[]
  selectedIds: Set<string>
  busy?: boolean
  /** Songs on their way to the Collection. */
  adding?: Set<number>
}>()

const emit = defineEmits<{
  select: [id: string, gesture: SelectGesture]
  edit: [ids: number[]]
  /** Edit the Album, starting with finding a cover online. */
  findCover: [ids: number[]]
  add: [ids: number[]]
  discard: [ids: number[]]
}>()

// Discarding a whole Album deletes its files, so the menu asks first.
const confirming = ref<string | null>(null)

const blocks = computed(() =>
  props.albums.map((album) => {
    const key = `${album.artist}\u001f${album.album}\u001f${album.held_back}`
    const ids = album.tracks.map((t) => t.id)
    const discs = [...new Set(album.tracks.map((t) => t.disc_number ?? 1))]
    const year = album.tracks.find((t) => t.year)?.year
    const seconds = album.tracks.reduce((sum, t) => sum + t.seconds, 0)
    return {
      key,
      album,
      ids,
      adding: ids.some((id) => props.adding?.has(id)),
      title: album.album || 'Unknown Album',
      cover: album.tracks.find((t) => t.has_artwork),
      details: [
        album.artist || 'Unknown Artist',
        year ? String(year) : '',
        `${songCount(album.tracks.length)}, ${listLength(seconds)}`,
      ].filter(Boolean),
      showArtists: album.tracks.some((t) => t.artist !== album.artist),
      // Only when some song has something wrong, to leave titles the room.
      showWarnings: album.tracks.some((t) => t.warnings.length),
      discs: discs.map((disc) => ({
        disc,
        label: discs.length > 1 ? `Disc ${disc}` : '',
        tracks: album.tracks.filter((t) => (t.disc_number ?? 1) === disc),
      })),
      menu: [
        { label: 'Edit Album…', action: () => emit('edit', ids) },
        { label: 'Discard Album…', danger: true, action: () => (confirming.value = key) },
      ],
    }
  }),
)

function select(id: number, event: MouseEvent) {
  // Without those keys, a phone's taps add and remove one at a time.
  const toggle = event.metaKey || event.ctrlKey || isPhone.value
  emit('select', String(id), { toggle, range: event.shiftKey })
}
</script>

<template>
  <div>
    <article
      v-for="block in blocks"
      :key="block.key"
      class="grid grid-cols-[minmax(120px,200px)_1fr] gap-6 border-b border-line px-5 py-6 last:border-b-0 phone:grid-cols-1 phone:gap-4 phone:px-4 phone:py-5"
      :aria-label="`${block.title} by ${block.album.artist || 'Unknown Artist'}`"
    >
      <div class="sticky top-4 self-start phone:static">
        <h2 v-if="isPhone" class="mb-3 font-display text-xl leading-tight font-bold">
          {{ block.title }}
        </h2>
        <img
          v-if="block.cover"
          :src="coverUrl(block.cover.id, 'medium')"
          alt=""
          loading="lazy"
          class="aspect-square w-full rounded-md bg-mist object-cover shadow-sm phone:w-40"
        />
        <div
          v-else
          class="grid aspect-square w-full place-items-center rounded-md bg-member-soft phone:w-40 font-display text-5xl font-bold text-member"
          aria-hidden="true"
        >
          {{ block.title.charAt(0) }}
        </div>

        <div v-if="confirming === block.key" class="mt-3 flex flex-col gap-2" role="group">
          <p class="text-sm font-bold">
            Discard {{ songCount(block.ids.length) }} and their files?
          </p>
          <div class="flex gap-2">
            <BaseButton small @click="confirming = null">Cancel</BaseButton>
            <BaseButton
              small
              variant="danger"
              :disabled="busy"
              @click="((confirming = null), emit('discard', block.ids))"
            >
              Discard
            </BaseButton>
          </div>
        </div>
        <div v-else class="mt-3 flex items-center gap-2">
          <BaseButton
            small
            variant="primary"
            :disabled="busy || block.adding"
            @click="emit('add', block.ids)"
          >
            {{ block.adding ? 'Adding…' : 'Add to Collection' }}
          </BaseButton>
          <MenuButton v-if="!block.adding" :label="`More for ${block.title}`" :items="block.menu" />
        </div>

        <p
          v-for="line in block.details"
          :key="line"
          class="mt-1 text-sm leading-snug text-muted first-of-type:mt-3"
        >
          {{ line }}
        </p>
        <p v-if="block.album.held_back" class="mt-3 text-sm leading-snug">
          Held back by a Migration.
          {{
            block.album.for_member
              ? `It goes into the Library of ${block.album.for_member}.`
              : "It goes into nobody's Library."
          }}
        </p>
        <ul v-if="block.album.warnings.length" class="mt-3 flex flex-col gap-1">
          <li
            v-for="warning in block.album.warnings"
            :key="warning"
            class="flex items-start gap-1.5 text-sm leading-snug text-warning"
          >
            <TriangleAlert :size="14" class="mt-[3px] shrink-0" aria-hidden="true" />
            <span>
              {{ warning }}
              <button
                v-if="warning === 'No artwork'"
                type="button"
                class="ml-1 font-bold text-member hover:underline"
                @click="emit('findCover', block.ids)"
              >
                Find cover…
              </button>
            </span>
          </li>
        </ul>
      </div>

      <div class="min-w-0">
        <header v-if="!isPhone" class="mb-2">
          <h2 class="font-display text-xl leading-tight font-bold tracking-tight">
            {{ block.title }}
          </h2>
        </header>

        <table class="song-rows w-full table-fixed border-collapse text-sm select-none">
          <colgroup>
            <col class="w-12" />
            <col />
            <col v-if="block.showArtists" class="w-[28%]" />
            <col v-if="block.showWarnings" class="w-[30%]" />
            <col class="w-16" />
          </colgroup>
          <template v-for="part in block.discs" :key="part.disc">
            <tbody v-if="part.label">
              <tr class="disc">
                <th :colspan="3 + Number(block.showArtists) + Number(block.showWarnings)">
                  {{ part.label }}
                </th>
              </tr>
            </tbody>
            <tbody>
              <tr
                v-for="track in part.tracks"
                :key="track.id"
                :class="{ selected: selectedIds.has(String(track.id)) }"
                @mousedown="$event.shiftKey && $event.preventDefault()"
                @click="select(track.id, $event)"
                @dblclick="emit('edit', [track.id])"
              >
                <td class="numeric muted-cell">{{ track.track_number ?? '' }}</td>
                <td class="title">
                  <span v-if="track.title">{{ track.title }}</span>
                  <span v-else class="text-muted">{{ track.source_name }}</span>
                </td>
                <td v-if="block.showArtists" class="muted-cell">{{ track.artist }}</td>
                <td v-if="block.showWarnings" class="truncate text-warning">
                  <span v-if="track.warnings.length" class="inline-flex items-center gap-1.5">
                    <TriangleAlert :size="14" class="shrink-0" aria-hidden="true" />
                    {{ track.warnings.join(', ') }}
                  </span>
                </td>
                <td class="numeric muted-cell">{{ formatDuration(track.seconds) }}</td>
              </tr>
            </tbody>
          </template>
        </table>
      </div>
    </article>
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

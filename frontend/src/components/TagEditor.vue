<script setup lang="ts">
// Edit the tags of one song or several at once (such as a whole Album), as
// a desktop player's info window does. With several songs, a field where they differ shows
// "Mixed" and is left alone unless typed in; title and track number are each
// song's own, so they're only offered for one song. Saves only what changed.
import { ImagePlus, Search } from '@lucide/vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'

import BaseButton from './BaseButton.vue'
import CoverSearch from './CoverSearch.vue'
import { coverUrl } from '@/music'
import { useFeaturesStore } from '@/stores/features'
import type { TagChanges, Tags } from '@/stores/inbox'

const props = defineProps<{
  songs: (Tags & { id: number; has_artwork?: boolean; source_name?: string })[]
  busy?: boolean
  error?: string | null
  /** Songs in the Collection: the change is everyone's, and files move. */
  shared?: boolean
  /** Open on finding a cover online, as the Inbox's "No artwork" offers. */
  findCover?: boolean
}>()
const emit = defineEmits<{ save: [changes: TagChanges, cover: File | null]; close: [] }>()

type Field = keyof Tags
// In the order of the form: Artist beside Album artist, Genre beside Year.
const TEXT: Field[] = ['title', 'artist', 'album_artist', 'album', 'genre']
const NUMBERS: Field[] = ['year', 'track_number', 'track_count', 'disc_number', 'disc_count']

const single = computed(() => props.songs.length === 1)

/** The songs' shared value of a field, or undefined where they differ. */
function common(field: Field): Tags[Field] | undefined {
  const values = new Set(props.songs.map((song) => song[field]))
  return values.size === 1 ? [...values][0] : undefined
}

const form = reactive(
  Object.fromEntries(
    [...TEXT, ...NUMBERS].map((field) => [field, String(common(field) ?? '')]),
  ) as Record<Field, string>,
)
const compilation = ref(common('compilation') === true)
const mixedCompilation = common('compilation') === undefined
const changed = reactive(new Set<Field>())

function placeholder(field: Field): string | undefined {
  return common(field) === undefined ? 'Mixed' : undefined
}

const problem = ref<string | null>(null)

function changes(): TagChanges | null {
  const result: Record<string, unknown> = {}
  for (const field of changed) {
    if (field === 'compilation') result.compilation = compilation.value
    else if (TEXT.includes(field)) result[field] = form[field].trim()
    else {
      const text = form[field].trim()
      const number = Number(text)
      const ok =
        text === '' ||
        (field === 'year'
          ? /^\d{4}$/.test(text) && number >= 1000
          : /^\d{1,3}$/.test(text) && number >= 1)
      if (!ok) {
        problem.value =
          field === 'year'
            ? 'The year is four digits, like 1985.'
            : 'Track and disc numbers are whole numbers from 1 to 999.'
        return null
      }
      result[field] = text === '' ? null : number
    }
  }
  problem.value = null
  return result as TagChanges
}

// A new cover: picked here, shown at once, saved with the rest.
const cover = ref<File | null>(null)
const preview = ref<string | null>(null)
const picker = ref<HTMLInputElement>()
const current = computed(() => {
  const song = props.songs.find((s) => s.has_artwork)
  return song ? coverUrl(song.id, 'medium') : null
})

function pick(file: File | undefined) {
  if (!file) return
  if (!['image/jpeg', 'image/png'].includes(file.type)) {
    problem.value = 'Choose a JPEG or PNG image.'
    return
  }
  problem.value = null
  if (preview.value) URL.revokeObjectURL(preview.value)
  cover.value = file
  preview.value = URL.createObjectURL(file)
}
onBeforeUnmount(() => preview.value && URL.revokeObjectURL(preview.value))

// Finding a cover online, by the Album as the form has it now, where the
// server allows it.
const features = useFeaturesStore()
const finding = ref((props.findCover ?? false) && features.coverSearch)
const searchArtist = computed(() =>
  compilation.value ? '' : form.album_artist.trim() || form.artist.trim(),
)

function found(file: File) {
  pick(file)
  finding.value = false
}

function save() {
  const result = changes()
  if (!result) return
  if (Object.keys(result).length === 0 && !cover.value) emit('close')
  else emit('save', result, cover.value)
}

const dialog = ref<HTMLDialogElement>()
onMounted(() => dialog.value?.showModal())

const heading = computed(() =>
  single.value
    ? props.songs[0]!.title || props.songs[0]!.source_name || 'Song info'
    : `${props.songs.length} songs`,
)
const INPUT =
  'h-10 w-full rounded-[10px] border border-line bg-panel px-3 text-base font-normal text-ink placeholder:text-muted focus:border-member focus:shadow-[0_0_0_3px_color-mix(in_oklab,var(--member)_25%,transparent)] focus:outline-none'
const LABELS: Record<Field, string> = {
  title: 'Title',
  artist: 'Artist',
  album: 'Album',
  album_artist: 'Album artist',
  genre: 'Genre',
  year: 'Year',
  track_number: 'Track',
  track_count: 'Track count',
  disc_number: 'Disc',
  disc_count: 'Disc count',
  compilation: 'Compilation',
}
</script>

<template>
  <!-- Esc cancels the dialog. Only its own cancel event: a dismissed file
       picker sends one too, which bubbles up from the cover input. -->
  <dialog
    ref="dialog"
    class="m-auto w-[min(600px,calc(100vw-32px))] rounded-2xl border border-line bg-panel p-0 text-ink shadow-xl backdrop:bg-black/30"
    aria-labelledby="tag-editor-heading"
    @cancel.self.prevent="emit('close')"
  >
    <form class="flex flex-col gap-5 p-6 phone:p-4" novalidate @submit.prevent="save">
      <header class="flex gap-4">
        <div class="flex shrink-0 flex-col items-center gap-1.5">
          <img
            v-if="preview || current"
            :src="preview ?? current ?? undefined"
            alt=""
            class="size-24 rounded-md bg-mist object-cover shadow-sm"
          />
          <div
            v-else
            class="grid size-24 place-items-center rounded-md bg-member-soft text-sm text-muted"
          >
            No cover
          </div>
          <BaseButton type="button" small variant="quiet" @click="picker?.click()">
            <ImagePlus :size="16" aria-hidden="true" /> {{ current || preview ? 'Change' : 'Add' }}
          </BaseButton>
          <BaseButton
            v-if="features.coverSearch"
            type="button"
            small
            variant="quiet"
            @click="finding = true"
          >
            <Search :size="16" aria-hidden="true" /> Find cover…
          </BaseButton>
          <input
            ref="picker"
            type="file"
            accept="image/jpeg,image/png"
            class="hidden"
            aria-label="Cover image"
            @change="pick(($event.target as HTMLInputElement).files?.[0])"
          />
        </div>
        <div class="min-w-0">
          <h2 id="tag-editor-heading" class="truncate font-display text-xl font-bold">
            {{ heading }}
          </h2>
          <p class="text-sm text-muted">
            {{
              single
                ? 'Saved into the file itself.'
                : 'Only the fields you change are saved. The others stay as each song has them.'
            }}
          </p>
          <p v-if="shared" class="mt-1 text-sm text-muted">
            This changes the {{ single ? 'song' : 'songs' }} for everyone in the family, and moves
            the {{ single ? 'file' : 'files' }} to match in the music folder.
          </p>
          <p v-if="preview && !single" class="mt-1 text-sm text-muted">
            The new cover goes on all {{ songs.length }} songs.
          </p>
        </div>
      </header>

      <CoverSearch
        v-if="finding"
        :artist="searchArtist"
        :album="form.album"
        @pick="found"
        @close="finding = false"
      />

      <div class="grid grid-cols-2 gap-x-4 gap-y-3.5">
        <template v-for="field in TEXT" :key="field">
          <label
            v-if="field !== 'title' || single"
            class="flex flex-col gap-1.5 text-sm font-bold"
            :class="{ 'col-span-2': field === 'title' || field === 'album' }"
          >
            {{ LABELS[field] }}
            <input
              v-model="form[field]"
              :class="INPUT"
              :placeholder="placeholder(field)"
              maxlength="500"
              @input="changed.add(field)"
            />
          </label>
        </template>
        <label class="flex flex-col gap-1.5 text-sm font-bold">
          Year
          <input
            v-model="form.year"
            :class="INPUT"
            inputmode="numeric"
            maxlength="4"
            :placeholder="placeholder('year')"
            @input="changed.add('year')"
          />
        </label>

        <fieldset
          v-for="kind in ['track', 'disc'] as const"
          :key="kind"
          class="flex flex-col gap-1.5"
        >
          <legend class="mb-1.5 text-sm font-bold">
            {{ kind === 'track' ? 'Track' : 'Disc' }}
          </legend>
          <div class="flex items-center gap-2 text-sm text-muted">
            <input
              v-if="kind === 'disc' || single"
              v-model="form[`${kind}_number`]"
              :class="INPUT"
              :aria-label="`${LABELS[`${kind}_number`]} number`"
              inputmode="numeric"
              maxlength="3"
              :placeholder="placeholder(`${kind}_number`)"
              @input="changed.add(`${kind}_number`)"
            />
            <span v-else class="w-full">Each song's own</span>
            of
            <input
              v-model="form[`${kind}_count`]"
              :class="INPUT"
              :aria-label="LABELS[`${kind}_count`]"
              inputmode="numeric"
              maxlength="3"
              :placeholder="placeholder(`${kind}_count`)"
              @input="changed.add(`${kind}_count`)"
            />
          </div>
        </fieldset>

        <label class="col-span-2 flex items-center gap-2.5 text-[15px]">
          <input
            v-model="compilation"
            type="checkbox"
            class="size-4 accent-member"
            :indeterminate.prop="mixedCompilation && !changed.has('compilation')"
            @change="changed.add('compilation')"
          />
          Part of a compilation (an Album of songs by various artists)
        </label>
      </div>

      <p v-if="problem || error" class="text-sm text-danger" role="alert">{{ problem || error }}</p>

      <footer class="flex justify-end gap-2">
        <BaseButton type="button" @click="emit('close')">Cancel</BaseButton>
        <BaseButton type="submit" variant="primary" :disabled="busy">Save</BaseButton>
      </footer>
    </form>
  </dialog>
</template>

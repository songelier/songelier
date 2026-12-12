<script setup lang="ts">
// One Album, as one Album block: in My Library only the songs of it I picked,
// in the Collection every copy.
import { computed, watch } from 'vue'
import { useRouter } from 'vue-router'

import TrackListPage from '@/components/TrackListPage.vue'
import { browseRoute, type Scope } from '@/stores/browse'
import { useCollectionPartStore, useLibraryPartStore } from '@/stores/trackList'

const props = defineProps<{ scope: Scope; albumKey: string }>()
const router = useRouter()
const songs = props.scope === 'collection' ? useCollectionPartStore() : useLibraryPartStore()

// Nothing of it left here, e.g. after removing it from my Library.
watch(
  () => songs.loaded && songs.total === 0,
  (gone) => gone && router.replace(browseRoute(props.scope, 'albums')),
)
const title = computed(() => songs.rows[0]?.album)
</script>

<template>
  <TrackListPage
    :scope="scope"
    :filter="{ album: albumKey }"
    layout="albums"
    :playing-from="title"
  />
</template>

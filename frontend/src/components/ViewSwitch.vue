<script setup lang="ts">
// Songs, Albums or Artists of My Library or the Collection, keeping the
// search and the Collection's filters. Choosing the view already shown goes back to its list, e.g. from one
// Album to all of them.
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import SegmentedControl from './SegmentedControl.vue'
import { browseRoute, type BrowseView, filtersOf, type Scope, searchOf } from '@/stores/browse'

const props = defineProps<{ scope: Scope }>()
const route = useRoute()
const router = useRouter()

const view = computed<BrowseView>(() => route.meta.view ?? 'songs')

function show(choice: BrowseView) {
  router.push(browseRoute(props.scope, choice, searchOf(route.query), filtersOf(route.query)))
}
</script>

<template>
  <SegmentedControl
    :model-value="view"
    label="Show"
    :options="[
      { value: 'songs', label: 'Songs' },
      { value: 'albums', label: 'Albums' },
      { value: 'artists', label: 'Artists' },
    ]"
    @choose="show"
  />
</template>

<script setup lang="ts">
// A phone's navigation, in place of the sidebar: My Library, the Collection,
// Playlists, and everything else under More.
import { Ellipsis, ListMusic } from '@lucide/vue'
import { computed, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import ActionSheet from './ActionSheet.vue'
import { added } from '@/additions'
import { useMemberMenu } from '@/memberMenu'
import { useScopeLinks } from '@/scopeLinks'
import { useFeaturesStore } from '@/stores/features'

const props = defineProps<{ memberName?: string; admin?: boolean; inboxCount?: number }>()
const emit = defineEmits<{ logOut: [] }>()

const route = useRoute()
const router = useRouter()
const scopes = useScopeLinks()
const tabs = computed(() => [
  ...scopes.value,
  {
    name: 'Playlists',
    icon: ListMusic,
    to: { name: 'playlists' },
    active: ['playlists', 'playlist'].includes(String(route.name)),
  },
])

const memberMenu = useMemberMenu()
const features = useFeaturesStore()
const moreOpen = ref(false)
const moreButton = ref<HTMLButtonElement>()
const onMorePage = computed(() =>
  ['import', 'discover', 'discover-album', 'settings', 'members', 'migrate'].includes(
    String(route.name),
  ),
)
const more = computed(() => [
  {
    label: props.inboxCount ? `Import music (${props.inboxCount} in your Inbox)` : 'Import music',
    action: () => router.push({ name: 'import' }),
  },
  ...(features.discover
    ? [{ label: 'Discover music', action: () => router.push({ name: 'discover' }) }]
    : []),
  ...added.links.map(({ label, action }) => ({ label, action })),
  ...memberMenu(props.admin, () => emit('logOut')),
])

function closeMore() {
  moreOpen.value = false
  moreButton.value?.focus()
}
</script>

<template>
  <nav
    class="grid grid-cols-4 border-t border-line bg-panel pb-[env(safe-area-inset-bottom)]"
    aria-label="Browse"
  >
    <RouterLink
      v-for="tab in tabs"
      :key="tab.name"
      :to="tab.to"
      class="tab"
      :class="{ active: tab.active }"
      :aria-current="tab.active ? 'page' : undefined"
    >
      <component :is="tab.icon" :size="22" aria-hidden="true" />
      {{ tab.name }}
    </RouterLink>
    <button
      ref="moreButton"
      class="tab"
      :class="{ active: onMorePage }"
      aria-haspopup="dialog"
      :aria-expanded="moreOpen"
      @click="moreOpen = true"
    >
      <span class="relative">
        <Ellipsis :size="22" aria-hidden="true" />
        <span
          v-if="inboxCount"
          class="absolute -top-0.5 -right-1.5 size-2.5 rounded-full bg-member"
          aria-hidden="true"
        ></span>
      </span>
      More
      <span v-if="inboxCount" class="sr-only">, {{ inboxCount }} waiting in your Inbox</span>
    </button>
    <ActionSheet
      v-if="moreOpen"
      :items="more"
      :label="memberName ? `Logged in as ${memberName}` : 'More'"
      @close="closeMore"
    />
  </nav>
</template>

<style scoped>
.tab {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-width: 0;
  height: 54px;
  font-size: 12px;
  color: var(--muted);
}
.tab.active {
  font-weight: 700;
  color: var(--member);
}
</style>

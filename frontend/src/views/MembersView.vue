<script setup lang="ts">
// The family's Members, for Admins: who they are, when they last used the
// app and what they hold, and adding, resetting a password, revoking their
// phone apps' API keys, granting or revoking Admin, and removing. There is
// always at least one Admin, and nobody removes themselves.
import { UserPlus } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import AppDialog from '@/components/AppDialog.vue'
import BaseButton from '@/components/BaseButton.vue'
import MenuButton, { type MenuItem } from '@/components/MenuButton.vue'
import TextField from '@/components/TextField.vue'
import { lastUsed, MIN_PASSWORD_LENGTH } from '@/member'
import { songCount } from '@/music'
import { type MemberRow, useMembersStore } from '@/stores/members'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'

const members = useMembersStore()
const session = useSessionStore()
const preferences = usePreferencesStore()
const router = useRouter()
members.load()

const LAST_ADMIN = 'There must always be at least one Admin.'
const admins = computed(() => members.members.filter((m) => m.admin).length)

function isMe(m: MemberRow): boolean {
  return m.username.toLowerCase() === session.member?.username.toLowerCase()
}

function holds(m: MemberRow): string {
  const parts = [songCount(m.songs)]
  if (m.playlists) parts.push(`${m.playlists} ${m.playlists === 1 ? 'Playlist' : 'Playlists'}`)
  if (m.api_keys) parts.push(keyCount(m.api_keys))
  return parts.join(', ')
}

function keyCount(keys: number): string {
  return `${keys} API ${keys === 1 ? 'key' : 'keys'}`
}

function menu(m: MemberRow): MenuItem[] {
  const lastAdmin = m.admin && admins.value === 1
  return [
    // Your own password is changed in Settings, with the current one.
    ...(isMe(m) ? [] : [{ label: 'Reset password…', action: () => open('password', m) }]),
    {
      label: 'Revoke API keys…',
      unavailable: m.api_keys
        ? undefined
        : `${isMe(m) ? 'You have' : `${m.username} has`} no API keys.`,
      action: () => open('revoke-keys', m),
    },
    { label: 'Reset views…', action: () => open('reset-views', m) },
    m.admin
      ? {
          label: 'Remove Admin',
          unavailable: lastAdmin ? LAST_ADMIN : undefined,
          action: () => (isMe(m) ? open('give-up', m) : setAdmin(m, false)),
        }
      : { label: 'Make Admin', action: () => setAdmin(m, true) },
    {
      label: 'Remove Member…',
      danger: true,
      unavailable: isMe(m) ? "You can't remove yourself. Another Admin can." : undefined,
      action: () => open('remove', m),
    },
  ]
}

// One dialog at a time, about one Member (or none, for adding).
type Dialog = 'add' | 'password' | 'revoke-keys' | 'remove' | 'give-up' | 'reset-views'
const dialog = ref<Dialog | null>(null)
const subject = ref<MemberRow | null>(null)
const name = ref('')
const password = ref('')
const makeAdmin = ref(false)
const problem = ref<string | null>(null)
const busy = ref(false)
const notice = ref<string | null>(null)

function open(which: Dialog, m: MemberRow | null = null) {
  dialog.value = which
  subject.value = m
  name.value = password.value = ''
  makeAdmin.value = false
  problem.value = notice.value = null
}

function close() {
  dialog.value = null
}

async function run(work: () => Promise<string | null>, done?: string) {
  busy.value = true
  problem.value = await work()
  busy.value = false
  if (problem.value) return
  close()
  notice.value = done ?? null
}

function add() {
  if (password.value.length < MIN_PASSWORD_LENGTH) {
    problem.value = `Passwords need at least ${MIN_PASSWORD_LENGTH} characters.`
    return
  }
  const who = name.value.trim()
  run(
    () => members.add(who, password.value, makeAdmin.value),
    `${who} can now log in with the password you chose. They can change it in Settings.`,
  )
}

function resetPassword() {
  const m = subject.value!
  if (password.value.length < MIN_PASSWORD_LENGTH) {
    problem.value = `Passwords need at least ${MIN_PASSWORD_LENGTH} characters.`
    return
  }
  const phones = m.api_keys ? ', phone apps included' : ''
  run(
    () => members.resetPassword(m.id, password.value),
    `${m.username} has a new password and is logged out everywhere${phones}. Tell them the new one.`,
  )
}

// For a lost phone: every phone app using one of the keys stops working.
function revokeKeys() {
  const m = subject.value!
  run(
    () => members.revokeApiKeys(m.id),
    isMe(m)
      ? 'Your phone apps are logged out. You can make new API keys in Settings.'
      : `${m.username}’s phone apps are logged out. They can make new API keys in Settings.`,
  )
}

async function setAdmin(m: MemberRow, admin: boolean) {
  notice.value = null
  const error = await members.setAdmin(m.id, admin)
  if (error) notice.value = error
}

// Columns, sorts and the opening view back to the defaults, for a Member who
// got lost. Your own through the preferences, so this page shows it at once.
function resetViews() {
  const m = subject.value!
  run(
    () => (isMe(m) ? preferences.resetViews() : members.resetViews(m.id)),
    `${isMe(m) ? 'Your' : `${m.username}’s`} views are back to the defaults.`,
  )
}

async function giveUpAdmin() {
  const m = subject.value!
  await run(() => members.setAdmin(m.id, false))
  if (!problem.value) {
    await session.load()
    router.push({ name: 'library' })
  }
}

function remove() {
  const m = subject.value!
  run(() => members.remove(m.id), `${m.username} has been removed.`)
}

/** What removing a Member takes away, and what stays. */
const removal = computed(() => {
  const m = subject.value
  if (!m) return []
  const gone = [`their Library (${songCount(m.songs)})`]
  if (m.playlists) gone.push(`${m.playlists} ${m.playlists === 1 ? 'Playlist' : 'Playlists'}`)
  gone.push('their ratings and play counts')
  const lines = [`${capitalised(list(gone))} will be deleted.`]
  if (m.imported) {
    lines.push(`The ${songCount(m.imported)} they imported stay in the Collection.`)
  }
  if (m.inbox)
    lines.push(`${capitalised(songCount(m.inbox))} waiting in their Inbox will be discarded.`)
  lines.push(`They are logged out everywhere${m.api_keys ? ', phone apps included' : ''}.`)
  return lines
})

function list(parts: string[]): string {
  return parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]!
}

function capitalised(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
</script>

<template>
  <div class="flex max-w-[760px] flex-col gap-4 pb-8">
    <div class="mb-2 flex items-center gap-4">
      <h1 class="font-display text-3xl leading-none font-bold tracking-tight">Members</h1>
      <BaseButton class="ml-auto" @click="open('add')">
        <UserPlus :size="16" aria-hidden="true" /> Add Member
      </BaseButton>
    </div>
    <p v-if="members.error" class="text-[15px] text-danger" role="alert">{{ members.error }}</p>
    <p v-if="notice" class="text-[15px] text-muted" role="status">{{ notice }}</p>

    <ul v-if="members.loaded" class="rounded-2xl border border-line bg-panel">
      <li
        v-for="m in members.members"
        :key="m.id"
        class="flex items-center gap-3 border-line px-5 py-3.5 not-last:border-b"
      >
        <span
          class="size-3 shrink-0 rounded-full"
          :style="{ background: `var(--${m.color})` }"
          :title="`Colour: ${m.color}`"
        ></span>
        <div class="min-w-0 flex-1">
          <p class="flex flex-wrap items-center gap-2">
            <span class="truncate font-bold">{{ m.username }}</span>
            <span
              v-if="m.admin"
              class="rounded-full bg-member-soft px-2 text-xs leading-5 font-bold text-member"
              >Admin</span
            >
            <span v-if="isMe(m)" class="text-sm text-muted">You</span>
          </p>
          <p class="text-sm text-muted">{{ holds(m) }}</p>
        </div>
        <p class="w-28 shrink-0 text-right text-sm text-muted" :title="m.last_seen_at ?? undefined">
          {{ lastUsed(m.last_seen_at) }}
        </p>
        <MenuButton :label="`More for ${m.username}`" :items="menu(m)" end />
      </li>
    </ul>
  </div>

  <AppDialog v-if="dialog === 'add'" title="Add a Member" @close="close">
    <form class="flex flex-col gap-4" novalidate @submit.prevent="add">
      <TextField v-model="name" label="Name" autocomplete="off" required />
      <TextField
        v-model="password"
        label="First password"
        type="password"
        autocomplete="new-password"
        required
      />
      <p class="-mt-2 text-sm text-muted">
        At least {{ MIN_PASSWORD_LENGTH }} characters. They can change it in Settings.
      </p>
      <label class="flex items-center gap-2.5 text-[15px]">
        <input v-model="makeAdmin" type="checkbox" class="size-4 accent-member" />
        Admin (can manage Members)
      </label>
      <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
      <div class="flex justify-end gap-2">
        <BaseButton type="button" @click="close">Cancel</BaseButton>
        <BaseButton variant="primary" type="submit" :disabled="busy || !name.trim()">
          Add Member
        </BaseButton>
      </div>
    </form>
  </AppDialog>

  <AppDialog
    v-if="dialog === 'password' && subject"
    :title="`New password for ${subject.username}`"
    @close="close"
  >
    <form class="flex flex-col gap-4" novalidate @submit.prevent="resetPassword">
      <p class="text-[15px]">
        {{
          subject.api_keys
            ? "They'll be logged out everywhere, phone apps included: their API keys are revoked. They log in again with the new password."
            : "They'll be logged out everywhere and log in again with the new password."
        }}
      </p>
      <TextField
        v-model="password"
        label="New password"
        type="password"
        autocomplete="new-password"
        required
      />
      <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
      <div class="flex justify-end gap-2">
        <BaseButton type="button" @click="close">Cancel</BaseButton>
        <BaseButton variant="primary" type="submit" :disabled="busy">Set password</BaseButton>
      </div>
    </form>
  </AppDialog>

  <AppDialog
    v-if="dialog === 'revoke-keys' && subject"
    :title="isMe(subject) ? 'Revoke your API keys?' : `Revoke ${subject.username}’s API keys?`"
    @close="close"
  >
    <p class="text-[15px]">
      The phone apps using {{ isMe(subject) ? 'your' : 'their' }}
      {{ keyCount(subject.api_keys) }} stop working at once, as for a lost phone.
      {{ isMe(subject) ? 'You' : 'They' }} can make new keys in Settings, under Phone apps.
    </p>
    <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="close">Cancel</BaseButton>
      <BaseButton variant="danger" :disabled="busy" @click="revokeKeys">Revoke keys</BaseButton>
    </div>
  </AppDialog>

  <AppDialog
    v-if="dialog === 'remove' && subject"
    :title="`Remove ${subject.username}?`"
    @close="close"
  >
    <ul class="flex flex-col gap-1.5 text-[15px]">
      <li v-for="line in removal" :key="line">{{ line }}</li>
    </ul>
    <p class="text-[15px] font-bold">This can't be undone.</p>
    <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="close">Cancel</BaseButton>
      <BaseButton variant="danger" :disabled="busy" @click="remove">
        Remove {{ subject.username }}
      </BaseButton>
    </div>
  </AppDialog>

  <AppDialog
    v-if="dialog === 'reset-views' && subject"
    :title="isMe(subject) ? 'Reset your views?' : `Reset ${subject.username}’s views?`"
    @close="close"
  >
    <p class="text-[15px]">
      Every song list goes back the way it started: its columns and their order, how it's sorted,
      and the view the app opens on. Ratings, Playlists and the Library stay as they are.
    </p>
    <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="close">Cancel</BaseButton>
      <BaseButton variant="primary" :disabled="busy" @click="resetViews">Reset views</BaseButton>
    </div>
  </AppDialog>

  <AppDialog v-if="dialog === 'give-up' && subject" title="Stop being an Admin?" @close="close">
    <p class="text-[15px]">
      You'll no longer be able to manage Members. Another Admin can make you one again.
    </p>
    <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
    <div class="flex justify-end gap-2">
      <BaseButton @click="close">Cancel</BaseButton>
      <BaseButton variant="danger" :disabled="busy" @click="giveUpAdmin">Remove Admin</BaseButton>
    </div>
  </AppDialog>
</template>

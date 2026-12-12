<script setup lang="ts">
// The family's Members, for Admins: who they are, when they last used the
// app and what they hold, and adding, making a link for choosing a password,
// changing their email address, revoking their phone apps' API keys, granting
// or revoking Admin, and removing. There is always at least one Admin who can
// log in, and nobody removes themselves.
import { UserPlus } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import AppDialog from '@/components/AppDialog.vue'
import BaseButton from '@/components/BaseButton.vue'
import LinkDialog from '@/components/LinkDialog.vue'
import MenuButton, { type MenuItem } from '@/components/MenuButton.vue'
import TextField from '@/components/TextField.vue'
import { hasPassed, lastUsed, linkTime } from '@/member'
import { songCount } from '@/music'
import { isPhone } from '@/phone'
import { useFeaturesStore } from '@/stores/features'
import { type MemberRow, type NewLink, useMembersStore } from '@/stores/members'
import { usePreferencesStore } from '@/stores/preferences'
import { useSessionStore } from '@/stores/session'

const members = useMembersStore()
const session = useSessionStore()
const features = useFeaturesStore()
const preferences = usePreferencesStore()
const router = useRouter()
members.load()

const LAST_ADMIN = 'There must always be at least one Admin.'
const admins = computed(() => members.members.filter((m) => m.admin && m.can_log_in).length)

function isMe(m: MemberRow): boolean {
  return m.username.toLowerCase() === session.member?.username.toLowerCase()
}

/** What they hold; for someone who hasn't joined, that they are invited. */
function about(m: MemberRow): string {
  const what = m.invited ? 'Invited' : holds(m)
  if (!m.email) return what
  const unconfirmed = features.mail && !m.invited && !m.email_confirmed
  return `${what} · ${m.email}${unconfirmed ? ' (not confirmed)' : ''}`
}

/** Where an instance sends mail, logging in takes a code that is mailed. */
function needsEmail(m: MemberRow): string | null {
  return features.mail && m.can_log_in && !m.email ? "Can't log in without an email address" : null
}

/** How their invite or reset link is doing. Nothing about one that expired
 * while they can log in with their password anyway. */
function linkStatus(m: MemberRow): string | null {
  if (!m.link_expires_at) return needsEmail(m)
  if (!hasPassed(m.link_expires_at)) {
    const kind = m.invited ? 'Invite link' : 'Password reset link'
    return `${kind} works until ${linkTime(m.link_expires_at)}`
  }
  if (m.can_log_in) return needsEmail(m)
  return `Can't log in: the ${m.invited ? 'invite' : 'reset'} link has expired`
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
  const lastAdmin = m.admin && m.can_log_in && admins.value === 1
  return [
    // Your own are changed in Settings, with your current password.
    ...(isMe(m)
      ? []
      : [
          {
            label: m.invited ? 'New invite link…' : 'Reset password…',
            action: () => open('link', m),
          },
          { label: 'Change email address…', action: () => open('email', m) },
        ]),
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
type Dialog = 'add' | 'link' | 'email' | 'revoke-keys' | 'remove' | 'give-up' | 'reset-views'
const dialog = ref<Dialog | null>(null)
const subject = ref<MemberRow | null>(null)
const name = ref('')
const email = ref('')
const makeAdmin = ref(false)
const logOut = ref(false)
const send = ref(true) // the link by mail, when it can be
// The link just made, until the Admin is done with it.
const made = ref<NewLink | null>(null)
const problem = ref<string | null>(null)
const busy = ref(false)
const notice = ref<string | null>(null)

function open(which: Dialog, m: MemberRow | null = null) {
  dialog.value = which
  subject.value = m
  name.value = ''
  email.value = m?.email ?? ''
  makeAdmin.value = logOut.value = false
  send.value = true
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

// An invite link goes to any address, as the account is still empty; a reset
// link only to one the Member has confirmed, and not when someone else may
// have taken over the account.
const canMailInvite = computed(() => features.mail && !!email.value.trim())
const canMailLink = computed(() => {
  const m = subject.value
  return !!m?.email && features.mail && (m.invited || (m.email_confirmed && !logOut.value))
})

/** Make a link. If it wasn't mailed, show it in place of the dialog. */
async function runForLink(work: () => Promise<NewLink | { error: string }>) {
  let mailed: NewLink | null = null
  await run(async () => {
    const result = await work()
    if ('error' in result) return result.error
    if (result.mailed_to) mailed = result
    else made.value = result
    return null
  })
  if (mailed) notice.value = sentNotice(mailed)
}

function sentNotice({ member, mailed_to, expires_at }: NewLink): string {
  return `The link for ${member.username} was sent to ${mailed_to}. It works until ${linkTime(expires_at)}.`
}

function add() {
  runForLink(() =>
    members.add(name.value.trim(), email.value, makeAdmin.value, canMailInvite.value && send.value),
  )
}

function makeLink() {
  const m = subject.value!
  runForLink(() => members.makeLink(m.id, logOut.value, canMailLink.value && send.value))
}

function changeEmail() {
  const m = subject.value!
  run(() => members.change(m.id, { email: email.value }))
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
  const error = await members.change(m.id, { admin })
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
  await run(() => members.change(m.id, { admin: false }))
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
        class="flex items-center gap-3 border-line px-5 py-3.5 not-last:border-b phone:px-4"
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
          <p class="text-sm break-words text-muted">{{ about(m) }}</p>
          <p v-if="isPhone" class="text-sm text-muted">Last used: {{ lastUsed(m.last_seen_at) }}</p>
          <p v-if="linkStatus(m)" class="text-sm text-muted">{{ linkStatus(m) }}</p>
        </div>
        <p
          v-if="!isPhone"
          class="w-28 shrink-0 text-right text-sm text-muted"
          :title="m.last_seen_at ?? undefined"
        >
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
        v-model="email"
        :label="features.mail ? 'Email address' : 'Email address (optional)'"
        type="email"
        autocomplete="off"
        maxlength="254"
      />
      <label v-if="canMailInvite" class="flex items-center gap-2.5 text-[15px]">
        <input v-model="send" type="checkbox" class="size-4 accent-member" />
        Mail them the invite link
      </label>
      <p class="-mt-2 text-sm text-muted">
        {{
          canMailInvite && send
            ? 'With the link they choose their own password.'
            : 'You get a link to send them, with which they choose their own password.'
        }}
      </p>
      <label class="flex items-center gap-2.5 text-[15px]">
        <input v-model="makeAdmin" type="checkbox" class="size-4 accent-member" />
        Admin (can manage Members)
      </label>
      <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
      <div class="flex justify-end gap-2">
        <BaseButton type="button" @click="close">Cancel</BaseButton>
        <BaseButton
          variant="primary"
          type="submit"
          :disabled="busy || !name.trim() || (features.mail && !email.trim())"
        >
          Add Member
        </BaseButton>
      </div>
    </form>
  </AppDialog>

  <LinkDialog v-if="made" :made="made" @close="made = null" />

  <AppDialog
    v-if="dialog === 'link' && subject"
    :title="
      subject.invited
        ? `New invite link for ${subject.username}?`
        : `Reset ${subject.username}’s password?`
    "
    @close="close"
  >
    <form class="flex flex-col gap-4" @submit.prevent="makeLink">
      <p v-if="subject.invited" class="text-[15px]">
        The link you made before stops working. The new one works for 7 days.
      </p>
      <template v-else>
        <p class="text-[15px]">
          {{ canMailLink && send ? 'They get a link' : 'You get a link to send them' }}, with which
          they choose a new password. It works for 1 day.
          <template v-if="subject.can_log_in">
            Nothing changes until they use it. Then they're logged out on their other devices{{
              subject.api_keys ? ' and phone apps' : ''
            }}.
          </template>
        </p>
        <label v-if="subject.can_log_in" class="flex items-start gap-2.5 text-[15px]">
          <input v-model="logOut" type="checkbox" class="mt-1 size-4 shrink-0 accent-member" />
          <span>
            Log them out everywhere now
            <span class="block text-sm text-muted">
              For a stolen password or device. They can't log in until they use the link.
            </span>
          </span>
        </label>
      </template>
      <label v-if="canMailLink" class="flex items-start gap-2.5 text-[15px]">
        <input v-model="send" type="checkbox" class="mt-1 size-4 shrink-0 accent-member" />
        <span class="min-w-0 break-words">Mail it to {{ subject.email }}</span>
      </label>
      <p v-else-if="features.mail && subject.email && !logOut" class="text-sm text-muted">
        It can't be mailed, as they haven't confirmed their email address.
      </p>
      <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
      <div class="flex justify-end gap-2">
        <BaseButton type="button" @click="close">Cancel</BaseButton>
        <BaseButton variant="primary" type="submit" :disabled="busy">
          {{ canMailLink && send ? 'Send link' : 'Make link' }}
        </BaseButton>
      </div>
    </form>
  </AppDialog>

  <AppDialog
    v-if="dialog === 'email' && subject"
    :title="`${subject.username}’s email address`"
    @close="close"
  >
    <form class="flex flex-col gap-4" novalidate @submit.prevent="changeEmail">
      <TextField
        v-model="email"
        label="Email address"
        type="email"
        autocomplete="off"
        maxlength="254"
      />
      <p class="-mt-2 text-sm text-muted">
        {{
          features.mail
            ? 'The codes for logging in are mailed there.'
            : 'Leave it empty to remove it.'
        }}
      </p>
      <p v-if="problem" class="text-[15px] text-danger" role="alert">{{ problem }}</p>
      <div class="flex justify-end gap-2">
        <BaseButton type="button" @click="close">Cancel</BaseButton>
        <BaseButton variant="primary" type="submit" :disabled="busy">Save</BaseButton>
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

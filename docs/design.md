# Design: Household Classic

The app's visual style, chosen in ticket 02 from three prototypes (Classic, Household and Household Classic). It is Household's calm, modern look and layout with the conventions of classic desktop music players for working with music. See it live on the dev-only style page at `/style` (`npm run dev`).

## Principles

- **Content first.** The song list and the music are what people look at. Chrome stays quiet; the logged-in Member is shown, but never loudly.
- **Desktop music player conventions where they help.** A dense, sortable song table with zebra rows, an LCD-style now-playing display, and a status line ("36 songs, 3.1 hours").
- **The Member's colour tints the app.** Each Member has a colour, and it marks what belongs to the current session: the player bar, selected rows, active navigation, primary buttons, stars and focus rings. On a shared device it shows whose session it is without anyone reading a name.
- **Easy to use.** Legible type, generous hit areas outside the table, plain wording in sentence case.

## Tokens

Defined in `frontend/src/assets/main.css` as CSS variables, exposed to Tailwind as utilities. Components use the semantic names, never raw hex values, so light mode, dark mode and the Member colour switch without `dark:` variants.

| Token | Utility examples | Use |
|---|---|---|
| `mist` | `bg-mist` | App background behind panels |
| `panel` | `bg-panel` | Sidebar, table, cards, inputs |
| `stripe` | `bg-stripe` | Zebra rows |
| `line` | `border-line` | Borders, dividers, empty stars |
| `ink` | `text-ink` | Primary text |
| `muted` | `text-muted` | Secondary text, column headers, hints |
| `member` | `bg-member`, `text-member` | The logged-in Member's colour |
| `on-member` | `text-on-member` | Text and icons on `member` |
| `member-soft` | `bg-member-soft` | Quiet tint: active navigation, hover, artwork placeholders |
| `lcd` | `bg-lcd` | The now-playing display |
| `danger` | `text-danger` | Error messages |
| `warning` | `text-warning` | Warnings that don't block anything, such as Inbox warnings |

**Dark mode** follows the system. `data-theme="light"` or `data-theme="dark"` on `<html>` forces one (the style page uses this).

**Member colours:** cobalt (default), teal, plum, amber, rose, forest, each with a light-mode and a dark-mode value. Set with `data-member-color` on `<html>`.

**Member settings:** each Member has a colour (picked for them when created, changeable) and a theme (same as this device, light or dark), stored on the server and chosen on the Settings page. `applyAppearance` in `frontend/src/member.ts` sets both attributes for the logged-in Member; logged out, the app uses the system theme and cobalt. New per-Member preferences belong on the same page and the same `PATCH /api/me`.

## Type

- **Atkinson Hyperlegible Next** (`font-sans`, the default) for all text: 16px base, 14px in the song table, 13px for column headers and the status line.
- **Bricolage Grotesque** (`font-display`) only for headings and the My Library / Collection switch: page titles at 30px bold with tight tracking, section headings at 22px. The app's name, Songelier, is set in it at 48px above the login form, with "Music without Noise" under it in muted text.
- Both fonts are bundled with the app (`@fontsource-variable`), never loaded from a CDN.
- Numbers in tables use tabular figures and are right-aligned.

## Layout

```
┌────────────┬──────────────────────────────────────────────┐
│ My Library │ My Library  [Songs|Albums]        [ Search ] │
│ Collection │ ┌──────────────────────────────────────────┐ │
│            │ │ Name      Time  Artist  Album  ★  Plays  │ │
│ Playlists  │ │ ...zebra rows, selected row in colour... │ │
│  ...       │ └──────────── 36 songs, 3.1 hours ─────────┘ │
│ Import     │                                              │
│ M Miles   ⇄│                                              │
├────────────┴──────────────────────────────────────────────┤
│ ⏮ ⏯ ⏭ 🔈──   [ cover  Title / Artist — Album  ▬▬▬ ]  ⤨ ⟲ Up next │
└───────────────────────────────────────────────────────────┘
```

- The sidebar is 272px: Music (My Library, the Collection, Import, with the number of songs waiting in the Inbox, and Discover, when the server has a source), then Playlists, both lists under small headings, and the Member row at the very bottom: their initial and name, and a small "⋯" with Settings, Members and Migrate music (both for Admins only) and Log out. Songs dragged onto a Playlist there are added to it; onto "New playlist", they make a new one, which opens to be named.
- The player bar spans the full width in the Member's colour and sits outside the router.
- Song table rows are 30px tall. Selected rows use `member` with `on-member` text; selection works as in desktop apps (click, Cmd/Ctrl-click, Shift-click). Empty stars and unmarked hearts only appear on hover.

### On a phone

The layout above relies on double-clicks, hovering, dragging and wide tables, so a phone has a layout of its own in the same app, with the same addresses, stores and player. It shows in windows narrower than 768px and on phones held sideways. The conditions are in `phone.ts` (`isPhone`, where a phone needs another component) and `assets/main.css` (the `phone:` variant, where it only needs other sizes). Change them together.

```
┌──────────────────────┐   ┌──────────────────────┐
│ My Library    ⇅ Sort │   │ ⌄   From My Library ⋯│
│ [ Search           ] │   │ ┌──────────────────┐ │
│ [Songs|Albums|Artists]   │ │      cover       │ │
│ Title           4:12 │   │ └──────────────────┘ │
│ Artist — Album  5★  ⋯│   │ Title              ♡ │
│ ...                  │   │ Artist — Album       │
├──────────────────────┤   │ ★★★★☆                │
│ ▣ Title / Artist ⏸ ⏭ │   │ ━━━━━●─────────────  │
├──────────────────────┤   │  ⤨   ⏮   ⏸   ⏭   ⟲  │
│  ♫     ▥     ≡    ⋯  │   │       Up Next        │
└──────────────────────┘   └──────────────────────┘
```

- `TabBar` takes the place of the sidebar: My Library, Collection, Playlists (a page of its own), and More with the rest. `MiniPlayer` sits above it while something plays, and opens `NowPlaying`, the full player, at `#player`, so Back closes it.
- `SongList` takes the place of `SongTable`: a tap plays, and "⋯" opens the song's actions. Several Albums are a grid of covers; one Album is a `PhoneAlbum`. Sorting is a menu (`sortMenu` in `columns.ts`).
- Every menu is an `ActionSheet`, coming up from the bottom of the screen. `MenuButton` chooses it by itself.
- The page scrolls as a whole, its heading included, and lists go from edge to edge.
- Everything to tap is at least 44px high. Fields have 16px text, or an iPhone zooms in on them.
- Left out: selecting several songs (except in the Inbox, where a tap selects), dragging, moving songs within Up Next, choosing columns and the volume.

Covers are fetched at the size they show at (`coverUrl` in `music.ts`), not whole.

Going back to a list returns to the place it was left at, on every screen (`keepPlace.ts`).

## Components

All in `frontend/src/components/`: `AppSidebar`, `PlayerBar`, `SongTable` (with `unsorted` for a Playlist's own order, `draggable` rows, `dropBefore` to show where dragged songs would land, `menu` for each row's "⋯" and right-click menu, `positions` for a Playlist's "#" column, and `columns` with `chooseColumns` for the Member's own columns: the header's "⋯" or right-clicking a header shows or hides them, dragging a header moves one), `StarRating` (shows or, with `editable`, sets 0-5 stars), `MarkButton` (loved, disliked or neither), `AlbumTile`, `BaseButton` (primary, secondary, quiet, and danger for removing or deleting), `TextField`, `SearchField`, `SegmentedControl`, `ColorPicker`, `MemberRow` (the name and a small "⋯" menu), `AppDialog` (a modal with a heading, for short forms and confirmations such as those on the Members page), `LoggedInDevices` (Settings' list of where the Member is logged in), `LinkDialog` (shows the invite or reset link just made, to copy and send), `DuplicatesDialog` (asks before adding songs a Playlist already holds: add them anyway, add only the new ones, or cancel), `CoverSearch` (finds a cover online inside the tag editor: editable artist and album, up to six covers with their sizes), `DeleteSongsDialog` (confirms deleting songs or an Album from the Collection, naming whose Libraries and Playlists lose them), `InboxAlbums` (the Inbox Album by Album, laid out like `AlbumBlocks`, with round buttons to play, add to the Collection, edit and discard each Album, the warnings, and for an Album that a Migration held back, whose Library it goes into), `InboxSongs` (the Inbox as one sortable list, where songs that their tags split over several Albums are side by side; the Import page switches between the two), `TagEditor` (the dialog for editing the tags and cover of one song or several, in the Inbox and, with `shared`, the Collection: "Mixed" where they differ, only changed fields saved), `BrowseFrame` (every browsing page: the title, `BrowseSearch` in the middle and `ViewSwitch` for Songs, Albums and Artists on the right, the scrolling panel, and the bar under it showing the status or the actions on selected songs; a page without a scope, such as a Playlist, gives its own heading and has no search or switch), `TrackListPage` (songs of My Library or the Collection, or of one Album or artist, as a table or Album by Album), `AlbumBlocks` (songs Album by Album: cover, `PlayButton`, in the Collection a round "+" (or ✓) for my Library, and `MenuButton` on the left, songs on the right), `PlayButton` (round Play in the Member's colour), `ActionSheet` (the same menu on a phone), `ActionMenu` (the menu itself: groups with dividers, a submenu such as Add to Playlist, check-mark items that stay open such as the columns, the arrow keys; opened by `MenuButton` or, fixed at a point, by a row's menu), `MenuButton` (a round "⋯" opening a menu of actions; with `text`, a small text button instead, such as "Actions" in the selection bar; `up` opens the menu above, `end` aligns it to the right, `small` is a 30px "⋯"; an item that can't be chosen now is greyed out with its reason underneath), `ProgressRing` (fills as work gets done; turns while the amount is unknown) and `JobsIndicator` (that ring at the right of the player bar's display, or on a phone beside `ViewSwitch`, while the Member's background jobs run, saying what they do and linking to where it shows), `FoldSection` (a part of a page that opens with a click, its inside made only then), `LongList` (a list that may run to thousands: the first 200, then the rest if asked), `MigrationReview` (what a Migration will do, with the Albums to choose from) and its `FolderChoices` (a tree of folders to tick), `MigrationProgress` (the music on its way, with Pause, Go on and Stop), `MigrationReport` (what came of it) and `MigrationNotes` (what was put right and left behind, in both the review and the report), `ProgressBar` (a thin bar that fills up, or pulses while the amount is unknown), `GroupIntro` (an artist's heading and actions), `UpNextPanel` (the queue, opened from the player bar), and for Discover `DiscoverCover` (a found Album's cover, or its first letter) and `DownloadButton` (the round download arrow for an Album or, with `small`, a borderless one in a song's row: a ring while it downloads, a ✓ to the Inbox when done, a crossed-out circle when its artist doesn't allow it). A found Album's page is laid out as an Album of my own is, `AlbumBlocks` on a desktop and `PhoneAlbum` on a phone, in a `BrowseFrame`. Build new UI from these first.

### Actions on songs

Every song list (My Library, the Collection, Album by Album, search results and Playlists) offers the same menu of actions on the selected songs (`songActions.ts`): from a row's "⋯" (shown on the row pointed at or selected, always on touch screens, and pinned to the table's right edge), from right-clicking a row, from the menu key or Shift+F10 on a "⋯", and from the "Actions" button in the bar at the bottom, which otherwise shows only "N selected, total time". Opening it on a row that isn't selected selects that row alone, so the menu always acts on the selection. Its groups: Play next and Add to Up Next; Add to Playlist ▸ and adding to or removing from my Library; Show Album and Show Artist (one song); Move up and Move down (a Playlist); Edit…, Remove from Playlist and Delete from the Collection…. An Album's "⋯" follows the same groups. The ✓ or "+" for my Library, the stars and the heart stay on the row.

## Button shapes

Round buttons play: the player bar's Play and Pause, the Play on an Album, and the buttons beside it, so the row reads as one: in the Collection a "+" that adds the Album to my Library (a quiet ✓ once all of it is there), and the "⋯" menu; in the Inbox a "+" that adds it to the Collection (a turning ring while it does), a pencil that edits it and a bin that discards it. Every other button, with text or not, is a rounded rectangle (`BaseButton`, 10px corners). Pointing at an Album's cover dims it and shows a large round Play; clicking the cover plays the Album. That's for the mouse only, as the Play button below the cover does the same for keyboards and screen readers. In the Inbox, where fixing Albums is the work, the cover shows a pencil instead and edits the Album, and the pencil button below does the same.

## Icons

[Lucide](https://lucide.dev) through `@lucide/vue`, outline style. Use 16px in lists and buttons and 20px for transport controls. Play and pause are filled (`fill="currentColor"`). Decorative icons get `aria-hidden="true"`; icon-only buttons need an `aria-label`.

### The app icon

A record in a chrome ring on a speaker grille, with a sommelier's silver chain behind it. `frontend/public/icon.svg` is the full art, for anything shown large. `favicon.svg` is a simpler version for 16 to 48 px: no grille, chain or shine, a thicker ring and a bigger label. The other two files are made from those: `apple-touch-icon.png` is the full art at 180 px with the tile filling the square, as iOS rounds the corners itself (`rsvg-convert`), and `favicon.ico` holds `favicon.svg` at 16, 32 and 48 px for browsers without SVG favicons (Pillow).

## Accessibility

- Every interactive element has a visible focus ring (Member colour, from the base styles).
- Text on `member` uses `on-member`. Check contrast when adding a Member colour.
- Sortable columns set `aria-sort`; selections and toggles use proper roles (`radiogroup`, `aria-checked`).
- Keyboard shortcuts: `/` and Cmd/Ctrl+F jump to the search box on My Library and Collection pages (`SearchField` shows the `/` while empty, and sets `aria-keyshortcuts`); Escape clears it. A single-key shortcut never fires while typing in a field.

## Open questions

- **Where Collection sits.** The My Library / Collection switch at the top of the sidebar works as a mechanism, but its placement may be reworked once real browsing exists.

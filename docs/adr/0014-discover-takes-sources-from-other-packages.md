# Discover takes sources from other packages

_Amends ADR-0013: not every source has to be one of Songelier's, nor share its music under licences._

Songelier comes with one source, Jamendo. A household may want another that doesn't belong in Songelier itself: one whose terms only that household can weigh, or one that is only its own. So a source can also come from a Python package of its own, installed next to Songelier.

Such a package names a function in the entry point group `songelier.discover_sources` (`MakeSource` in `music/discover/`). Given how the server reaches the internet, the function returns the package's source, or None when it isn't set up. It reads its own settings from the environment, as Songelier reads its own. The server asks each package once, when it starts. One that fails stops the server, so that a source doesn't go missing without anyone noticing. The made-up Albums of development only stand in when there is no source at all.

The published image has no such package. A household that wants one builds its own image on top of it (`docs/hosting.md`).

## Music without licences

Not every source shares its music under licences, so a song's licence may be missing. Each source says whether its songs come under licences (`Source.licensed`). When one of them doesn't, the Discover page names the sources, instead of saying that their artists share the music under Creative Commons licences, and it shows a licence only where there is one. "Free for anything" only finds music under such licences, whatever a source answers.

Which sources there are is in the Discover answer, for Members who are logged in. It isn't in `/api/features`, which anyone who reaches the server can read.

## The price

- Songelier can't check what another package does: whether it keeps to ADR-0013's rules (nothing goes out unless a Member asks, and only to addresses of the source's own), which addresses it reaches, and what its source's terms allow. That is for whoever installs it to weigh.
- A package builds on Songelier's inner interface in `music/discover/` (`Source`, `FoundAlbum` and the rest), not on a published one. It may change with any release, and the package has to change with it.

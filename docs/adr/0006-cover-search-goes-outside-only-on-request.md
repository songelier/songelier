# Cover search goes outside only on request

_Amended by ADR-0009: the app also sends email, for links into an account. Amended by ADR-0013: Discover is a second outside service, kept to the same rules._

When a Member clicks "Find cover…", the server looks the Album up on MusicBrainz and fetches candidate covers from the Cover Art Archive. This is the only time the app talks to anything outside the tailnet, and it only happens when a Member asks. Nothing is looked up in the background, and no cover is applied without a Member choosing it. A search sends album and artist names to MusicBrainz, and nothing else about the family or its library.

The browser never talks to the outside service. The server runs the search, fetches the covers (at most 1200 pixels) and keeps them for a while, and the browser sees them only through the server. A chosen cover is uploaded back like any picture, so it gets the same checks and job as an upload. The server only ever fetches addresses it builds itself, from MusicBrainz and the Cover Art Archive, and another source would need no frontend work. The server identifies itself with the app's name, version and a contact taken from its environment, which keeps any personal address out of the repo.

Whoever runs an instance can turn the search off, with `SONGELIER_COVER_SEARCH=false`. The server then has no way to fetch covers at all, and the web app doesn't offer it. That suits a household that wants nothing to go out, and a public demo, whose visitors shouldn't make its server call MusicBrainz.

We picked MusicBrainz with the Cover Art Archive over Apple's search API and Deezer. It is open, needs no key, and its terms clearly allow this use. Apple's terms allow album art only to promote Apple's own store, and Deezer's say nothing clear about it. The lookup sits behind one small interface, so a second source can be added later.

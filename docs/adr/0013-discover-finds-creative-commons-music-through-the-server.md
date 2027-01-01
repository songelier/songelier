# Discover finds Creative Commons music through the server

_Amends ADR-0006: cover search is no longer the only outside service. Amended by ADR-0014: sources can also come from other packages, and not all of them share their music under licences._

Discover is a page where any Member can find music that its artists share under Creative Commons licences, hear it, and download it into their Inbox. It is a second outside service besides cover search, and it keeps to the same rules (ADR-0006).

The browser never talks to a source. It asks this server, which runs the search, fetches the covers, passes the songs on to be heard, and downloads them; the browser sees all of it only through the server. The server only fetches addresses it builds itself, from the sources it knows, and the addresses a source gives for its songs, once it has checked that they are on that source's own storage. Jamendo hands out each song's address to hear it at, as its file address only serves the songs that may be downloaded. That keeps one place where outgoing traffic starts, and one place for whoever runs an instance to allow or block it.

Nothing goes out unless a Member asks: a search when they search, a song when they play it, an Album when they download it. Nothing is looked up in the background, and nothing is downloaded without a Member choosing it. A search sends what the Member typed, the genre and the licences they chose, and nothing about the family or its Collection.

## Sources

There will be more than one source, so each sits behind the same small interface (`music/discover/`): its genres, a search, an Album with its songs, a cover, a song to hear, and a song to download. Another source needs no frontend work. A search goes to every source at once; one that can't be reached is named, and the others' Albums still show. A search for a genre only goes to the sources that know it.

Jamendo is the first, as it has an open API with licences, previews and downloads. Its terms ask every application to register a client id of its own and not to share it, so each instance has its own (`SONGELIER_JAMENDO_CLIENT_ID`), as it has its own secret key (ADR-0008). Without one, Discover is off: the server has no source, and the web app doesn't offer the page. In development, where the server serves no web app of its own, made-up Albums stand in, so the page can be tried without a client id. They can't be played or downloaded.

## Downloads

A download is a job that fetches the songs of an Album one by one, only those that the source says their artist allows downloading. Jamendo's songs come as its good-quality MP3s, which it has for every song; its FLACs aren't there for every song and carry no tags. Each song is tagged from what the source says about it: title, artist, Album, album artist, track number, year and genre. Other tags the source wrote, such as the artist's credits and the licence, are kept. The Album's cover goes next to the songs, and then they are Imported like any upload (ADR-0005): the same checks, into the Member's Inbox, and into the Collection only when the Member adds them.

Each Album on the page shows its licences, linked to their text, and links to its page at the source, which Jamendo asks for. "Free for anything" narrows a search down to the licences that allow selling and changing the music (CC0, CC BY, CC BY-SA and the Free Art License). Any of them allows a household to listen.

## The price

- Jamendo's API terms, last changed in 2013, say an application must not be "specifically designed to cache the content nor offering an offline access to the content". Downloading into a household's music is just that, even if only what Jamendo itself offers to download. Whoever runs an instance decides whether to set up Jamendo; `docs/hosting.md` says so.
- Jamendo sees what a household searches for and plays.
- Hearing a song first passes it through the server, so it costs the server what it costs the browser.

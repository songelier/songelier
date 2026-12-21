# Discover finds Creative Commons music through the server

_Amends ADR-0006: cover search is no longer the only outside service._

Discover is a page where any Member can find music that its artists share under Creative Commons licences, and download it into their Inbox. It is a second outside service besides cover search, and it keeps to the same rules (ADR-0006).

The browser never talks to a source. It asks this server, which runs the search, fetches covers and previews, and downloads the music; the browser sees all of it only through the server. The server only ever fetches addresses it builds itself, from the sources it knows. The sources sit behind one small interface (`music/discover.py`), so another source needs no frontend work. That keeps one place where outgoing traffic starts, and one place for whoever runs an instance to allow or block it.

Nothing goes out unless a Member asks: a search when they search, a download when they download. Nothing is looked up in the background, and nothing is downloaded without a Member choosing it. A search sends what the Member typed, the genre and the licences they chose, and nothing about the family or its Collection.

A downloaded Album lands in the Member's Inbox, like an Import (ADR-0005). It gets the same checks and job, and joins the Collection only when the Member adds it. Each Album shows its licence, and "Free for anything" narrows a search down to the licences that allow selling and changing the music (CC0, CC BY and CC BY-SA). Any licence allows a household to listen.

Whoever runs an instance can turn Discover off, as they can cover search. The server then has no source, and the web app doesn't offer the page. That suits a household that wants nothing to go out, and a public demo.

## Still open

The prototype has only a made-up source, which fetches nothing. These are to be decided with the first real one:

- **Which sources.** Each one's terms must allow a server to search it and download from it. Its addresses go into `docs/hosting.md`'s list of outgoing traffic.
- **How downloads run.** Probably as a background job, like an Import.
- **How credits are kept.** CC BY and the licences built on it ask for the artist, the licence and where the music comes from to be named. Writing them into the songs' tags would keep them with the music through every edit.

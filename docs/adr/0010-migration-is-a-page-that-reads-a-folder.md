# Migration is a page that reads a folder, not a program to install

A household moving to Songelier has thousands of songs on one of its computers, often not the one Songelier runs on. An Admin chooses the folder on the Migrate page, and the browser reads it: it lists the files, reads every song's tags and sends those. The server works out what will happen, the Admin reviews it, and only then is any music sent.

We considered two other ways:

- **A command on the server**, the original plan. It needs the music to be on the server already, and someone who can log in there. That suits one household at most.
- **A desktop app.** It could do the same work, but would have to be built, signed and updated for every system, and people would have to trust and install it. A browser can read a folder once its user has chosen it, which was the only thing we had wanted the app for.

## Chromium only

Only Chrome, Edge and their relatives let a page keep access to a folder. (Brave is one of them, but has it switched off until its user allows it, which the page explains.) Others can upload a folder too, but the choice is forgotten when the page closes, and a collection takes hours to send: it has to be possible to go on the next day. The rest of Songelier works in every browser, and a Migration is done once, so asking for another browser is reasonable. The page also needs an `https://` address, as browsers ask for one.

## Who decides what

The browser only reads. What it finds goes to the server in small portions, so a closed page loses nothing, and the plan is made there, in one place, where it can be tested without a browser.

Tags are therefore read by two programs: `music-metadata` in the browser and `mutagen` on the server. They have to agree, or the plan says something else than what happens. Both are tested against the same small generated songs, in every format the app plays (`backend/tests/make_tag_samples.py`).

Nothing on the Admin's computer is ever changed. The browser asks for reading only.

## Artists' names

One artist spelled in two ways is two artists in Songelier, and a collection built up over years has many of those. A Migration therefore corrects artists' names, and the review lists every correction, so that the Admin can switch it off.

- **Well-known artists** get the name they have in a list built into the app, made from MusicBrainz's core data, which is in the public domain. Asking MusicBrainz itself would be easier to keep up to date, but would tell an outside service what music a household has (ADR-0006).
- **Others** are spelled as in the Collection, if it has the artist, and else as most of the songs in the folder spell them. That can't tell which spelling is right, but it keeps the artist in one place.
- **Only what is clear is corrected:** capitals, punctuation, accents, "&" for "and", a leading "The", and misspellings that MusicBrainz knows of and that are a letter or two off. When a name could be another artist's, it is left alone. The rules are in `backend/scripts/make_artist_names.py`, which makes the list.

Imports aren't corrected: they are a few Albums at a time, and the Inbox warns about a name that the Collection spells in another way.

## Sending the music

It takes hours, so it has to survive a closed page, a lost network and a restarted server. What is still to be sent is therefore kept in the database, not in the page, and the page only asks for the list and works it off.

- **One song at a time**, with a checksum made on the computer. One that arrives damaged is refused and sent again.
- **An Album appears whole.** Its songs wait in the Inbox folder until the last one is there. Then a job moves them to the music folder and adds them all at once, so nobody sees half an Album.
- **A song that can't come doesn't hold up its Album.** If it has gone or can't be read, the Album comes in without it, and the report says so.
- **The plan is kept as it was** when the sending began. The Collection changes meanwhile, and the report has to tell what the Admin agreed to.
- **Until the last Album is in, it can all be removed again**, by any Admin. Afterwards it can't: people have begun to use the music, and the plan's details are gone. Only the report stays.

## The listening history

Plays, dates, ratings and marks come from the library file, and go to the chosen Member. They are kept with each song while it is sent, and while it waits in the Inbox when its Album is held back.

- **A library can be moved in again**, after a Migration that was stopped or because the person went on using iTunes. Plays are therefore remembered by the song's id in that library, and only those that are new are added. This is forgotten when the song leaves the Member's Library, as its plays are then gone too.
- **Where the Member has the song already**, plays are added up, the latest "last played" and the earliest "date added" count, and a rating or mark given here wins.
- **The date added belongs to the song** as much as to the person. It also becomes the date the song was added to the Collection, with or without a Member, so that thousands of old songs don't all look new.
- **What can't be true is left out**: ratings that iTunes made up from the rest of the Album, and dates before iTunes or in the future.

## Playlists

Ordinary playlists become the chosen Member's own when the Migration ends. Their songs may not all be there by then: some wait in the Inbox, others only come when the library is moved in again.

- **A missing song's place is kept.** When it comes, it goes right after the song that came before it in the library, or if that is gone, after the one before that. This works however the Member has changed the Playlist meanwhile. We didn't make the Playlist wait for its songs, as the Admin may take weeks to go through the Inbox.
- **A Playlist is remembered by its id in the library**, so moving the library in again doesn't double it. It then only gets the songs that were missing: a song the Member has taken out stays out. Changes made in iTunes since don't come along, as they can't be told from changes the Member made here.
- **A Playlist the Member has deleted** is forgotten. Songs that come from the Inbox don't bring it back, but moving the library in again does.

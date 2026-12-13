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

## Sending the music

It takes hours, so it has to survive a closed page, a lost network and a restarted server. What is still to be sent is therefore kept in the database, not in the page, and the page only asks for the list and works it off.

- **One song at a time**, with a checksum made on the computer. One that arrives damaged is refused and sent again.
- **An Album appears whole.** Its songs wait in the Inbox folder until the last one is there. Then a job moves them to the music folder and adds them all at once, so nobody sees half an Album.
- **A song that can't come doesn't hold up its Album.** If it has gone or can't be read, the Album comes in without it, and the report says so.
- **The plan is kept as it was** when the sending began. The Collection changes meanwhile, and the report has to tell what the Admin agreed to.
- **Until the last Album is in, it can all be removed again**, by any Admin. Afterwards it can't: people have begun to use the music, and the plan's details are gone. Only the report stays.

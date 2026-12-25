# Songelier

Songelier: Music without Noise. A self-hosted music app for a family. One shared Collection holds all the music; each Member curates their own Library from it.

## Music

**Collection**:
All the music held by this installation. Every Track exists in it exactly once, and it is visible in full to every Member.
_Avoid_: Master library, catalogue, pool

**Track**:
One audio file held by the app, together with what it *is*: title, artist, album, genre, artwork. These attributes are shared by all Members. The same recording may exist as several Tracks; duplicates are allowed.
_Avoid_: Song, file, item

**Album**:
The Tracks that share the same album title and album artist. An Album is not a thing in its own right; it follows from the Tracks' metadata, as in desktop music players.
_Avoid_: Record, release

**Library**:
One Member's chosen subset of the Collection, made of individual Tracks: the music they browse and play. Removing a Track from a Library never removes it from the Collection.
_Avoid_: Master library, my music, collection

**Playlist**:
An ordered list of Tracks owned by one Member, drawn only from that Member's Library. One from a Migration keeps the places of songs that aren't there yet, such as those of a held-back Album.
_Avoid_: Mix, list

## Getting music in

**Import**:
A Member bringing new audio files into the app. The new Tracks land in that Member's Inbox first, and join the Collection and that Member's Library only when the Member adds them to the Collection. Every Track records who Imported it and when it was added to the Collection, which for one that came with a Migration is the date its library file gives.
_Avoid_: Upload, add, sync

**Inbox**:
One Member's private holding area for Tracks they have Imported but not yet added to the Collection, and for an Admin, the Albums a Migration held back. There the Member checks and fixes the tags, discards what they don't want, and adds the rest to the Collection. Tracks in an Inbox are not part of the Collection, and no other Member, not even an Admin, sees them; only a Migration's report names the Albums it held back.
_Avoid_: Staging, scratchpad, drafts, pending

**Migration**:
The move of a whole music collection into the app from a folder on an Admin's computer, run by that Admin on the Migrate page. With an iTunes or Music library file in the folder it also brings playlists, ratings and play counts, to the Member the Admin chooses, and the dates the songs were got; without a Member, the music only joins the Collection, with those dates. It merges Albums already in the Collection instead of duplicating them. There is one Migration at a time.
_Avoid_: Initial import, sync. Database schema changes are always "schema migrations", never bare "migrations".

**Scan**:
The first part of a Migration: the browser looks through the folder and reads every song's tags, and Songelier works out what will happen. The Admin reviews that, and chooses which folders and Albums come along, before any music is sent.
_Avoid_: Dry run, analysis

**Held back**:
Said of an Album in a Migration whose tags would put songs in the wrong place: a missing title, artist, album or track number, one number used for different songs, or an Album split over several album artists. It goes into the Admin's Inbox instead of straight into the Collection, and from there into the Library of the Member the Migration is for.
_Avoid_: Rejected, quarantined, flagged

**Watched folder**:
A folder on the server that another program fills with music, such as Lidarr, and that Songelier looks through every few minutes. What is new there comes in as a Migration without a Member, started by an Admin of Songelier's choosing; a song whose file the other program has replaced with a better one gets that file (ADR-0012). Songelier never changes anything in the folder.
_Avoid_: Hot folder, sync, feed

**Migration report**:
The account of what a Migration brought in, left behind or overrode, which every Admin can read and download later: the Albums that came in, songs that couldn't be moved, podcasts, videos and songs that can't be played, songs with no file, what came of each playlist, smart playlists, artists' names that were corrected, and matched Tracks where the incoming file looked better than the kept one.
_Avoid_: Log, summary

## People

**Member**:
A person who logs in to the app and owns exactly one Library. A Member's ratings, play counts and playlists are theirs alone.
_Avoid_: User, account, profile

**Admin**:
A Member with the admin property, which allows creating and removing Members, granting or revoking the admin property, running Migrations, and deleting Tracks from the Collection. The first Member becomes an Admin, and there is always at least one who can log in.
_Avoid_: Owner, superuser

**Invite link**:
A one-time link an Admin makes for a new Member, with which they choose their password and log in. It works for 7 days. Until it is used, the Member is invited: they are on the Members page, but can't log in.
_Avoid_: Signup link, activation, registration

**Reset link**:
A one-time link an Admin makes for a Member who has joined before, with which they choose a new password. It works for 1 day, and changes nothing until it is used. With a mail server, a Member who forgot their password can also have one mailed to them.
_Avoid_: Recovery link, password reset token

**Login code**:
The six digits mailed to a Member who gave the right password, to finish logging in. Only instances with a mail server use them. It works for 10 minutes, once, and only in the browser that asked for it. Invite links and Reset links log in without one.
_Avoid_: Second factor, 2FA, one-time password, verification code

**Known browser**:
A browser where a Member has logged in during the past year. Wrong passwords typed elsewhere never keep the Member out of it. Several Members can share one, and each knows it only by logging in there.
_Avoid_: Trusted device, remembered device

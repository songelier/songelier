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
An ordered list of Tracks owned by one Member, drawn only from that Member's Library.
_Avoid_: Mix, list

## Getting music in

**Import**:
A Member bringing new audio files into the app. The new Tracks land in that Member's Inbox first, and join the Collection and that Member's Library only when the Member adds them to the Collection. Every Track records who Imported it and when it was added to the Collection.
_Avoid_: Upload, add, sync

**Inbox**:
One Member's private holding area for Tracks they have Imported but not yet added to the Collection. There the Member checks and fixes the tags, discards what they don't want, and adds the rest to the Collection. Tracks in an Inbox are not part of the Collection, and no other Member, not even an Admin, sees them.
_Avoid_: Staging, scratchpad, drafts, pending

**Migration**:
The one-time move of one existing iTunes library into the app, run by an Admin for a chosen Member. It brings the library's Tracks, playlists, ratings and play counts to that Member, and merges Albums already in the Collection instead of duplicating them.
_Avoid_: Initial import, sync. Database schema changes are always "schema migrations", never bare "migrations".

**Migration report**:
The account of what a Migration left behind or overrode: Tracks with no copyable file, Smart Playlists, and matched Tracks where the incoming file looked better than the kept one.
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

# Duplicate Tracks are deliberate for Import; Migration merges

Every Import creates new Tracks, even when a byte-identical file is already in the Collection. Storage is plentiful, and we want the files on disk to reflect each Import as it came in, rather than having one Member's Import silently point at another Member's files. Do not add deduplication to Import. If a duplicate is unwanted, an Admin deletes it from the Collection by hand.

Migration is the deliberate exception. An Import is usually a single album, so the odd duplicate is cheap. Merging the overlapping collections of a household could produce 20-40 duplicate Albums, and the goal is to never have two instances of an Album.

## Migration merge rule

Migration matches against the whole Collection, including Tracks that arrived through Import.

- **Album match:** same album title and album artist, ignoring case and surrounding whitespace. The artist may also be spelled in another way that a Migration corrects (ADR-0010); the songs that are added then take the spelling of the Album that is there, so that it stays one Album.
- **Track match within a matched Album:** same disc and track number. Titles are often spelled differently, so they may differ, but when both the title and the length do, it is another song: then the incoming one is held back, as one number is used for two songs. A song whose number is missing or differs is matched by its title and length.
- **The same folder again:** a Track remembers where in the folder it came from, and is known by that and its length, whatever has been done to its tags since. This also finds songs that still wait in the Inbox.
- **Matched Track:** the existing Track is kept and added to the target Member's Library, with that Member's rating and play count. The incoming file is not used, even if it is of better quality; the Migration report lists such cases so an upgrade can be done by hand.
- **Never earlier than needed:** matched Tracks join the Member's Library at the end of the Migration, so that one that is stopped and removed has nothing to undo there. Other Members' Libraries never change.
- **Unmatched Track:** added as a new Track, so a partial Album gets completed.

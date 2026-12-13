# Duplicate Tracks are deliberate for Import; Migration merges

Every Import creates new Tracks, even when a byte-identical file is already in the Collection. Storage is plentiful, and we want the files on disk to reflect each Import as it came in, rather than having one Member's Import silently point at another Member's files. Do not add deduplication to Import. If a duplicate is unwanted, an Admin deletes it from the Collection by hand.

Migration is the deliberate exception. An Import is usually a single album, so the odd duplicate is cheap. Merging the overlapping collections of a household could produce 20-40 duplicate Albums, and the goal is to never have two instances of an Album.

## Migration merge rule

Migration matches against the whole Collection, including Tracks that arrived through Import.

- **Album match:** same album title and album artist, ignoring case and surrounding whitespace.
- **Track match within a matched Album:** same disc and track number. If those are missing, same title.
- **Matched Track:** the existing Track is kept and added to the target Member's Library, with that Member's rating and play count. The incoming file is not used, even if it is of better quality; the Migration report lists such cases so an upgrade can be done by hand.
- **Unmatched Track:** added as a new Track, so a partial Album gets completed.

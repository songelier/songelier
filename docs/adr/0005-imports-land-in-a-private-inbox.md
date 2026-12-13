# Imports land in a private Inbox before they join the Collection

An Import puts the new Tracks in the importing Member's private Inbox, with their files in a holding folder outside the music folder. The Member reviews and fixes the tags there, discards junk, and then adds the Tracks to the Collection. Only that step files them in the music folder, by album artist and Album, and adds them to the Member's Library.

The alternative was to Import straight into the Collection and rely on a "Recently Imported" view for cleanup afterwards. We rejected it because junk would be visible to everyone straight away, and badly tagged files would sit in the music folder, which ADR-0002 and ADR-0003 promise is a clean, correctly tagged library at all times. Cleanup after the fact also depends on people remembering to do it.

The Inbox warns about likely problems (missing tags, an Album already in the Collection) but never blocks or deduplicates: ADR-0001 still holds. Migration sends most Albums straight into the Collection, because it brings in a whole collection, too much to look through by hand, and has its own merge rule.

## Albums a Migration holds back

Real collections have Albums whose tags would break the promise above, so a Migration puts those in the Inbox of the Admin who runs it. Only tags that would put songs in the wrong place hold an Album back: a missing title, artist, album or track number, one number used for different songs, or an Album split over several album artists. Two Albums that share a title, such as two artists' "Greatest Hits", are not a split one: there, both have a track 1. And when a split is plainly an oversight, such as one song that isn't marked as part of a compilation like the rest, the Migration puts it right itself and says so: no album artist is given, the numbers fit together, and the songs agree on how many tracks there are.

A held-back Album is the Admin's to put right, but not theirs to have: when they add it to the Collection, it goes into the Library of the Member the Migration is for, or into nobody's. The Inbox says which.

A missing year or cover, or an artist spelled in several ways, holds nothing back. In a large collection that would put hundreds of Albums in the Inbox, for things that can be put right in the Collection just as well.

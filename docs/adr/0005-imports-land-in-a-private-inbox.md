# Imports land in a private Inbox before they join the Collection

An Import puts the new Tracks in the importing Member's private Inbox, with their files in a holding folder outside the music folder. The Member reviews and fixes the tags there, discards junk, and then adds the Tracks to the Collection. Only that step files them in the music folder, by album artist and Album, and adds them to the Member's Library.

The alternative was to Import straight into the Collection and rely on a "Recently Imported" view for cleanup afterwards. We rejected it because junk would be visible to everyone straight away, and badly tagged files would sit in the music folder, which ADR-0002 and ADR-0003 promise is a clean, correctly tagged library at all times. Cleanup after the fact also depends on people remembering to do it.

The Inbox warns about likely problems (missing tags, an Album already in the Collection) but never blocks or deduplicates: ADR-0001 still holds. Migration bypasses the Inbox, because it brings in an already curated iTunes library and has its own merge rule.

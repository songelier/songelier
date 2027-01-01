# A Watched folder is a Migration that repeats itself

Some households get new music through a program that keeps its own folder, such as Lidarr: it downloads Albums, names and tags the files its own way, and replaces a song's file when it finds a better one. Songelier can watch such a folder and bring in what arrives there, without anyone doing anything.

That program owns its folder, so Songelier never changes anything in it, and the folder is mounted read-only. Songelier copies what it finds into its own storage, as Import and Migration do (ADR-0002): the music is then stored twice, and that is accepted. Using the files where they are would break ADR-0003, as Songelier couldn't move or retag them, and the other program could take them away at any time.

## A round is a Migration without a Member

Every few minutes, Songelier looks through the folder for files that are new or have changed since it last looked, and have stayed as they are for a while, so that one still being written waits. When there are some, it brings them in as a Migration without a Member, started by an Admin of its own choosing: the server reads the tags where a Migration's page would, and copies the files where the page would send them. So the music goes into the Collection and nobody's Library; artists' names are corrected; Albums whose tags would put songs in the wrong place are held back in that Admin's Inbox; and Albums already in the Collection are merged, not duplicated (ADR-0001). Its report is among the Migration reports, marked as the Watched folder's. A look that finds nothing new leaves nothing behind.

We considered a pipeline of its own that would borrow only the plan. It would need its own way of putting Albums in place, and its own report, and the two would drift apart from the Migration's.

A round and an Admin's own Migration take turns: a round doesn't start while an Admin's Migration is sending music, and an Admin's Migration doesn't start sending while a round is bringing music in. An Admin can still start and scan one meanwhile.

## Upgrades replace the file

When a new file in the folder is a song that came from the Watched folder before, with the same tags (album, album artist, artist, disc and track number, and title), and the file it came from is gone from the folder, the other program has replaced it with a better one. Titles are compared as a Migration compares them, so case, punctuation and a leading "The" don't count. The Track then gets the new file: its ratings, plays, history and places in Playlists stay, and so do the tags it has in Songelier, which are written into the new file. When the tags differ, because someone edited the Track into another song, or the old file is still there, the new file is ignored, and the report says so: an edit made in Songelier wins.

A Migration does the opposite: it keeps the file it has and only reports a better one (ADR-0001). There, the better file is on someone's computer and nobody asked for it. Here, replacing files with better ones is what the other program is for.

A song in the Collection that came any other way is never replaced from the Watched folder.

# The SQLite database lives on local disk, not next to the music

The music files live on the NAS, mounted into the container through an NFS-backed Docker volume. The SQLite database deliberately does not live there. It sits on a local Docker volume on the server, because SQLite's file locking is unreliable over network file systems and can corrupt the database. To keep data sovereignty, the app copies a consistent snapshot of the database onto the NAS every night, using SQLite's backup API.

# The app owns its storage; Import copies files

Import and Migration copy audio files into storage that the app owns and organizes on the server. They never reference files in place. After the Migration, the app is the source of truth for the family's music and the Mac's Music app library is retired. Two systems that both own the files would drift apart, and copying is what lets the app organize and retag files freely (see ADR-0003).

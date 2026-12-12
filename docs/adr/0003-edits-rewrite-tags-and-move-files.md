# Metadata edits rewrite file tags and move files

When a Track's shared metadata is edited, the app rewrites the tags embedded in the audio file and moves or renames the file so its path matches the new metadata. Edits never live only in the database. This is the data-sovereignty guarantee: if the app goes away, its storage folder is still a clean, correctly tagged music library that any other player can open.

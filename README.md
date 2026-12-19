# Songelier

Music without Noise. A self-hosted music app for a family.

Songelier keeps all your music in one Collection on a server in your house. Everyone picks their own Library from it, with their own ratings, play counts and playlists. Nobody else's taste turns up in your Library, and nothing in it is for sale.

- **Listen in the browser,** on any computer in the house, with the play queue, playlists and ratings you would expect.
- **Bring the music you already have.** An Admin moves a whole collection in from a folder, with the playlists, ratings and play counts of an iTunes or Music library file if there is one. Songelier reads every song first, puts right what it safely can, and shows the plan before anything is copied. Albums that need a hand wait in the Inbox.
- **Take it with you on your phone.** Any app that speaks OpenSubsonic can stream from it and keep songs for offline listening, with a key each Member makes in Settings.
- **Private by default.** Everything stays on your server. The only time it talks to anything outside is when a Member asks it to find a cover on MusicBrainz.

One installation is one household. To host for another family, run another instance; the two share nothing.

## Running it

Songelier is one Docker image, `ghcr.io/songelier/songelier`, meant for a home server behind a reverse proxy, best on a private network such as a tailnet. [docs/hosting.md](docs/hosting.md) covers what an instance needs: the script that creates and updates instances, the reverse proxy, email, HTTPS, backups and logs.

To try it on your own computer, with Docker:

```
git clone https://github.com/songelier/songelier.git
cd songelier
docker compose up --build --detach
docker compose exec app songelier create-member anna
```

The last command makes Anna the first Admin and prints the end of her invite link. Open it after http://localhost:8000, choose a password, and you are in. It keeps the music it takes in in `dev-music/`, or in the folder `SONGELIER_MUSIC` names. Give it an empty folder, not one you keep music in yourself: Songelier owns the files it stores, and rewrites their tags when they are edited.

## Status

Songelier is young, and in daily use by one family. Version numbers start with 0 while things settle, and the database is updated by itself when a new version starts. Moving a collection in needs a Chromium browser, such as Chrome or Edge.

## Developing

The backend is Python with FastAPI and SQLite; the web app is Vue with TypeScript. [CLAUDE.md](CLAUDE.md) lists the commands for running both and their checks. [GLOSSARY.md](GLOSSARY.md) says what the words mean, the decisions behind the design are in [docs/adr](docs/adr), and the look is described in [docs/design.md](docs/design.md).

## Licence

Songelier is free software under the GNU Affero General Public License, version 3 or later: see [LICENSE](LICENSE). If you run a changed version for other people, you must offer them its source. What it includes from others is listed in [NOTICE](NOTICE).

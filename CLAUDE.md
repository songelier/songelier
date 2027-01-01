# Songelier

Songelier: Music without Noise. A self-hosted music app for a family.

## Naming

"Migration" is a domain term (moving a whole music collection in; see `GLOSSARY.md`). Database schema changes (Alembic) are always called "schema migrations", in code, file names and conversation.

## v1 scope

- Playback is streaming in the browser only: no offline downloads, native app or casting.
- Original audio files are stored as they are (apart from tag rewrites, ADR-0003). Formats browsers play natively are streamed as-is; ALAC is transcoded to FLAC on first play and cached.
- Migration is a page for Admins, in Chromium browsers only (ADR-0010). The first Admin is created through the CLI (`songelier create-member <name>`), which prints an invite link; there is no signup page. Members choose their own passwords with a link, so nobody else knows them.
- A Watched folder that another program fills, such as Lidarr, is brought in by the server itself, a round at a time, each a Migration without a Member (ADR-0012, `migration/watched.py`). Songelier only reads that folder.
- Deferred to later: Smart Playlists, shared family Playlists, lower-bitrate streaming for mobile.

## Tech stack

| Area | Decision |
|---|---|
| Backend | Python 3.15, uv, ruff, pyright, pytest; FastAPI, SQLAlchemy 2.0 + Alembic, Typer CLI; mutagen for tags, ffmpeg for transcoding, Pillow for pictures |
| Frontend | Vue 3 + TypeScript, Vite, Pinia, Vue Router, Tailwind CSS 4, no component kit; npm, Node 26 at build time; Vitest, ESLint, Prettier, vue-tsc |
| Data | SQLite (WAL) on a local Docker volume, FTS5 for search, nightly backup to the NAS (ADR-0004) |
| Storage | Music on the NAS through an NFS-backed Docker volume (a local folder in dev); the FLAC transcode cache on the NAS, outside the organized music folder |
| Playback | Originals streamed with HTTP Range support; ALAC to FLAC on first play, cached |
| Background work | A jobs table in SQLite with an in-process worker; no Redis or Celery |
| Auth | The app's own login: server-side sessions in SQLite, HttpOnly + Secure + SameSite=Lax cookie, argon2 password hashing, login rate-limiting that can't lock a Member out of a browser they have used (`people/limits.py`). With a mail server, also a code sent by email (ADR-0009). No JWTs |
| Deployment | One multi-stage Docker image (Node builds the SPA, Python serves `/api` and the SPA), meant for a home server behind a reverse proxy and reachable only on a private network such as a tailnet. One instance is one household (ADR-0008); what hosting needs is in `docs/hosting.md`. Any particular household's deployment is kept outside this repo |

### Design

The UI follows the Household Classic style. Read `docs/design.md` before building UI: use its tokens (`bg-panel`, `text-muted`, `bg-member` ...), its components in `frontend/src/components/`, and Lucide icons. The dev-only style page at `/style` shows every piece.

### Repo layout

- `backend/`: uv project, Python package `songelier` (API, CLI, domain). Three layers (ADR-0011): entrances (`api/` for the web app's routes, `subsonic/` for phone apps, `cli.py`; what routes depend on is in `deps.py`, and the audio and pictures both APIs answer with in `responses.py`), domain modules by subject, and storage (`storage/`: database, files, ffmpeg). Nothing below the entrances imports FastAPI or routes; `tests/test_layers.py` guards that. New routes go into `api/`. In the domain, what is about Members and their logins is in `people/`, the Collection, Libraries, Playlists, the Inbox and Discover's sources in `music/` (other packages can add sources, ADR-0014), and the Migration in `migration/`; `music/` imports neither of the others
- `frontend/`: Vue app
- `instances/`: for servers: the script that creates, updates and removes isolated instances, and the locked-down Compose file, which the root's `compose.yaml` extends
- Root: multi-stage `Dockerfile`, `compose.yaml`, docs; `LICENSE` (AGPL-3.0-or-later) and `NOTICE`, which lists the data and schema included from others, with their licences: update it when adding more; `.github/workflows/ci.yml` runs the checks below on every push to main, builds the image, runs it locked down (`.github/check-image.sh`) and runs instances (`.github/check-instances.sh`). `image-fixes.yml` checks the published image every week (`.github/check-fixes.sh`), and Dependabot proposes new package versions (`docs/agents/issue-tracker.md`)

### Commands

- Backend (from `backend/`): `uv run songelier serve --reload` (port 8000) (with `SONGELIER_API_DOCS=true`, the API's documentation is at `/docs`), `uv run pytest`, `uv run ruff format .`, `uv run ruff check .`, `uv run pyright`
- Phone apps need `SONGELIER_SECRET_KEY`: put one in `.env` in the root (see `docs/hosting.md`; git-ignored), and start the backend with `uv run --env-file ../.env songelier serve --reload`. Several `--env-file` can be given
- Mail in development: `docker compose -f compose.mailpit.yaml up -d` starts Mailpit (mails at http://localhost:8025), and `uv run --env-file mailpit.env songelier serve --reload` (from `backend/`) sends mail there, so logging in takes a code. Started without the env file, the backend sends no mail and asks for no codes
- Migration in development: `uv run scripts/make_sample_library.py <folder with a real library> ../dev-library` (from `backend/`) makes a small copy of a real library, git-ignored, to scan. When either side's reading of tags changes, `uv run python tests/make_tag_samples.py` renews the songs that hold the server and the browser to the same answers. `uv run scripts/make_artist_names.py` renews the list of well-known artists' names; it downloads about 8 GB
- Watched folder in development: `uv run --env-file watched.env songelier serve --reload` (from `backend/`) looks through `dev-watched/`, a git-ignored folder, every minute (ADR-0012). Copy music there with `cp -p`, so it isn't taken for a file still being written. Combine with `mailpit.env` by giving both `--env-file`
- Frontend (from `frontend/`): `npm run dev` (proxies `/api` to port 8000), `npm test`, `npm run lint`, `npm run type-check`, `npm run build`. The public demo's build (`src/demo/`, #51): `npm run dev:demo`, `npm run build:demo`, `npm run test:demo`
- New schema migration (from `backend/`): `uv run alembic revision --autogenerate --rev-id NNNN -m "..."`
- Production image (from the root): `docker compose up --build`, then http://localhost:8000. `docker compose build && .github/check-image.sh` checks that it works locked down, and `.github/check-instances.sh` checks the instances script
- Release (only when the user asks): `uv version X.Y.Z` in `backend/`, commit and push main, and when CI is done with that, push the tag `vX.Y.Z` (pushed together, the two builds get mixed up in the cache, and the release stops itself). CI checks it and publishes the image to `ghcr.io/songelier/songelier`. It gets Debian's newest packages, so when the weekly check of the published image fails, a new release is the answer, if need be with nothing else in it

### Dev loop

Run the backend with uv (auto-reload) and the Vite dev server, with Vite proxying `/api` to the backend (same origin, so cookies work). The music volume points at `dev-music/`, a git-ignored folder. For hands-on user testing it holds real music from the developer's own collection. Never commit real music; automated tests generate their own audio. Use Docker Compose to verify the production image, not for every edit.

## Agent skills

### Issue tracker

Issues are GitHub issues on songelier/songelier, handled with the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage roles, each a label on the issue (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

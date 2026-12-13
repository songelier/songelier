# Three layers in the backend, without repositories

The backend began as one module for each subject, with its routes, rules, queries and jobs together. That was quick to build and easy to find your way in, but as it grew, things became tied that have nothing to do with each other: the Migration's planner, which is pure logic, loaded the login code, and the phone API had to translate web errors back.

There are now three layers, and each may only use the ones below:

- **Entrances:** the web app's routes (`api/`), the phone API (`subsonic/`) and the command line (`cli.py`). They say what may be asked, by whom, and what the answer looks like.
- **Domain:** rules, queries and background jobs, in modules by subject. Members and their logins are together in `people/`, the Collection, Libraries, Playlists and the Inbox in `music/`, and the Migration in `migration/`. `music/` knows nothing of the other two, and those two nothing of each other; the same test guards that. It raises plain errors (`errors.py`), which each entrance turns into an answer of its own.
- **Storage** (`storage/`): the database's tables, audio files, folders and ffmpeg. It knows nothing of the domain.

The rule that matters most is that nothing below the entrances knows about the web: no FastAPI, no routes, no logins. `backend/tests/test_layers.py` guards it.

## No repositories

We considered a fourth kind of module, repositories, that would have all the queries. SQLAlchemy's session already does what they are for, there is only one database, and tests run on a real one. Most repositories would pass calls on and make each change touch one more file. Queries therefore stay with the rules that need them, and the larger ones for lists of songs are together in `music/track_lists.py`. This can be reconsidered if the same queries start to appear in several places.

## Where it doesn't have to be neat

- A route that runs one simple query and answers with it does so itself. A function in the domain for that would only add a step.
- The domain may use Pydantic models. They aren't tied to the web, and some are stored.

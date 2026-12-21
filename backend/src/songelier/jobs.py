"""Background jobs: a jobs table in SQLite and one worker thread in the app.

Work that takes longer than a request should (an Import of a 2 GB zip, later
tag edits that move files) is queued as a Job and run by the worker, one at a
time, oldest first. A job left running when the app stopped is queued again
when it starts, so its handler must be able to carry on from where it was:
handlers save their progress as they go.

The app runs as one process (no uvicorn --workers), so there is one worker
and jobs need no locking. Running several processes would need it.

In tests the worker runs each job at once, inside the call that queued it
(``Settings.run_jobs_inline``).
"""

import copy
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session

from songelier.storage.files import Storage
from songelier.storage.models import Job, utcnow

if TYPE_CHECKING:
    from songelier.music.discover import Discover

log = logging.getLogger(__name__)


@dataclass
class JobContext:
    """What a handler gets: the job, a database session, the storage, and the
    sources music is downloaded from."""

    job: Job
    db: Session
    storage: Storage
    discover: Discover | None = None

    def progress(self, done: int, total: int, result: dict[str, Any]) -> None:
        """Save how far the job has come, with the result so far, in the same
        commit as the handler's own changes."""
        # A copy: a dict changed in place would look unchanged to SQLAlchemy.
        self.job.done, self.job.total = done, total
        self.job.result = copy.deepcopy(result)
        self.db.commit()


Handler = Callable[[JobContext], None]
# Job kinds and their handlers. Modules add theirs, e.g. music/imports.py's "import".
HANDLERS: dict[str, Handler] = {}


def handles(kind: str) -> Callable[[Handler], Handler]:
    def register(handler: Handler) -> Handler:
        HANDLERS[kind] = handler
        return handler

    return register


class Worker:
    """Runs queued jobs one at a time on its own thread, or at once when
    ``inline`` (tests)."""

    def __init__(
        self,
        engine: Engine,
        storage: Storage,
        *,
        inline: bool,
        discover: Discover | None = None,
    ) -> None:
        self.engine = engine
        self.storage = storage
        self.discover = discover
        self.inline = inline
        # Tests set this to leave jobs queued, as if the app stopped.
        self.paused = False
        self._wake = threading.Event()
        self._stopping = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Queue again what was running when the app stopped, then start."""
        with Session(self.engine) as db:
            db.execute(
                update(Job).where(Job.status == "running").values(status="queued")
            )
            db.commit()
        if self.inline:
            self.run_queued()
            return
        self._thread = threading.Thread(target=self._loop, name="jobs", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping = True
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=10)

    def submit(
        self,
        db: Session,
        kind: str,
        payload: dict[str, Any],
        *,
        member_id: int | None,
        result: dict[str, Any] | None = None,
    ) -> Job:
        """Queue a job and wake the worker. Commits the session. A result to
        start with tells what the job is for while it waits."""
        job = Job(kind=kind, payload=payload, member_id=member_id, result=result)
        db.add(job)
        db.commit()
        if self.inline:
            self.run_queued()
        else:
            self._wake.set()
        db.refresh(job)
        return job

    def run_queued(self) -> None:
        """Run queued jobs, oldest first, until there are none."""
        while not self.paused and (job_id := self._next()) is not None:
            self._run(job_id)

    def _next(self) -> int | None:
        with Session(self.engine) as db:
            return db.scalar(
                select(Job.id).where(Job.status == "queued").order_by(Job.id).limit(1)
            )

    def _run(self, job_id: int) -> None:
        with Session(self.engine) as db:
            job = db.get_one(Job, job_id)
            job.status = "running"
            db.commit()
            try:
                HANDLERS[job.kind](JobContext(job, db, self.storage, self.discover))
                job.status = "done"
            except Exception as error:
                db.rollback()  # first: until then the job itself can't be read
                log.exception("Job %s (%s) failed", job_id, job.kind)
                job = db.get_one(Job, job_id)
                job.status = "failed"
                job.error = str(error) or type(error).__name__
            job.finished_at = utcnow()
            db.commit()

    def _loop(self) -> None:
        while not self._stopping:
            try:
                self.run_queued()
            except Exception:  # keep the worker alive whatever happens
                log.exception("The job worker hit an error")
            self._wake.wait(timeout=30)
            self._wake.clear()


# The statuses of a job that isn't over.
UNDER_WAY = ("queued", "running")


class JobOut(BaseModel):
    id: int
    kind: str
    status: str
    done: int
    total: int
    result: dict[str, Any] | None
    error: str | None


def job_out(job: Job) -> JobOut:
    return JobOut(
        id=job.id,
        kind=job.kind,
        status=job.status,
        done=job.done,
        total=job.total,
        result=job.result,
        error=job.error,
    )

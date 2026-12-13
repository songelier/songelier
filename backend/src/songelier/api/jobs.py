"""How a Member's background jobs are doing."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select

from songelier.api.auth import CurrentMember, current_member
from songelier.deps import Db
from songelier.errors import NotFound
from songelier.jobs import UNDER_WAY, JobOut, job_out
from songelier.storage.models import Job


class Jobs(BaseModel):
    jobs: list[JobOut]


router = APIRouter(prefix="/api/jobs", dependencies=[Depends(current_member)])


@router.get("")
def list_jobs(member: CurrentMember, db: Db, active: bool = False) -> Jobs:
    """The Member's latest jobs, newest first; with ``active``, only those
    still queued or running."""
    statement = select(Job).where(Job.member_id == member.id)
    if active:
        statement = statement.where(Job.status.in_(UNDER_WAY))
    jobs = db.scalars(statement.order_by(Job.id.desc()).limit(20))
    return Jobs(jobs=[job_out(job) for job in jobs])


@router.get("/{job_id}")
def get_job(job_id: int, member: CurrentMember, db: Db) -> JobOut:
    job = db.get(Job, job_id)
    if job is None or job.member_id != member.id:
        raise NotFound("No such job.")
    return job_out(job)

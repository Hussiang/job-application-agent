
from datetime import datetime, timedelta, timezone

import pytest

from src.jobs.job import Job
from src.jobs.job_lifecycle_service import JobLifecycleService


def make_job(last_seen, active=True):
    return Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        last_seen=last_seen,
        active=active,
        is_active=active,
    )


def test_marks_old_job_stale():
    old_timestamp = (
        datetime.now(timezone.utc) - timedelta(days=31)
    ).isoformat()
    job = make_job(old_timestamp)

    stale_jobs = JobLifecycleService(30).mark_stale_jobs([job])

    assert stale_jobs == [job]
    assert job.active is False
    assert job.is_active is False


def test_keeps_recent_job_active():
    recent_timestamp = (
        datetime.now(timezone.utc) - timedelta(days=10)
    ).isoformat()
    job = make_job(recent_timestamp)

    stale_jobs = JobLifecycleService(30).mark_stale_jobs([job])

    assert stale_jobs == []
    assert job.active is True
    assert job.is_active is True


def test_supports_legacy_naive_timestamp():
    old_timestamp = (
        datetime.now(timezone.utc).replace(tzinfo=None)
        - timedelta(days=31)
    ).isoformat()
    job = make_job(old_timestamp)

    stale_jobs = JobLifecycleService(30).mark_stale_jobs([job])

    assert stale_jobs == [job]
    assert job.active is False
    assert job.is_active is False


def test_ignores_malformed_timestamp():
    job = make_job("not-a-valid-timestamp")

    stale_jobs = JobLifecycleService(30).mark_stale_jobs([job])

    assert stale_jobs == []
    assert job.active is True


def test_ignores_already_inactive_job():
    old_timestamp = (
        datetime.now(timezone.utc) - timedelta(days=60)
    ).isoformat()
    job = make_job(old_timestamp, active=False)

    stale_jobs = JobLifecycleService(30).mark_stale_jobs([job])

    assert stale_jobs == []
    assert job.active is False


def test_reactivates_job_and_updates_timestamp():
    old_timestamp = (
        datetime.now(timezone.utc) - timedelta(days=60)
    ).isoformat()
    job = make_job(old_timestamp, active=False)

    JobLifecycleService().reactivate_job(job)

    parsed_timestamp = datetime.fromisoformat(job.last_seen)

    assert job.active is True
    assert job.is_active is True
    assert parsed_timestamp.tzinfo is not None
    assert parsed_timestamp > datetime.now(timezone.utc) - timedelta(minutes=1)


@pytest.mark.parametrize("invalid_days", [0, -1, True, 1.5, "30"])
def test_rejects_invalid_stale_threshold(invalid_days):
    with pytest.raises(ValueError):
        JobLifecycleService(invalid_days)

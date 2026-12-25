import copy
from datetime import datetime, timedelta, timezone
from src.discovery.job_discovery_service import JobDiscoveryService
from src.jobs.job import Job


def test_incomplete_duplicate_does_not_erase_existing_data():
    service = JobDiscoveryService(
        job_source=None,
        job_repository=None,
        profile={},
    )

    existing_job = Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS, Docker and Kubernetes experience",
        skills=["AWS", "Docker", "Kubernetes"],
        responsibilities=["Deployment", "Monitoring"],
        experience_required=3,
        certification_requirement="preferred",
    )

    incoming_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Not specified",
        description="Updated job listing",
        skills=[],
        responsibilities=[],
        experience_required=None,
        certification_requirement=None,
    )

    service._update_existing_job(
        existing_job,
        incoming_job,
        "2026-11-16T15:30:00",
    )

    assert existing_job.skills == ["AWS", "Docker", "Kubernetes"]
    assert existing_job.responsibilities == ["Deployment", "Monitoring"]
    assert existing_job.experience_required == 3
    assert existing_job.certification_requirement == "preferred"
    assert existing_job.location == "Hyderabad"
    assert existing_job.description == "Updated job listing"
    assert existing_job.last_seen == "2026-11-16T15:30:00"

def test_duplicate_without_experience_preserves_existing_range():
    service = JobDiscoveryService(
        job_source=None,
        job_repository=None,
        profile={},
    )

    existing_job = Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Existing role",
        experience_required=3,
        experience_min_years=3,
        experience_max_years=8,
    )

    incoming_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Updated role",
    )

    service._update_existing_job(
        existing_job,
        incoming_job,
        "2026-12-22T15:30:00",
    )

    assert existing_job.experience_required == 3
    assert existing_job.experience_min_years == 3
    assert existing_job.experience_max_years == 8

def test_duplicate_job_accepts_meaningful_new_data():
    service = JobDiscoveryService(
        job_source=None,
        job_repository=None,
        profile={},
    )

    existing_job = Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Old description",
        skills=["AWS"],
    )

    incoming_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Bengaluru",
        description="Updated description",
        skills=["AWS", "Docker"],
    )

    service._update_existing_job(
        existing_job,
        incoming_job,
        "2026-11-16T15:30:00",
    )

    assert existing_job.location == "Bengaluru"
    assert existing_job.description == "Updated description"
    assert existing_job.skills == ["AWS", "Docker"]


def test_discovery_parses_job_description_before_filtering():
    class FakeJobSource:
        def search(self, query):
            return [Job(
                job_id=0,
                title="DevOps Engineer",
                company="Example Tech",
                location="Hyderabad",
                description=(
                    "We need AWS, Docker and Kubernetes experience. "
                    "Minimum of 3 years of experience. "
                    "Responsibilities include deployment, monitoring "
                    "and incident management."
                ),
                source="Adzuna",
                job_url="https://example.com/jobs/1",
            )]

    class FakeJobRepository:
        def get_next_job_id(self):
            return 1

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            self.saved_jobs = jobs

    profile = {
        "skills": {
            "cloud": ["AWS"],
            "containers": ["Docker", "Kubernetes"],
        },
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": ["Senior", "Lead"],
            "exclude_keywords": [],
        },
    }

    repository = FakeJobRepository()

    service = JobDiscoveryService(
        job_source=FakeJobSource(),
        job_repository=repository,
        profile=profile,
    )

    result = service.discover_jobs(
        queries=["DevOps Hyderabad"],
        existing_jobs=[],
    )

    assert len(result["new_jobs"]) == 1

    discovered_job = result["new_jobs"][0]

    assert discovered_job.skills == [
        "AWS",
        "Docker",
        "Kubernetes",
    ]
    assert "deployment" in discovered_job.responsibilities
    assert "monitoring" in discovered_job.responsibilities
    assert "incident management" in discovered_job.responsibilities
    assert discovered_job.experience_required == 3
    assert discovered_job.certification_requirement is None

    # Original source metadata must survive parsing.
    assert discovered_job.location == "Hyderabad"
    assert discovered_job.source == "Adzuna"
    assert discovered_job.job_url == "https://example.com/jobs/1"

    assert repository.saved_jobs == result["new_jobs"]


def test_discovery_reports_partial_failure_and_does_not_persist():
    from src.sources.adzuna_job_source import JobSearchResult

    class FakeSource:
        def search(self, query):
            if query == "failed":
                return JobSearchResult(
                    query=query,
                    success=False,
                    error="HTTP 503 after retries",
                )
            return JobSearchResult(
                query=query,
                success=True,
                jobs=[],
            )

    class FakeRepository:
        def __init__(self):
            self.saved = False

        def get_next_job_id(self):
            return 1

        def save_jobs(self, jobs):
            self.saved = True

        def find_duplicate(self, job, existing_jobs):
            return None

    repository = FakeRepository()
    service = JobDiscoveryService(FakeSource(), repository, {})
    result = service.discover_jobs(["successful-empty", "failed"], [])

    assert result["complete"] is False
    assert result["total_queries"] == 2
    assert result["successful_queries"] == 1
    assert result["failed_queries"] == [
        {"query": "failed", "error": "HTTP 503 after retries"}
    ]
    assert result["jobs_returned"] == 0
    assert repository.saved is False


def test_all_successful_empty_queries_are_complete():
    from src.sources.adzuna_job_source import JobSearchResult

    class FakeSource:
        def search(self, query):
            return JobSearchResult(query=query, success=True, jobs=[])

    class FakeRepository:
        def get_next_job_id(self):
            return 1

        def save_jobs(self, jobs):
            raise AssertionError("No changes should require persistence")

    service = JobDiscoveryService(FakeSource(), FakeRepository(), {})
    result = service.discover_jobs(["query-one", "query-two"], [])

    assert result["complete"] is True
    assert result["successful_queries"] == 2
    assert result["failed_queries"] == []



def test_successful_query_results_are_not_saved_when_another_query_fails():
    from src.sources.adzuna_job_source import JobSearchResult

    discovered = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        source="Adzuna",
        job_url="https://example.com/jobs/partial",
    )

    class FakeSource:
        def search(self, query):
            if query == "failed":
                return JobSearchResult(
                    query=query,
                    success=False,
                    error="Temporary API failure",
                )
            return JobSearchResult(
                query=query,
                success=True,
                jobs=[discovered],
            )

    class FakeRepository:
        def __init__(self):
            self.saved = False

        def get_next_job_id(self):
            return 1

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            self.saved = True

    profile = {
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }
    repository = FakeRepository()
    service = JobDiscoveryService(FakeSource(), repository, profile)

    result = service.discover_jobs(["successful", "failed"], [])

    assert result["complete"] is False
    assert len(result["new_jobs"]) == 1
    assert repository.saved is False


def test_incomplete_discovery_does_not_append_jobs_to_existing_collection():
    from src.sources.adzuna_job_source import JobSearchResult

    discovered = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        source="Adzuna",
        job_url="https://example.com/jobs/new",
    )

    class FakeSource:
        def search(self, query):
            if query == "failed":
                return JobSearchResult(
                    query=query,
                    success=False,
                    error="Temporary API failure",
                )
            return JobSearchResult(
                query=query,
                success=True,
                jobs=[discovered],
            )

    class FakeRepository:
        def get_next_job_id(self):
            return 10

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise AssertionError("Incomplete discovery must not save")

    profile = {
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    existing_jobs = []
    service = JobDiscoveryService(FakeSource(), FakeRepository(), profile)

    result = service.discover_jobs(
        ["successful", "failed"],
        existing_jobs,
    )

    assert result["complete"] is False
    assert len(result["new_jobs"]) == 1
    assert existing_jobs == []


def test_incomplete_discovery_does_not_modify_existing_duplicate():
    from src.sources.adzuna_job_source import JobSearchResult

    existing_job = Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Original description",
        skills=["AWS"],
        last_seen="2026-11-01T10:00:00",
    )

    incoming_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Bengaluru",
        description="Updated description",
        skills=["AWS", "Docker"],
        source="Adzuna",
    )

    class FakeSource:
        def search(self, query):
            if query == "failed":
                return JobSearchResult(
                    query=query,
                    success=False,
                    error="Temporary API failure",
                )
            return JobSearchResult(
                query=query,
                success=True,
                jobs=[incoming_job],
            )

    class FakeRepository:
        def get_next_job_id(self):
            return 2

        def find_duplicate(self, job, existing_jobs):
            for candidate in existing_jobs:
                if (
                    candidate.title == job.title
                    and candidate.company == job.company
                ):
                    return candidate

            return None

        def save_jobs(self, jobs):
            raise AssertionError("Incomplete discovery must not save")

    profile = {
        "skills": {"cloud": ["AWS", "Docker"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    existing_jobs = [existing_job]
    original_state = existing_job.to_dict()

    service = JobDiscoveryService(FakeSource(), FakeRepository(), profile)

    result = service.discover_jobs(
        ["successful", "failed"],
        existing_jobs,
    )

    assert result["complete"] is False
    assert existing_job.to_dict() == original_state
    assert existing_jobs == [existing_job]


def test_persist_false_does_not_modify_existing_collection():
    discovered = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        source="Adzuna",
    )

    class FakeSource:
        def search(self, query):
            return [discovered]

    class FakeRepository:
        def get_next_job_id(self):
            return 10

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise AssertionError("persist=False must not save")

    profile = {
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    existing_jobs = []
    service = JobDiscoveryService(FakeSource(), FakeRepository(), profile)

    result = service.discover_jobs(
        ["successful"],
        existing_jobs,
        persist=False,
    )

    assert result["complete"] is True
    assert len(result["new_jobs"]) == 1
    assert existing_jobs == []

def test_failed_persistence_does_not_modify_existing_collection():
    discovered = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        source="Adzuna",
    )

    class FakeSource:
        def search(self, query):
            return [discovered]

    class FakeRepository:
        def get_next_job_id(self):
            return 10

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise OSError("Simulated persistence failure")

    profile = {
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    existing_job = Job(
        job_id=1,
        title="Cloud Engineer",
        company="Existing Tech",
        location="Hyderabad",
        description="Existing description",
    )
    existing_jobs = [existing_job]
    original_state = existing_job.to_dict()

    service = JobDiscoveryService(
        FakeSource(),
        FakeRepository(),
        profile,
    )

    import pytest

    with pytest.raises(OSError, match="Simulated persistence failure"):
        service.discover_jobs(["successful"], existing_jobs)

    assert len(existing_jobs) == 1
    assert existing_jobs[0] is existing_job
    assert existing_job.to_dict() == original_state


def test_discovery_does_not_mutate_source_job():
    discovered = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        source="Adzuna",
    )
    original_state = discovered.to_dict()

    class FakeSource:
        def search(self, query):
            return [discovered]

    class FakeRepository:
        def get_next_job_id(self):
            return 10

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            pass

    profile = {
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    service = JobDiscoveryService(
        FakeSource(),
        FakeRepository(),
        profile,
    )

    result = service.discover_jobs(["successful"], [])

    assert result["complete"] is True
    assert discovered.to_dict() == original_state

def test_old_posting_is_rejected():
    old_date = (
        datetime.now(timezone.utc) - timedelta(days=10)
    ).isoformat()

    job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Old Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        posted_date=old_date,
        source="Adzuna",
    )

    class FakeSource:
        def search(self, query):
            return [job]

    class FakeRepository:
        def get_next_job_id(self):
            return 1

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise AssertionError("Expired job must not be saved")

    profile = {
        "job_discovery": {"max_posting_age_days": 7},
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    service = JobDiscoveryService(
        FakeSource(), FakeRepository(), profile
    )

    result = service.discover_jobs(["DevOps Hyderabad"], [])

    assert result["complete"] is True
    assert result["new_jobs"] == []
    assert result["expired_count"] == 1


def test_recent_posting_is_accepted():
    recent_date = (
        datetime.now(timezone.utc) - timedelta(days=2)
    ).isoformat()

    job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Recent Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        posted_date=recent_date,
        source="Adzuna",
    )

    class FakeSource:
        def search(self, query):
            return [job]

    class FakeRepository:
        def get_next_job_id(self):
            return 1

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            pass

    profile = {
        "job_discovery": {"max_posting_age_days": 7},
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    service = JobDiscoveryService(
        FakeSource(), FakeRepository(), profile
    )

    result = service.discover_jobs(["DevOps Hyderabad"], [])

    assert len(result["new_jobs"]) == 1
    assert result["expired_count"] == 0


def test_missing_posting_date_is_not_rejected():
    service = JobDiscoveryService(None, None, {
        "job_discovery": {"max_posting_age_days": 7}
    })

    assert service._is_within_posting_window(None) is True


def test_malformed_posting_date_is_not_rejected():
    service = JobDiscoveryService(None, None, {
        "job_discovery": {"max_posting_age_days": 7}
    })

    assert service._is_within_posting_window(
        "not-a-valid-date"
    ) is True


def test_old_duplicate_is_not_reactivated():
    old_date = (
        datetime.now(timezone.utc) - timedelta(days=15)
    ).isoformat()

    existing_job = Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        posted_date=old_date,
        source="Adzuna",
        active=False,
    )

    incoming_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Updated AWS and Linux role",
        posted_date=old_date,
        source="Adzuna",
    )

    class FakeSource:
        def search(self, query):
            return [incoming_job]

    class FakeRepository:
        def get_next_job_id(self):
            return 2

        def find_duplicate(self, job, existing_jobs):
            return existing_jobs[0]

        def save_jobs(self, jobs):
            pass

    profile = {
        "job_discovery": {"max_posting_age_days": 7},
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    service = JobDiscoveryService(
        FakeSource(), FakeRepository(), profile
    )

    original_state = existing_job.to_dict()

    result = service.discover_jobs(
        ["DevOps Hyderabad"], [existing_job]
    )

    assert result["expired_count"] == 1
    assert result["changed_jobs"] == []
    assert existing_job.to_dict() == original_state

def _create_date_test_service(incoming_job, existing_job):
    class FakeSource:
        def search(self, query):
            return [incoming_job]

    class FakeRepository:
        def __init__(self):
            self.saved_jobs = None

        def get_next_job_id(self):
            return 2

        def find_duplicate(self, job, existing_jobs):
            return existing_jobs[0]

        def save_jobs(self, jobs):
            self.saved_jobs = jobs

    profile = {
        "job_discovery": {"max_posting_age_days": 7},
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    repository = FakeRepository()
    service = JobDiscoveryService(FakeSource(), repository, profile)

    return service, repository


def _create_duplicate_job(posted_date):
    return Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        posted_date=posted_date,
        source="Adzuna",
        active=False,
    )


def test_fresh_incoming_date_takes_precedence_over_old_stored_date():
    old_date = (
        datetime.now(timezone.utc) - timedelta(days=15)
    ).isoformat()
    fresh_date = (
        datetime.now(timezone.utc) - timedelta(days=2)
    ).isoformat()

    existing_job = _create_duplicate_job(old_date)
    incoming_job = _create_duplicate_job(fresh_date)
    incoming_job.job_id = 0
    incoming_job.description = "Updated AWS and Linux role"

    service, repository = _create_date_test_service(
        incoming_job, existing_job
    )

    result = service.discover_jobs(["DevOps Hyderabad"], [existing_job])

    assert result["expired_count"] == 0
    assert len(result["changed_jobs"]) == 1
    updated_job = result["changed_jobs"][0]
    assert updated_job.posted_date == fresh_date
    assert updated_job.active is True
    assert repository.saved_jobs[0].posted_date == fresh_date

def test_malformed_incoming_date_falls_back_to_old_stored_date():
    old_date = (
        datetime.now(timezone.utc) - timedelta(days=15)
    ).isoformat()

    existing_job = _create_duplicate_job(old_date)
    incoming_job = _create_duplicate_job("not-a-valid-date")
    incoming_job.job_id = 0

    original_state = existing_job.to_dict()

    service, repository = _create_date_test_service(
        incoming_job, existing_job
    )

    result = service.discover_jobs(["DevOps Hyderabad"], [existing_job])

    assert result["expired_count"] == 1
    assert result["changed_jobs"] == []
    assert existing_job.to_dict() == original_state
    assert repository.saved_jobs is None


def test_missing_incoming_date_falls_back_to_old_stored_date():
    old_date = (
        datetime.now(timezone.utc) - timedelta(days=15)
    ).isoformat()

    existing_job = _create_duplicate_job(old_date)
    incoming_job = _create_duplicate_job(None)
    incoming_job.job_id = 0

    original_state = existing_job.to_dict()

    service, repository = _create_date_test_service(
        incoming_job, existing_job
    )

    result = service.discover_jobs(["DevOps Hyderabad"], [existing_job])

    assert result["expired_count"] == 1
    assert result["changed_jobs"] == []
    assert existing_job.to_dict() == original_state
    assert repository.saved_jobs is None


def test_malformed_incoming_date_does_not_overwrite_recent_stored_date():
    recent_date = (
        datetime.now(timezone.utc) - timedelta(days=2)
    ).isoformat()

    existing_job = _create_duplicate_job(recent_date)
    incoming_job = _create_duplicate_job("not-a-valid-date")
    incoming_job.job_id = 0
    incoming_job.description = "Updated AWS and Linux role"

    service, repository = _create_date_test_service(
        incoming_job, existing_job
    )

    result = service.discover_jobs(["DevOps Hyderabad"], [existing_job])

    assert result["expired_count"] == 0
    assert len(result["changed_jobs"]) == 1

    updated_job = result["changed_jobs"][0]

    assert updated_job.posted_date == recent_date
    assert updated_job.active is True
    assert repository.saved_jobs[0].posted_date == recent_date

    # The caller's original object must remain untouched.
    assert existing_job.posted_date == recent_date
    assert existing_job.active is False

def _make_stale_test_job(days_old=45):
    old_timestamp = (
        datetime.now(timezone.utc) - timedelta(days=days_old)
    ).isoformat()

    return Job(
        job_id=100,
        title="Cloud Engineer",
        company="Historical Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        last_seen=old_timestamp,
        active=True,
        is_active=True,
    )


def _make_empty_discovery_service(repository, source=None):
    class EmptySource:
        def search(self, query):
            return []

    profile = {
        "job_discovery": {
            "max_posting_age_days": 7,
            "stale_after_days": 30,
        },
        "skills": {"cloud": ["AWS", "Linux"]},
        "job_preferences": {
            "required_title_keywords": ["DevOps", "Cloud"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    return JobDiscoveryService(
        source if source is not None else EmptySource(),
        repository,
        profile,
    )


def test_stale_job_is_deactivated_after_complete_discovery():
    existing_job = _make_stale_test_job()

    class FakeRepository:
        saved_jobs = None

        def get_next_job_id(self):
            return 101

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            self.saved_jobs = copy.deepcopy(jobs)

    repository = FakeRepository()
    service = _make_empty_discovery_service(repository)
    existing_jobs = [existing_job]

    result = service.discover_jobs(["Cloud Hyderabad"], existing_jobs)

    assert result["complete"] is True
    assert result["stale_count"] == 1
    assert len(result["stale_jobs"]) == 1
    assert existing_jobs[0].active is False
    assert existing_jobs[0].is_active is False
    assert repository.saved_jobs[0].active is False
    assert repository.saved_jobs[0].is_active is False


def test_recent_unseen_job_remains_active():
    existing_job = _make_stale_test_job(days_old=10)

    class FakeRepository:
        def get_next_job_id(self):
            return 101

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise AssertionError(
                "No persistence expected when nothing changed"
            )

    service = _make_empty_discovery_service(FakeRepository())

    result = service.discover_jobs(
        ["Cloud Hyderabad"],
        [existing_job],
    )

    assert result["complete"] is True
    assert result["stale_count"] == 0
    assert existing_job.active is True


def test_failed_query_does_not_deactivate_stale_job():
    existing_job = _make_stale_test_job()
    original_state = existing_job.to_dict()

    class FailedResult:
        success = False
        jobs = []
        error = "Simulated source failure"

    class FailedSource:
        def search(self, query):
            return FailedResult()

    class FakeRepository:
        def get_next_job_id(self):
            return 101

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise AssertionError(
                "Failed discovery must not persist"
            )

    service = _make_empty_discovery_service(
        FakeRepository(),
        FailedSource(),
    )

    result = service.discover_jobs(
        ["Cloud Hyderabad"],
        [existing_job],
    )

    assert result["complete"] is False
    assert result["stale_count"] == 0
    assert existing_job.to_dict() == original_state


def test_persist_false_does_not_deactivate_original_stale_job():
    existing_job = _make_stale_test_job()
    original_state = existing_job.to_dict()

    class FakeRepository:
        def get_next_job_id(self):
            return 101

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise AssertionError(
                "persist=False must not save"
            )

    service = _make_empty_discovery_service(FakeRepository())

    result = service.discover_jobs(
        ["Cloud Hyderabad"],
        [existing_job],
        persist=False,
    )

    assert result["complete"] is True
    assert result["stale_count"] == 0
    assert existing_job.to_dict() == original_state


def test_failed_stale_persistence_does_not_mutate_original_job():
    existing_job = _make_stale_test_job()
    original_state = existing_job.to_dict()

    class FakeRepository:
        def get_next_job_id(self):
            return 101

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            assert jobs[0].active is False
            assert jobs[0].is_active is False
            raise OSError("Simulated stale persistence failure")

    service = _make_empty_discovery_service(FakeRepository())

    import pytest

    with pytest.raises(
        OSError,
        match="Simulated stale persistence failure",
    ):
        service.discover_jobs(
            ["Cloud Hyderabad"],
            [existing_job],
        )

    assert existing_job.to_dict() == original_state

def test_empty_query_list_does_not_deactivate_stale_jobs():
    existing_job = _make_stale_test_job()
    original_state = existing_job.to_dict()

    class FakeRepository:
        def get_next_job_id(self):
            return 101

        def find_duplicate(self, job, existing_jobs):
            return None

        def save_jobs(self, jobs):
            raise AssertionError(
                "Empty discovery must not persist stale changes"
            )

    service = _make_empty_discovery_service(FakeRepository())

    result = service.discover_jobs([], [existing_job])

    assert result["complete"] is True
    assert result["stale_count"] == 0
    assert existing_job.to_dict() == original_state

def test_duplicate_experience_range_is_updated_atomically():
    service = JobDiscoveryService(
        job_source=None,
        job_repository=None,
        profile={},
    )

    existing_job = Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Existing role",
        experience_required=3,
        experience_min_years=3,
        experience_max_years=8,
    )

    incoming_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Updated role",
        experience_required=4,
        experience_min_years=4,
        experience_max_years=6,
    )

    service._update_existing_job(
        existing_job,
        incoming_job,
        "2026-12-22T15:30:00",
    )

    assert existing_job.experience_required == 4
    assert existing_job.experience_min_years == 4
    assert existing_job.experience_max_years == 6


def test_duplicate_single_experience_clears_old_maximum():
    service = JobDiscoveryService(
        job_source=None,
        job_repository=None,
        profile={},
    )

    existing_job = Job(
        job_id=1,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Existing role",
        experience_required=3,
        experience_min_years=3,
        experience_max_years=8,
    )

    incoming_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="Updated role",
        experience_required=3,
        experience_min_years=3,
        experience_max_years=None,
    )

    service._update_existing_job(
        existing_job,
        incoming_job,
        "2026-12-22T15:30:00",
    )

    assert existing_job.experience_required == 3
    assert existing_job.experience_min_years == 3
    assert existing_job.experience_max_years is None


def _create_enrichment_test_environment(jobs):
    class FakeSource:
        def __init__(self, jobs):
            self.jobs = jobs

        def search(self, query):
            return self.jobs

    class FakeRepository:
        def __init__(self):
            self.saved_jobs = None

        def get_next_job_id(self):
            return 10

        def find_duplicate(self, job, existing_jobs):
            for existing in existing_jobs:
                if (
                    existing.title.lower() == job.title.lower()
                    and existing.company.lower() == job.company.lower()
                ):
                    return existing
            return None

        def save_jobs(self, jobs):
            self.saved_jobs = copy.deepcopy(jobs)

    profile = {
        "skills": {
            "cloud": ["AWS"],
            "containers": ["Docker", "Kubernetes"],
        },
        "job_preferences": {
            "required_title_keywords": ["DevOps"],
            "exclude_title_keywords": [],
            "exclude_keywords": [],
        },
    }

    source = FakeSource(jobs)
    repository = FakeRepository()
    service = JobDiscoveryService(source, repository, profile)

    return source, repository, service


def test_discovery_persists_job_without_description():
    incomplete_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="",
        source="Adzuna",
        job_url="https://example.com/jobs/1",
    )

    source, repository, service = _create_enrichment_test_environment(
        [incomplete_job]
    )

    existing_jobs = []
    result = service.discover_jobs(["DevOps Hyderabad"], existing_jobs)

    assert result["complete"] is True
    assert len(result["new_jobs"]) == 1
    assert len(existing_jobs) == 1

    discovered = existing_jobs[0]

    assert discovered.job_id == 10
    assert discovered.data_quality_status == "INCOMPLETE"
    assert discovered.description == ""
    assert discovered.skills == []
    assert repository.saved_jobs is not None
    assert repository.saved_jobs[0].data_quality_status == "INCOMPLETE"


def test_discovery_enriches_existing_incomplete_job():
    incomplete_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="",
        source="Adzuna",
        job_url="https://example.com/jobs/1",
    )

    source, repository, service = _create_enrichment_test_environment(
        [incomplete_job]
    )

    existing_jobs = []

    first_result = service.discover_jobs(
        ["DevOps Hyderabad"],
        existing_jobs,
    )

    assert first_result["complete"] is True
    assert len(existing_jobs) == 1
    assert existing_jobs[0].data_quality_status == "INCOMPLETE"

    original_id = existing_jobs[0].job_id

    source.jobs = [
        Job(
            job_id=0,
            title="DevOps Engineer",
            company="Example Tech",
            location="Hyderabad",
            description=(
                "We need AWS, Docker and Kubernetes experience. "
                "Minimum of 3 years of experience. "
                "Responsibilities include deployment and monitoring."
            ),
            source="Adzuna",
            job_url="https://example.com/jobs/1",
        )
    ]

    second_result = service.discover_jobs(
        ["DevOps Hyderabad"],
        existing_jobs,
    )

    assert second_result["complete"] is True
    assert len(second_result["new_jobs"]) == 0
    assert len(existing_jobs) == 1

    enriched = existing_jobs[0]

    assert enriched.job_id == original_id
    assert enriched.data_quality_status == "COMPLETE"
    assert enriched.description != ""
    assert {"AWS", "Docker", "Kubernetes"}.issubset(
        set(enriched.skills)
    )
    assert enriched.experience_min_years == 3

    assert repository.saved_jobs is not None
    assert repository.saved_jobs[0].job_id == original_id
    assert repository.saved_jobs[0].data_quality_status == "COMPLETE"


def test_incomplete_duplicate_does_not_erase_complete_job():
    existing_job = Job(
        job_id=5,
        title="DevOps Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS, Docker and Kubernetes experience.",
        skills=["AWS", "Docker", "Kubernetes"],
        responsibilities=["Deployment", "Monitoring"],
        experience_required=3,
        experience_min_years=3,
        experience_max_years=5,
        source="Adzuna",
        job_url="https://example.com/jobs/1",
    )

    incomplete_job = Job(
        job_id=0,
        title="DevOps Engineer",
        company="Example Tech",
        location="Not specified",
        description="",
        skills=[],
        responsibilities=[],
        source="Adzuna",
        job_url="https://example.com/jobs/1",
    )

    source, repository, service = _create_enrichment_test_environment(
        [incomplete_job]
    )

    existing_jobs = [existing_job]

    result = service.discover_jobs(
        ["DevOps Hyderabad"],
        existing_jobs,
    )

    assert result["complete"] is True
    assert len(result["new_jobs"]) == 0
    assert len(existing_jobs) == 1

    preserved = existing_jobs[0]

    assert preserved.job_id == 5
    assert preserved.data_quality_status == "COMPLETE"
    assert preserved.description == (
        "AWS, Docker and Kubernetes experience."
    )
    assert preserved.skills == ["AWS", "Docker", "Kubernetes"]
    assert preserved.responsibilities == ["Deployment", "Monitoring"]
    assert preserved.experience_min_years == 3
    assert preserved.experience_max_years == 5
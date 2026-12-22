from src.jobs.job import Job


def make_job(**kwargs):
    return Job(
        job_id=1,
        title="Cloud Engineer",
        company="Example Tech",
        location="Hyderabad",
        description="AWS and Linux role",
        **kwargs,
    )


def test_active_is_authoritative_when_both_fields_are_provided():
    job = make_job(active=False, is_active=True)

    assert job.active is False
    assert job.is_active is False
    assert job.to_dict()["active"] is False
    assert job.to_dict()["is_active"] is False


def test_legacy_is_active_is_used_when_active_is_omitted():
    job = make_job(is_active=False)

    assert job.active is False
    assert job.is_active is False


def test_active_defaults_to_true():
    job = make_job()

    assert job.active is True
    assert job.is_active is True


def test_from_dict_supports_legacy_is_active_only():
    data = make_job().to_dict()
    data.pop("active")
    data["is_active"] = False

    job = Job.from_dict(data)

    assert job.active is False
    assert job.is_active is False


def test_from_dict_prefers_active_when_fields_conflict():
    data = make_job().to_dict()
    data["active"] = False
    data["is_active"] = True

    job = Job.from_dict(data)

    assert job.active is False
    assert job.is_active is False


def test_from_dict_keeps_both_fields_synchronized():
    job = make_job(active=False)
    restored = Job.from_dict(job.to_dict())

    assert restored.active is False
    assert restored.is_active is False
    assert restored.to_dict() == job.to_dict()

import pytest

@pytest.mark.parametrize("invalid_value", ["false", "true", 0, 1])
def test_active_rejects_invalid_explicit_values(invalid_value):
    with pytest.raises(ValueError, match="active must be a boolean"):
        make_job(active=invalid_value)
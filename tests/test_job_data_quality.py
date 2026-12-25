
import pytest

from src.jobs.job import Job


def create_job(**overrides):
    data = {
        "job_id": 1,
        "title": "DevOps Engineer",
        "company": "Example Tech",
        "location": "Hyderabad",
        "description": "AWS and Kubernetes role.",
    }
    data.update(overrides)
    return Job(**data)


def test_complete_job_has_complete_data_quality():
    job = create_job()

    assert job.data_quality_status == "COMPLETE"
    assert job.is_complete is True


@pytest.mark.parametrize("description", [None, "", "   "])
def test_missing_description_creates_incomplete_job(description):
    job = create_job(description=description)

    assert job.description == ""
    assert job.data_quality_status == "INCOMPLETE"
    assert job.is_complete is False


def test_missing_description_does_not_break_serialization():
    job = create_job(description=None)

    serialized = job.to_dict()
    restored = Job.from_dict(serialized)

    assert restored.description == ""
    assert restored.data_quality_status == "INCOMPLETE"


def test_legacy_record_without_description_key_loads():
    legacy_data = {
        "id": 10,
        "title": "Cloud Engineer",
        "company": "Example Tech",
        "location": "Hyderabad",
    }

    job = Job.from_dict(legacy_data)

    assert job.description == ""
    assert job.data_quality_status == "INCOMPLETE"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", ""),
        ("company", ""),
        ("title", "   "),
        ("company", "   "),
    ],
)
def test_missing_job_identity_is_still_rejected(field, value):
    with pytest.raises(ValueError, match="Missing or invalid required fields"):
        create_job(**{field: value})


def test_non_string_description_is_rejected():
    with pytest.raises(ValueError, match="description must be a string or None"):
        create_job(description=123)

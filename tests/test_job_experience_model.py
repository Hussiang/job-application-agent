
import pytest

from src.jobs.job import Job


def create_job(**overrides):
    data = {
        "job_id": 1,
        "title": "DevOps Engineer",
        "company": "Example Tech",
        "location": "Hyderabad",
        "description": "Cloud infrastructure role.",
    }

    data.update(overrides)
    return Job(**data)


def test_legacy_experience_required_populates_minimum():
    job = create_job(experience_required=3)

    assert job.experience_required == 3
    assert job.experience_min_years == 3
    assert job.experience_max_years is None


def test_experience_range_preserves_both_bounds():
    job = create_job(
        experience_required=3,
        experience_min_years=3,
        experience_max_years=8,
    )

    assert job.experience_required == 3
    assert job.experience_min_years == 3
    assert job.experience_max_years == 8


def test_invalid_experience_range_is_rejected():
    with pytest.raises(
        ValueError,
        match="experience_max_years cannot be less",
    ):
        create_job(
            experience_min_years=8,
            experience_max_years=3,
        )


def test_experience_range_serialization_round_trip():
    original = create_job(
        experience_required=3,
        experience_min_years=3,
        experience_max_years=8,
    )

    restored = Job.from_dict(original.to_dict())

    assert restored.experience_required == 3
    assert restored.experience_min_years == 3
    assert restored.experience_max_years == 8


def test_legacy_record_without_range_fields_loads():
    legacy_data = {
        "id": 10,
        "title": "Cloud Engineer",
        "company": "Example Tech",
        "location": "Hyderabad",
        "description": "AWS role.",
        "experience_required": 4,
    }

    job = Job.from_dict(legacy_data)

    assert job.experience_required == 4
    assert job.experience_min_years == 4
    assert job.experience_max_years is None

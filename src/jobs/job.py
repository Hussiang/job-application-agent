from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


VALID_JOB_STATUSES = [
    "NEW",
    "ANALYZED",
    "SHORTLISTED",
    "APPLIED",
    "REJECTED",
    "ARCHIVED",
]


@dataclass
class Job:
    job_id: int
    title: str
    company: str
    location: str
    description: Optional[str]

    skills: List[str] = field(default_factory=list)
    responsibilities: List[str] = field(default_factory=list)

    experience_required: Optional[float] = None
    experience_min_years: Optional[float] = None
    experience_max_years: Optional[float] = None
    certification_requirement: Optional[str] = None

    posted_date: Optional[str] = None
    source: Optional[str] = None
    job_url: Optional[str] = None

    is_active: bool = True

    discovered_at: str = field(
        default_factory=lambda: datetime.now().isoformat()
    )

    first_seen: str = field(
        default_factory=lambda: datetime.now().isoformat()
    )

    last_seen: str = field(
        default_factory=lambda: datetime.now().isoformat()
    )

    active: Optional[bool] = None

    telegram_notified: bool = False
    notification_hash: Optional[str] = None

    status: str = "NEW"

    def __post_init__(self):
        self._validate_required_fields()
        self._normalize_fields()

        # Explicit active value takes precedence.
        # Otherwise, preserve the legacy is_active value.
        if self.active is None:
            self.active = self.is_active

        if not isinstance(self.active, bool):
            raise ValueError("active must be a boolean")

        self.is_active = self.active

    def _validate_required_fields(self):
        required_fields = {
            "job_id": self.job_id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
        }
        missing_fields = [
            field_name
            for field_name, value in required_fields.items()
            if (
                value is None
                or (
                    isinstance(value, str)
                    and not value.strip()
                )
            )
        ]

        if missing_fields:
            raise ValueError(
                "Missing or invalid required fields: "
                + ", ".join(missing_fields)
            )

        normalized_status = (
            self.status or ""
        ).upper().strip()

        if normalized_status not in VALID_JOB_STATUSES:
            raise ValueError(
                f"Invalid job status: {self.status}. "
                f"Valid statuses are: "
                f"{', '.join(VALID_JOB_STATUSES)}"
            )

    def _normalize_fields(self):
        self.title = self.title.strip()
        self.company = self.company.strip()
        self.location = self.location.strip()
        if self.description is None:
            self.description = ""
        elif not isinstance(self.description, str):
            raise ValueError("description must be a string or None")
        else:
            self.description = self.description.strip()

        self.skills = [
            skill.strip()
            for skill in self.skills
            if isinstance(skill, str)
            and skill.strip()
        ]

        self.responsibilities = [
            responsibility.strip()
            for responsibility in self.responsibilities
            if (
                isinstance(responsibility, str)
                and responsibility.strip()
            )
        ]

        if self.certification_requirement:
            self.certification_requirement = (
                self.certification_requirement.strip()
            )

        if self.source:
            self.source = self.source.strip()

        if self.job_url:
            self.job_url = self.job_url.strip()

        self.status = self.status.upper().strip()

        # Preserve compatibility with legacy records.
        if self.experience_min_years is None:
            self.experience_min_years = self.experience_required

        if self.experience_required is None:
            self.experience_required = self.experience_min_years

        if (
            self.experience_min_years is not None
            and self.experience_max_years is not None
            and self.experience_max_years < self.experience_min_years
        ):
            raise ValueError(
                "experience_max_years cannot be less than "
                "experience_min_years"
            )
    @property
    def data_quality_status(self) -> str:
        """
        Determine whether the job has enough description data
        to proceed with normal evaluation.
        """
        return "COMPLETE" if self.description else "INCOMPLETE"


    @property
    def is_complete(self) -> bool:
        """Return whether the job has a non-empty description."""
        return self.data_quality_status == "COMPLETE"

    def to_dict(self) -> dict:
        return {
            "id": self.job_id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "description": self.description,
            "skills": self.skills,
            "responsibilities": self.responsibilities,
            "experience_required": self.experience_required,
            "experience_min_years": self.experience_min_years,
            "experience_max_years": self.experience_max_years,
            "certification_requirement": (
                self.certification_requirement
            ),
            "posted_date": self.posted_date,
            "source": self.source,
            "job_url": self.job_url,
            "is_active": self.is_active,
            "discovered_at": self.discovered_at,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "active": self.active,
            "telegram_notified": self.telegram_notified,
            "status": self.status,
            "notification_hash": self.notification_hash,
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            job_id=data["id"],
            title=data["title"],
            company=data["company"],
            location=data.get(
                "location",
                "Not specified",
            ),
            description=data.get("description", ""),
            skills=data.get("skills", []),
            responsibilities=data.get("responsibilities", []),
            experience_required=data.get("experience_required"),
            experience_min_years=data.get(
                "experience_min_years",
                data.get("experience_required"),
            ),
            experience_max_years=data.get("experience_max_years"),
            certification_requirement=data.get(
                "certification_requirement"
            ),
            posted_date=data.get("posted_date"),
            source=data.get("source"),
            job_url=data.get("job_url"),
            is_active=data.get(
                "is_active",
                data.get("active", True),
            ),
            active=data.get(
                "active",
                data.get("is_active", True),
            ),
            discovered_at=data.get(
                "discovered_at",
                datetime.now().isoformat(),
            ),
            first_seen=data.get(
                "first_seen",
                data.get(
                    "discovered_at",
                    datetime.now().isoformat(),
                ),
            ),
            last_seen=data.get(
                "last_seen",
                data.get(
                    "discovered_at",
                    datetime.now().isoformat(),
                ),
            ),
            telegram_notified=data.get(
                "telegram_notified",
                False,
            ),
            status=data.get("status", "NEW"),
            notification_hash=data.get("notification_hash"),
        )

from datetime import datetime, timedelta, timezone


class JobLifecycleService:
    """Manage discovery availability without deleting historical job records."""

    def __init__(self, stale_after_days: int = 30):
        if (
            isinstance(stale_after_days, bool)
            or not isinstance(stale_after_days, int)
            or stale_after_days < 1
        ):
            raise ValueError("stale_after_days must be a positive integer")

        self.stale_after_days = stale_after_days

    @staticmethod
    def _parse_timestamp(value: str) -> datetime | None:
        """Parse timestamps consistently as timezone-aware UTC."""
        if not value or not isinstance(value, str):
            return None

        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (ValueError, TypeError, OverflowError):
            return None

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    @staticmethod
    def _set_active(job, active: bool) -> None:
        job.active = active
        job.is_active = active

    def mark_stale_jobs(self, jobs: list) -> list:
        current_time = datetime.now(timezone.utc)
        cutoff_time = current_time - timedelta(days=self.stale_after_days)
        stale_jobs = []

        for job in jobs:
            if not job.active:
                continue

            last_seen = self._parse_timestamp(job.last_seen)
            if last_seen is None:
                continue

            if last_seen < cutoff_time:
                self._set_active(job, False)
                stale_jobs.append(job)

        return stale_jobs

    def reactivate_job(self, job) -> None:
        self._set_active(job, True)
        job.last_seen = datetime.now(timezone.utc).isoformat()

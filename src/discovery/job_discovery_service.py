
import copy
from datetime import datetime, timedelta, timezone
from src.discovery.job_relevance_filter import JobRelevanceFilter
from src.jobs.job_parser import parse_job_description


class JobDiscoveryService:

    def __init__(self, job_source, job_repository, profile):
        self.job_source = job_source
        self.job_repository = job_repository
        self.relevance_filter = JobRelevanceFilter(profile)

        discovery_config = profile.get("job_discovery", {})
        if not isinstance(discovery_config, dict):
            raise ValueError("job_discovery must be a dictionary")

        max_posting_age_days = discovery_config.get(
            "max_posting_age_days", 7
        )

        if (
            isinstance(max_posting_age_days, bool)
            or not isinstance(max_posting_age_days, int)
            or max_posting_age_days < 1
        ):
            raise ValueError(
                "max_posting_age_days must be a positive integer"
            )

        self.max_posting_age_days = max_posting_age_days

        skills_by_category = profile.get("skills", {})
        self.known_skills = [
            skill
            for category_skills in skills_by_category.values()
            for skill in category_skills
        ]
    @staticmethod
    def _parse_posted_date(posted_date):
        """Parse a posting date into a timezone-aware datetime."""
        if not posted_date:
            return None

        try:
            parsed = datetime.fromisoformat(
                str(posted_date).replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)

            return parsed.astimezone(timezone.utc)

        except (ValueError, TypeError, OverflowError):
            return None

    def _is_within_posting_window(self, posted_date):
        """
        Reject known-old postings.

        Missing or malformed dates are retained because their age
        cannot be established reliably.
        """
        parsed_date = self._parse_posted_date(posted_date)

        if parsed_date is None:
            return True

        cutoff = (
            datetime.now(timezone.utc)
            - timedelta(days=self.max_posting_age_days)
        )

        return parsed_date >= cutoff
    def discover_jobs(self, queries, existing_jobs, persist=True):
        # Work on an isolated copy. The caller's list remains untouched
        # until a complete discovery run has been successfully saved.
        staged_jobs = copy.deepcopy(existing_jobs)

        new_jobs = []
        changed_jobs = []
        failed_queries = []
        successful_queries = 0

        next_job_id = self.job_repository.get_next_job_id()
        total_jobs_found = 0
        rejected_count = 0
        duplicate_count = 0
        updated_count = 0
        expired_count = 0
        current_time = datetime.now().isoformat()

        for query in queries:
            print(f"\nSearching jobs for: {query}")
            search_result = self.job_source.search(query)

            # Support structured search results and legacy list responses.
            if (
                hasattr(search_result, "success")
                and hasattr(search_result, "jobs")
            ):
                if not search_result.success:
                    failed_queries.append({
                        "query": query,
                        "error": search_result.error or "Source search failed",
                    })
                    print(f"Search failed: {query}")
                    continue

                jobs = search_result.jobs

            elif isinstance(search_result, list):
                jobs = search_result

            else:
                failed_queries.append({
                    "query": query,
                    "error": "Source returned an unsupported result",
                })
                continue

            successful_queries += 1
            total_jobs_found += len(jobs)

            for source_job in jobs:
                # Do not mutate objects owned by the source.
                job = copy.deepcopy(source_job)

                parsed_job = parse_job_description(
                    job.title,
                    job.company,
                    job.description,
                    self.known_skills,
                )

                job.skills = list(dict.fromkeys(
                    (job.skills or []) + (parsed_job.skills or [])
                ))

                job.responsibilities = list(dict.fromkeys(
                    (job.responsibilities or [])
                    + (parsed_job.responsibilities or [])
                ))

                if parsed_job.experience_required is not None:
                    job.experience_required = parsed_job.experience_required

                if parsed_job.certification_requirement is not None:
                    job.certification_requirement = (
                        parsed_job.certification_requirement
                    )

                is_relevant, reason = self.relevance_filter.is_relevant(job)

                if not is_relevant:
                    rejected_count += 1
                    print(f"Rejected: {job.title} - {reason}")
                    continue

                existing_job = self.job_repository.find_duplicate(
                    job,
                    staged_jobs,
                )

                if existing_job:
                    duplicate_count += 1

                    # Prefer a valid incoming date. Otherwise, use the
                    # existing stored date to determine posting freshness.
                    incoming_date = self._parse_posted_date(job.posted_date)
                    existing_date = self._parse_posted_date(
                        existing_job.posted_date
                    )
                    effective_posted_date = incoming_date or existing_date

                    if (
                        effective_posted_date is not None
                        and not self._is_within_posting_window(
                            effective_posted_date.isoformat()
                        )
                    ):
                        expired_count += 1
                        print(
                            f"Expired posting ignored: {job.title} - "
                            f"{job.company}"
                        )
                        continue

                    fields_changed = self._update_existing_job(
                        existing_job,
                        job,
                        current_time,
                    )

                    if fields_changed:
                        changed_jobs.append(existing_job)
                        print(
                            f"Job changed: {existing_job.title} - "
                            f"{existing_job.company}"
                        )
                    else:
                        print(
                            f"Duplicate updated: {job.title} - {job.company}"
                        )

                    updated_count += 1
                    continue
                if not self._is_within_posting_window(job.posted_date):
                    expired_count += 1
                    print(f"Expired posting rejected: {job.title}")
                    continue
                job.job_id = next_job_id
                job.first_seen = current_time
                job.last_seen = current_time
                job.active = True

                next_job_id += 1
                staged_jobs.append(job)
                new_jobs.append(job)

                print(f"New job discovered: {job.title} - {job.company}")

        complete = (
            not failed_queries
            and successful_queries == len(queries)
        )

        # Commit only after every query succeeds and persistence succeeds.
        if (
            persist
            and complete
            and (new_jobs or changed_jobs or updated_count)
        ):
            self.job_repository.save_jobs(staged_jobs)

            # Preserve the original list object for callers holding a reference.
            existing_jobs[:] = staged_jobs

        print("\n========== DISCOVERY SUMMARY ==========")
        print(f"Search queries: {len(queries)}")
        print(f"Successful queries: {successful_queries}")
        print(f"Failed queries: {len(failed_queries)}")
        print(f"Jobs returned: {total_jobs_found}")
        print(f"New jobs added: {len(new_jobs)}")
        print(f"Changed jobs: {len(changed_jobs)}")
        print(f"Duplicates updated: {duplicate_count}")
        print(f"Rejected: {rejected_count}")
        print(f"Expired postings ignored: {expired_count}")
        return {
            "new_jobs": new_jobs,
            "changed_jobs": changed_jobs,
            "complete": complete,
            "total_queries": len(queries),
            "successful_queries": successful_queries,
            "failed_queries": failed_queries,
            "jobs_returned": total_jobs_found,
            "expired_count": expired_count,
        }

    def _update_existing_job(
        self,
        existing_job,
        new_job,
        current_time,
    ) -> bool:
        fields_changed = False

        fields_to_update = [
            "title",
            "company",
            "location",
            "description",
            "skills",
            "responsibilities",
            "experience_required",
            "certification_requirement",
            "posted_date",
            "source",
            "job_url",
        ]

        for field_name in fields_to_update:
            old_value = getattr(existing_job, field_name)
            new_value = getattr(new_job, field_name)

            if new_value is None or new_value == "":
                continue
            # Never replace a valid stored posting date with invalid data.
            if (
                field_name == "posted_date"
                and self._parse_posted_date(new_value) is None
            ):
                continue
            if isinstance(new_value, list) and not new_value:
                continue

            if field_name == "location" and new_value == "Not specified":
                continue

            if old_value != new_value:
                setattr(existing_job, field_name, new_value)
                fields_changed = True

        existing_job.last_seen = current_time

        if not existing_job.active:
            existing_job.active = True
            fields_changed = True

        return fields_changed


def build_search_queries(profile):
    """Build prioritized job-search queries with balanced keyword coverage."""

    if not isinstance(profile, dict):
        return []

    target_roles = profile.get("target_roles") or {}
    discovery_config = profile.get("job_discovery") or {}

    if not isinstance(target_roles, dict):
        target_roles = {}

    if not isinstance(discovery_config, dict):
        discovery_config = {}

    max_queries = discovery_config.get("max_queries", 50)

    if (
        isinstance(max_queries, bool)
        or not isinstance(max_queries, int)
        or max_queries < 1
    ):
        raise ValueError(
            "job_discovery.max_queries must be a positive integer"
        )

    def valid_values(values):
        if not isinstance(values, (list, tuple)):
            return []

        return [
            value.strip()
            for value in values
            if isinstance(value, str) and value.strip()
        ]

    locations = valid_values(
        discovery_config.get("locations")
    )
    high_priority_roles = valid_values(
        target_roles.get("high_priority")
    )
    medium_priority_roles = valid_values(
        target_roles.get("medium_priority")
    )
    keywords = valid_values(
        discovery_config.get("search_keywords")
    )

    queries = []
    seen = set()

    def add_query(query):
        query = " ".join(query.split()).strip()
        normalized = query.casefold()

        if (
            query
            and normalized not in seen
            and len(queries) < max_queries
        ):
            queries.append(query)
            seen.add(normalized)

    def add_role_queries(roles):
        for role in roles:
            for location in locations:
                add_query(f"{role} {location}")

    # Preserve complete role coverage when the configured limit permits it.
    add_role_queries(high_priority_roles)
    add_role_queries(medium_priority_roles)

    if not locations or not keywords:
        return queries

    # Build keyword/location pairs in a rotating location order.

    # Select one location per keyword before allocating additional
    # locations to any keyword.
    for location_index in range(len(locations)):
        for keyword_index, keyword in enumerate(keywords):
            if len(queries) >= max_queries:
                break

            location = locations[
                (keyword_index + location_index) % len(locations)
            ]

            add_query(f"{keyword} {location}")

        if len(queries) >= max_queries:
            break

    return queries

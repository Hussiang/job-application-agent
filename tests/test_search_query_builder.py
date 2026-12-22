import pytest

from src.discovery.search_query_builder import build_search_queries


def test_builds_high_priority_roles_before_medium_priority_roles():
    profile = {
        "target_roles": {
            "high_priority": ["Cloud Support Engineer"],
            "medium_priority": ["Linux Engineer"],
        },
        "job_discovery": {
            "locations": ["Hyderabad"],
            "search_keywords": [],
        },
    }

    assert build_search_queries(profile) == [
        "Cloud Support Engineer Hyderabad",
        "Linux Engineer Hyderabad",
    ]


def test_builds_individual_keyword_searches_for_each_location():
    profile = {
        "target_roles": {
            "high_priority": [],
            "medium_priority": [],
        },
        "job_discovery": {
            "locations": ["Hyderabad", "Remote"],
            "search_keywords": ["AWS", "Linux"],
        },
    }

    assert build_search_queries(profile) == [
        "AWS Hyderabad",
        "Linux Remote",
        "AWS Remote",
        "Linux Hyderabad",
    ]


def test_deduplicates_queries_case_insensitively():
    profile = {
        "target_roles": {
            "high_priority": ["DevOps Engineer"],
            "medium_priority": ["devops engineer"],
        },
        "job_discovery": {
            "locations": ["Hyderabad"],
            "search_keywords": [],
        },
    }

    assert build_search_queries(profile) == [
        "DevOps Engineer Hyderabad"
    ]


def test_handles_missing_configuration():
    assert build_search_queries({}) == []


def test_applies_configured_query_limit():
    profile = {
        "target_roles": {
            "high_priority": [],
            "medium_priority": [],
        },
        "job_discovery": {
            "locations": ["Hyderabad", "Bengaluru", "Remote"],
            "search_keywords": [
                "AWS",
                "Linux",
                "Docker",
            ],
            "max_queries": 4,
        },
    }

    assert build_search_queries(profile) == [
        "AWS Hyderabad",
        "Linux Bengaluru",
        "Docker Remote",
        "AWS Bengaluru",
    ]


def test_all_keywords_are_included_when_budget_allows():
    profile = {
        "target_roles": {
            "high_priority": [],
            "medium_priority": [],
        },
        "job_discovery": {
            "locations": ["Hyderabad"],
            "search_keywords": [
                "AWS",
                "Linux",
                "Docker",
                "Kubernetes",
                "Terraform",
                "CI/CD",
                "Python",
                "Application Support",
                "Production Support",
                "Cloud Operations",
            ],
            "max_queries": 50,
        },
    }

    queries = build_search_queries(profile)

    assert len(queries) == 10

    for keyword in profile["job_discovery"]["search_keywords"]:
        assert f"{keyword} Hyderabad" in queries


def test_rejects_invalid_query_limit():
    profile = {
        "job_discovery": {
            "max_queries": 0,
        },
    }

    with pytest.raises(ValueError):
        build_search_queries(profile)


def test_ignores_invalid_entries():
    profile = {
        "target_roles": {
            "high_priority": [" Cloud Engineer ", None, ""],
            "medium_priority": "invalid",
        },
        "job_discovery": {
            "locations": [" Hyderabad ", None],
            "search_keywords": [" AWS ", 123, ""],
        },
    }

    assert build_search_queries(profile) == [
        "Cloud Engineer Hyderabad",
        "AWS Hyderabad",
    ]

def test_covers_all_keywords_before_repeating_locations():
    profile = {
        "target_roles": {
            "high_priority": [],
            "medium_priority": [],
        },
        "job_discovery": {
            "locations": ["Hyderabad", "Bengaluru", "Remote"],
            "search_keywords": [
                "AWS",
                "Linux",
                "Docker",
                "Kubernetes",
                "Terraform",
                "CI/CD",
                "Python",
                "Application Support",
                "Production Support",
                "Cloud Operations",
            ],
            "max_queries": 10,
        },
    }

    queries = build_search_queries(profile)

    assert len(queries) == 10

    for keyword in profile["job_discovery"]["search_keywords"]:
        assert any(query.startswith(f"{keyword} ") for query in queries)
def test_rejects_boolean_query_limit():
    profile = {
        "job_discovery": {
            "max_queries": True,
        },
    }

    with pytest.raises(ValueError):
        build_search_queries(profile)


def test_query_limit_preserves_high_priority_role_order():
    profile = {
        "target_roles": {
            "high_priority": [
                "Cloud Support Engineer",
                "Associate Cloud Engineer",
            ],
            "medium_priority": [
                "Linux Engineer",
            ],
        },
        "job_discovery": {
            "locations": ["Hyderabad", "Remote"],
            "search_keywords": ["AWS"],
            "max_queries": 3,
        },
    }

    assert build_search_queries(profile) == [
        "Cloud Support Engineer Hyderabad",
        "Cloud Support Engineer Remote",
        "Associate Cloud Engineer Hyderabad",
    ]


def test_deduplicates_duplicate_locations_and_keywords():
    profile = {
        "target_roles": {
            "high_priority": [],
            "medium_priority": [],
        },
        "job_discovery": {
            "locations": ["Hyderabad", "Hyderabad"],
            "search_keywords": ["AWS", "aws"],
            "max_queries": 10,
        },
    }

    assert build_search_queries(profile) == ["AWS Hyderabad"]
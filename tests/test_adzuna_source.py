from unittest.mock import Mock, patch
import pytest
import requests
from src.sources.adzuna_job_source import AdzunaJobSource, JobSearchResult

def make_source():
    source = object.__new__(AdzunaJobSource)
    source.locations = ["Hyderabad"]
    source.results_per_search = 10
    source.max_retries = 3
    source.retry_delay = 2
    source.request_interval = 0
    source._last_request_at = None
    source.app_id = "test-id"
    source.app_key = "test-key"
    return source

def make_response(status_code=200, payload=None, headers=None):
    response = Mock()
    response.status_code = status_code
    response.headers = headers or {}
    response.json.return_value = {"results": []} if payload is None else payload
    if status_code >= 400:
        response.raise_for_status.side_effect = requests.HTTPError(
            f"HTTP {status_code}"
        )
    return response

@patch("src.sources.adzuna_job_source.requests.get")
def test_successful_search_returns_structured_jobs(mock_get):
    source = make_source()
    mock_get.return_value = make_response()

    with patch.object(source, "_normalize_jobs", return_value=["job"]):
        result = source.search("DevOps Engineer Hyderabad")

    assert isinstance(result, JobSearchResult)
    assert result.success is True
    assert result.jobs == ["job"]
    assert result.error is None
    assert result.query == "DevOps Engineer Hyderabad"
    assert mock_get.call_count == 1

@patch("src.sources.adzuna_job_source.requests.get")
def test_successful_empty_search_is_not_a_failure(mock_get):
    source = make_source()
    mock_get.return_value = make_response(payload={"results": []})

    result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert result.jobs == []
    assert result.error is None

@patch("src.sources.adzuna_job_source.time.sleep")
@patch("src.sources.adzuna_job_source.requests.get")
def test_retries_http_429(mock_get, mock_sleep):
    source = make_source()
    mock_get.side_effect = [
        make_response(429, headers={"Retry-After": "3"}),
        make_response(200),
    ]

    result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert result.jobs == []
    assert mock_get.call_count == 2
    mock_sleep.assert_called_once_with(3.0)

@patch("src.sources.adzuna_job_source.time.sleep")
@patch("src.sources.adzuna_job_source.requests.get")
def test_retries_http_503(mock_get, mock_sleep):
    source = make_source()
    mock_get.side_effect = [make_response(503), make_response(200)]

    result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert mock_get.call_count == 2
    mock_sleep.assert_called_once_with(2)

@patch("src.sources.adzuna_job_source.time.sleep")
@patch("src.sources.adzuna_job_source.requests.get")
def test_does_not_retry_http_401_and_reports_failure(mock_get, mock_sleep):
    source = make_source()
    mock_get.return_value = make_response(401)

    result = source.search("DevOps Engineer Hyderabad")

    assert result.success is False
    assert result.jobs == []
    assert "HTTP request rejected" in result.error
    assert mock_get.call_count == 1
    mock_sleep.assert_not_called()

@patch("src.sources.adzuna_job_source.requests.get")
def test_invalid_json_reports_failure(mock_get):
    source = make_source()
    response = make_response()
    response.json.side_effect = ValueError("Invalid JSON")
    mock_get.return_value = response

    result = source.search("DevOps Engineer Hyderabad")
    assert result.success is False
    assert "Invalid JSON" in result.error

@patch("src.sources.adzuna_job_source.requests.get")
def test_invalid_response_structure_reports_failure(mock_get):
    source = make_source()
    mock_get.return_value = make_response(payload={"unexpected": []})

    result = source.search("DevOps Engineer Hyderabad")
    assert result.success is False
    assert "results list" in result.error

@patch("src.sources.adzuna_job_source.time.sleep")
@patch("src.sources.adzuna_job_source.requests.get")
def test_retries_network_failure_then_succeeds(mock_get, mock_sleep):
    source = make_source()
    mock_get.side_effect = [
        requests.Timeout("Connection timed out"),
        make_response(200),
    ]
    result = source.search("DevOps Engineer Hyderabad")
    assert result.success is True
    assert mock_get.call_count == 2
    mock_sleep.assert_called_once_with(2)

@patch("src.sources.adzuna_job_source.time.sleep")
@patch("src.sources.adzuna_job_source.requests.get")
def test_exhausted_network_retries_report_failure(mock_get, mock_sleep):
    source = make_source()
    mock_get.side_effect = requests.Timeout("Connection timed out")
    result = source.search("DevOps Engineer Hyderabad")
    assert result.success is False
    assert "after 3 attempts" in result.error
    assert mock_get.call_count == 3
    assert mock_sleep.call_count == 2

def test_search_sends_date_sorting_and_posting_age_parameters():
    source = make_source()
    source.max_posting_age_days = 7
    mock_response = make_response(
        payload={
            "results": [
                {
                    "title": "DevOps Engineer",
                    "company": {"display_name": "Example Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "created": "2026-12-15T10:00:00Z",
                    "description": "AWS and Linux",
                    "redirect_url": "https://example.com/job/1",
                }
            ]
        }
    )

    with patch(
        "src.sources.adzuna_job_source.requests.get",
        return_value=mock_response,
    ) as mock_get:
        result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert len(result.jobs) == 1

    request_args = mock_get.call_args
    params = request_args.kwargs["params"]

    assert params["sort_by"] == "date"
    assert params["max_days_old"] == 7
    assert params["results_per_page"] == 10


def test_search_requests_second_page_when_first_page_is_full():
    source = make_source()
    source.pages_per_search = 2

    full_page = make_response(
        payload={
            "results": [
                {
                    "title": f"DevOps Engineer {index}",
                    "company": {"display_name": "Example Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "description": "AWS, Linux and Kubernetes experience required.",
                    "created": "2026-12-15T10:00:00Z",
                }
                for index in range(10)
            ]
        }
    )

    second_page = make_response(
        payload={
            "results": [
                {
                    "title": "Cloud Engineer",
                    "company": {"display_name": "Cloud Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "description": "AWS, Linux and Kubernetes experience required.",
                    "created": "2026-12-15T10:00:00Z",
                }
            ]
        }
    )

    with patch(
        "src.sources.adzuna_job_source.requests.get",
        side_effect=[full_page, second_page],
    ) as mock_get:
        result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert len(result.jobs) == 11
    assert mock_get.call_count == 2

    first_url = mock_get.call_args_list[0].args[0]
    second_url = mock_get.call_args_list[1].args[0]

    assert first_url.endswith("/search/1")
    assert second_url.endswith("/search/2")


def test_search_stops_pagination_when_page_is_not_full():
    source = make_source()
    source.pages_per_search = 3

    short_page = make_response(
        payload={
            "results": [
                {
                    "title": "DevOps Engineer",
                    "company": {"display_name": "Example Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "description": "AWS, Linux and Kubernetes experience required.",
                }
            ]
        }
    )

    with patch(
        "src.sources.adzuna_job_source.requests.get",
        return_value=short_page,
    ) as mock_get:
        result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert len(result.jobs) == 1
    assert mock_get.call_count == 1


def test_search_fails_if_second_page_fails():
    source = make_source()
    source.pages_per_search = 2

    full_page = make_response(
        payload={
            "results": [
                {
                    "title": f"DevOps Engineer {index}",
                    "company": {"display_name": "Example Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "description": "AWS, Linux and Kubernetes experience required.",
                }
                for index in range(10)
            ]
        }
    )

    failed_page = make_response(401)

    with patch(
        "src.sources.adzuna_job_source.requests.get",
        side_effect=[full_page, failed_page],
    ) as mock_get:
        result = source.search("DevOps Engineer Hyderabad")

    assert result.success is False
    assert result.jobs == []
    assert "HTTP request rejected" in result.error
    assert mock_get.call_count == 2
def test_search_paginates_using_raw_result_count():
    source = make_source()
    source.pages_per_search = 2

    valid_results = [
        {
            "title": f"DevOps Engineer {index}",
            "company": {"display_name": "Example Tech"},
            "location": {"display_name": "Hyderabad"},
            "description": "AWS and Kubernetes experience required.",
            "created": "2026-12-15T10:00:00Z",
        }
        for index in range(9)
    ]

    # Adzuna returned 10 records, but one cannot be normalized.
    first_page = make_response(
        payload={"results": valid_results + [None]}
    )

    second_page = make_response(
        payload={
            "results": [
                {
                    "title": "Cloud Engineer",
                    "company": {"display_name": "Cloud Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "description": "Cloud infrastructure experience required.",
                    "created": "2026-12-15T10:00:00Z",
                }
            ]
        }
    )

    with patch(
        "src.sources.adzuna_job_source.requests.get",
        side_effect=[first_page, second_page],
    ) as mock_get:
        result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert len(result.jobs) == 10
    assert mock_get.call_count == 2
def test_search_stops_pagination_when_first_page_is_empty():
    source = make_source()
    source.pages_per_search = 3

    empty_page = make_response(payload={"results": []})

    with patch(
        "src.sources.adzuna_job_source.requests.get",
        return_value=empty_page,
    ) as mock_get:
        result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert result.jobs == []
    assert result.raw_result_count == 0
    assert mock_get.call_count == 1
@patch("src.sources.adzuna_job_source.time.sleep")
def test_search_retries_second_page_and_returns_combined_results(mock_sleep):
    source = make_source()
    source.pages_per_search = 2

    full_page = make_response(
        payload={
            "results": [
                {
                    "title": f"DevOps Engineer {index}",
                    "company": {"display_name": "Example Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "description": "AWS and Linux experience required.",
                }
                for index in range(10)
            ]
        }
    )

    second_page = make_response(
        payload={
            "results": [
                {
                    "title": "Cloud Engineer",
                    "company": {"display_name": "Cloud Tech"},
                    "location": {"display_name": "Hyderabad"},
                    "description": "AWS and Kubernetes experience required.",
                }
            ]
        }
    )

    with patch(
        "src.sources.adzuna_job_source.requests.get",
        side_effect=[
            full_page,
            make_response(503),
            second_page,
        ],
    ) as mock_get:
        result = source.search("DevOps Engineer Hyderabad")

    assert result.success is True
    assert len(result.jobs) == 11
    assert result.raw_result_count == 11
    assert mock_get.call_count == 3

    requested_urls = [
        call.args[0] for call in mock_get.call_args_list
    ]

    assert requested_urls[0].endswith("/search/1")
    assert requested_urls[1].endswith("/search/2")
    assert requested_urls[2].endswith("/search/2")

    mock_sleep.assert_called_once_with(2)



def test_normalization_keeps_listing_without_description():
    source = make_source()

    jobs = source._normalize_jobs([
        {
            "title": "DevOps Engineer",
            "company": {"display_name": "Example Tech"},
            "location": {"display_name": "Hyderabad"},
            "description": None,
        }
    ])

    assert len(jobs) == 1
    assert jobs[0].description == ""
    assert jobs[0].data_quality_status == "INCOMPLETE"


@pytest.mark.parametrize(
    "record",
    [
        {
            "title": "",
            "company": {"display_name": "Example Tech"},
        },
        {
            "title": "DevOps Engineer",
            "company": {"display_name": ""},
        },
        {
            "title": "   ",
            "company": {"display_name": "Example Tech"},
        },
        {
            "title": "DevOps Engineer",
            "company": {},
        },
    ],
)
def test_normalization_skips_records_without_valid_identity(record):
    source = make_source()

    assert source._normalize_jobs([record]) == []


def test_normalization_skips_malformed_record_and_continues():
    source = make_source()

    jobs = source._normalize_jobs([
        None,
        {
            "title": "DevOps Engineer",
            "company": {},
        },
        {
            "title": "Cloud Engineer",
            "company": {"display_name": "Cloud Tech"},
            "description": "AWS and Linux experience required.",
        },
    ])

    assert len(jobs) == 1
    assert jobs[0].title == "Cloud Engineer"
    assert jobs[0].company == "Cloud Tech"


def test_normalization_defaults_missing_location():
    source = make_source()

    jobs = source._normalize_jobs([
        {
            "title": "DevOps Engineer",
            "company": {"display_name": "Example Tech"},
        }
    ])

    assert len(jobs) == 1
    assert jobs[0].location == "Not specified"


def test_normalization_skips_non_string_description():
    source = make_source()

    jobs = source._normalize_jobs([
        {
            "title": "DevOps Engineer",
            "company": {"display_name": "Example Tech"},
            "description": 123,
        }
    ])

    assert jobs == []


def test_normalization_keeps_listing_without_description():
    source = make_source()

    jobs = source._normalize_jobs([
        {
            "title": "DevOps Engineer",
            "company": {"display_name": "Example Tech"},
            "location": {"display_name": "Hyderabad"},
            "description": None,
        }
    ])

    assert len(jobs) == 1
    assert jobs[0].description == ""
    assert jobs[0].data_quality_status == "INCOMPLETE"


@pytest.mark.parametrize(
    "record",
    [
        {"title": "", "company": {"display_name": "Example Tech"}},
        {"title": "DevOps Engineer", "company": {"display_name": ""}},
        {"title": "   ", "company": {"display_name": "Example Tech"}},
        {"title": "DevOps Engineer", "company": {}},
    ],
)
def test_normalization_skips_records_without_valid_identity(record):
    source = make_source()
    assert source._normalize_jobs([record]) == []


def test_normalization_skips_malformed_record_and_continues():
    source = make_source()

    jobs = source._normalize_jobs([
        None,
        {"title": "DevOps Engineer", "company": {}},
        {
            "title": "Cloud Engineer",
            "company": {"display_name": "Cloud Tech"},
            "description": "AWS and Linux experience required.",
        },
    ])

    assert len(jobs) == 1
    assert jobs[0].title == "Cloud Engineer"
    assert jobs[0].company == "Cloud Tech"


def test_normalization_defaults_missing_location():
    source = make_source()

    jobs = source._normalize_jobs([
        {
            "title": "DevOps Engineer",
            "company": {"display_name": "Example Tech"},
        }
    ])

    assert len(jobs) == 1
    assert jobs[0].location == "Not specified"


def test_normalization_skips_non_string_description():
    source = make_source()

    jobs = source._normalize_jobs([
        {
            "title": "DevOps Engineer",
            "company": {"display_name": "Example Tech"},
            "description": 123,
        }
    ])

    assert jobs == []

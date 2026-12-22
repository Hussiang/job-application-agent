# Job Application Agent

An automated Python-based job discovery, ranking and application tracking system for Cloud, DevOps, Linux, Platform and Application Support opportunities.

The system discovers jobs through the Adzuna API, evaluates them against a configurable candidate profile, filters outdated postings, detects duplicates, ranks opportunities using evidence-based scoring, sends Telegram notifications and tracks application progress.

---

## 1. Project Overview

The Job Application Agent automates repetitive parts of a technical job search.

The system is designed to:

- Discover jobs through the Adzuna API.
- Search across multiple target roles and locations.
- Generate prioritized search queries with configurable limits.
- Filter irrelevant opportunities using candidate profile rules.
- Detect duplicate job listings.
- Filter postings using configurable maximum posting age.
- Track when jobs were first and last seen.
- Protect valid stored job information from malformed source data.
- Rank jobs using configurable scoring rules and skill evidence.
- Send qualifying job alerts through Telegram.
- Generate daily Telegram job digests.
- Track applications and interview progress.
- Search and filter stored opportunities.
- Run automated tests using pytest.
- Execute scheduled discovery through GitHub Actions.

The project is designed as a personal automation and learning project, with an emphasis on reliable discovery, transparent ranking and maintainable Python code.

---

## 2. Main Architecture

```text

                         +------------------+
                         |    Adzuna API    |
                         +--------+---------+
                                  |
                                  v
                     +------------------------+
                     |    Job Discovery       |
                     |       Service          |
                     +-----------+------------+
                                 |
                                 v
                     +------------------------+
                     | Relevance + Freshness  |
                     |       Filtering        |
                     +-----------+------------+
                                 |
                                 v
                     +------------------------+
                     | Duplicate Detection    |
                     | + Job Lifecycle        |
                     +-----------+------------+
                                 |
                                 v
                     +------------------------+
                     |   Persist jobs.json    |
                     +-----------+------------+
                                 |
                                 v
                     +------------------------+
                     |      Job Ranker        |
                     +-----------+------------+
                                 |
                    +------------+------------+
                    |                         |
                    v                         v
             +-------------+          +----------------+
             | Job Results |          | Telegram Alerts|
             +-------------+          +----------------+
                    |
                    v
             +----------------------+
             | Application Tracker  |
             +----------------------+

                     GitHub Actions
                           |
                           v
                  Scheduled Discovery
```

---

## 3. Key Features

### 3.1 Live Job Discovery

The system uses the Adzuna API to discover opportunities based on configurable target roles, locations and search keywords.

**Configured locations**

- Hyderabad
- Bengaluru
- Remote

**High-priority target roles**

- Associate Cloud Engineer
- Cloud Operations Engineer
- Cloud Support Engineer
- Associate DevOps Engineer
- Junior DevOps Engineer
- Application Support Engineer

**Medium-priority target roles**

- DevOps Engineer
- Cloud Engineer
- Linux Support Engineer
- Linux Engineer
- Associate Site Reliability Engineer
- Systems Engineer
- Junior Platform Engineer

The query builder generates individual role/location and keyword/location combinations from `config/profile.yaml`.

Discovery settings include:

- `results_per_search`
- `pages_per_search`
- `max_posting_age_days`
- `max_queries`
- `locations`
- `search_keywords`

Search queries are deduplicated case-insensitively, and high-priority roles are considered before medium-priority roles.

Keyword searches rotate across configured locations to improve coverage within the query budget.

### 3.2 Adzuna Pagination and Retry Handling

The Adzuna integration supports configurable pagination.

The source:

- Requests job results sorted by posting date.
- Applies the configured maximum posting age.
- Requests additional pages when the previous page is full.
- Stops pagination when a page contains fewer results than the configured page size.
- Tracks raw result counts independently of successfully normalized job records.
- Retries temporary HTTP failures, including HTTP 429 and 5xx responses.
- Uses `Retry-After` when a valid numeric value is supplied.
- Handles request exceptions and invalid API responses.

**Partial-result protection**

If a later page fails, the search returns a failed result instead of silently treating earlier pages as a complete successful search.

This prevents incomplete search results from being persisted as a successful discovery run.

### 3.3 Relevance Filtering

Jobs are filtered before ranking.

The relevance filter evaluates job titles against required and excluded keywords.

Typical excluded seniority signals include:

- Senior
- Sr
- Lead
- Principal
- Architect
- Manager
- Director
- AVP
- Vice President
- VP
- Head
- Staff

Additional title exclusions include:

- Data Platform
- AI Platform
- Java Platform
- RPA
- UiPath
- Banking
- Salesforce
- QA
- Testing
- Golang

These rules are configurable in `config/profile.yaml`.

### 3.4 Evidence-Based Job Ranking

Jobs are scored against the candidate profile and scoring configuration.

The ranking engine distinguishes between possessing a skill, having project exposure and having professional experience with that skill.

This prevents every technology listed in the candidate profile from receiving the same scoring weight.

**Professional evidence**

- AWS operational activities
- EC2
- IAM
- CloudWatch
- SQL
- JavaScript
- Microsoft Excel
- Amazon QuickSight
- Tampermonkey
- Browser automation

**Personal project evidence**

- Python
- Git
- GitHub Actions
- Pytest
- YAML
- JSON
- Docker

**Guided or collaborative project exposure**

- Amazon EKS
- Amazon ECR
- Kubernetes
- Linux
- Ubuntu
- Amazon Linux
- Terraform
- VPC
- S3
- Bash

The ranking engine uses configurable evidence multipliers:

| Evidence category | Multiplier |
|---|---:|
| Professional | 1.00 |
| Personal project | 0.65 |
| Collaborative exposure | 0.40 |

The candidate profile also contains a broader searchable skills vocabulary. A skill being searchable does not automatically mean it receives professional evidence credit.

**Experience matching**

Production-oriented experience keywords represent documented activities such as:

- Production Operations
- Production Support
- Incident Investigation
- Operational Troubleshooting
- Workflow Automation
- Process Improvement
- SQL Data Analysis
- Data Validation
- Log Investigation
- AWS Operational Support
- Application Troubleshooting
- Ticket Management
- Operational Reporting
- Cross-functional Coordination
- Root Cause Investigation

**Alias-based matching**

The scoring configuration supports configurable aliases for job titles and responsibilities.

Examples include:

- Incident management -> Incident Investigation
- Root cause analysis -> Root Cause Investigation
- Troubleshooting -> Operational Troubleshooting
- Automation -> Workflow Automation

Duplicate responsibility matches are prevented from artificially increasing scores.

**Certification handling**

Expired certifications are retained in certification history and are not counted as active credentials during ranking.

### 3.5 Recommendations

Jobs are classified into recommendation categories based on their overall score and eligibility.

- STRONG APPLY
- APPLY
- CONSIDER
- SKIP

The scoring configuration is maintained separately in:

```text
config/scoring.yaml
```

The scoring engine evaluates relevant dimensions such as:

- Role match
- Skill match
- Evidence strength
- Experience match
- Certification match
- Responsibility match
- Configured bonus and penalty rules

Eligibility checks can exclude opportunities that do not meet configured seniority or experience requirements.

### 3.6 Duplicate Detection

The system prevents repeated storage of the same job across overlapping searches.

Duplicate detection uses:

1. Normalized job URL when available.
2. Normalized job title and company combination.

This is important because multiple role and location queries can return the same listing.

When a duplicate is found, the system evaluates whether the existing record needs updating.

Meaningful changes can include:

- Job title
- Company
- Location
- Skills
- Responsibilities
- Experience requirements
- Certification requirements

The system avoids unnecessary updates and repeated notifications for unchanged opportunities.

### 3.7 Job Freshness and Lifecycle

The system uses posting dates and discovery timestamps to manage job freshness.

Each job can track:

- `posted_date`
- `first_seen`
- `last_seen`
- `active`

**Posting-age filtering**

The maximum accepted posting age is configured through:

```yaml
job_discovery:
  max_posting_age_days: 7
```

Known-old postings are rejected.

Missing or malformed posting dates are retained because their age cannot be established reliably.

**Existing job protection**

When an incoming duplicate has an invalid posting date, the system does not overwrite a valid stored posting date with invalid information.

When comparing duplicate postings, the discovery service prefers a valid incoming posting date and falls back to the existing stored date when necessary.

**Discovery lifecycle**

When a job is discovered for the first time:

```text
active = true
first_seen = current time
last_seen = current time
```

When an existing job is discovered again:

```text
last_seen = current time
```

The system also supports reactivating an inactive job when it appears again.

The `stale_after_days` setting controls automatic stale-job deactivation.

After all configured discovery queries complete successfully, the service
checks stored jobs against their `last_seen` timestamps. Jobs not observed
within the configured stale period are marked inactive.

Stale-job changes are persisted only after successful discovery completion.
If a query fails or persistence fails, the original stored job records
remain unchanged.

An inactive job can be reactivated when it appears again in a valid,
eligible discovery result.

Job records are retained rather than deleted simply because they are no longer returned by a search.
Stale status indicates that a listing has not been observed by the
configured discovery searches within the threshold. It does not confirm
that the employer has closed the vacancy.

### 3.8 Meaningful Change Detection

Not every source-side change is treated as a meaningful change.

Meaningful fields include:

- Title
- Company
- Location
- Skills
- Responsibilities
- Experience requirement
- Certification requirement

Changes such as redirect URL modifications should not automatically trigger another notification.

The discovery service tracks the following discovery outcomes separately:

```text
new jobs
changed jobs
unchanged duplicates
failed queries
expired postings
```

This makes discovery results easier to process and monitor.

### 3.9 Telegram Notifications

The system integrates with the Telegram Bot API.

Notification configuration is stored in `config/profile.yaml`.

Example:

```yaml
job_discovery:
  notifications:
    telegram:
      enabled: true
      minimum_score: 45
      recommendations:
        - STRONG APPLY
        - APPLY
        - CONSIDER
```

The notification layer uses:

- `TelegramNotifier`
- `JobNotificationService`
- `notification_hash`
- `telegram_notified`

The configuration reader supports nested Telegram configuration and a legacy configuration fallback.

Notification settings control:

- Whether Telegram notifications are enabled.
- The minimum qualifying score.
- Which recommendation categories are eligible for notification.

### 3.10 Notification Fingerprinting

A notification fingerprint is generated from meaningful job information and recommendation/score data.

The fingerprint is stored as:

```text
notification_hash
```

Together with:

```text
telegram_notified
```

This helps prevent unchanged opportunities from being repeatedly sent to Telegram.

### 3.11 Daily Job Digest

The system generates a daily Telegram digest containing:

- Number of qualifying jobs
- Recommendation counts
- Top opportunities
- Application status counts

The digest implementation is located in:

```text
src/notifications/daily_digest_service.py
```

### 3.12 Application Tracking

Application data is stored separately from discovered job data.

Application information includes:

- Job ID
- Title
- Company
- Application status
- Applied date
- Interview date
- Follow-up date
- Notes
- Resume version
- Application URL
- Last updated timestamp

Application statuses include:

- APPLIED
- INTERVIEW
- OFFER
- REJECTED
- WITHDRAWN

### 3.13 Application Dashboard

The dashboard reports:

- Total applications
- Applied count
- Interview count
- Offer count
- Rejected count
- Withdrawn count
- Response rate
- Interview rate
- Offer rate

It also displays application details, interview dates, follow-up dates and notes.

### 3.14 Search and Filtering

The CLI supports:

- Keyword search
- Status filtering
- Active-job filtering
- Minimum-score filtering
- Recommendation filtering

Keyword search can cover:

- Job title
- Company
- Location
- Description
- Skills

Example search terms:

```text
DevOps
Cloud
Linux
AWS
Kubernetes
Hyderabad
Docker
Terraform
```

---

## 4. Application Lifecycle

The application lifecycle is intentionally separated from the job discovery lifecycle.

Typical application progression:

```text
APPLIED
   |
   v
INTERVIEW
   |
   v
OFFER
```

Alternate outcomes include:

```text
REJECTED
WITHDRAWN
```

Job discovery state and application state are independent.

For example:

```text
Job:
active = true

Application:
status = INTERVIEW
```

A job can therefore remain active in discovery while an application for it is already in the interview stage.

---

## 5. Repository Structure

```text
job-application-agent/
|
+-- .github/
|   +-- workflows/
|       +-- test.yml
|       +-- job-discovery.yml
|
+-- config/
|   +-- profile.yaml
|   +-- scoring.yaml
|
+-- data/
|   +-- applications.json
|   +-- jobs.json
|
+-- docs/
|   +-- ARCHITECTURE.md
|   +-- SETUP.md
|   +-- JOB-LIFECYCLE.md
|   +-- OPERATIONS.md
|
+-- src/
|   +-- application_package/
|   +-- applications/
|   +-- core/
|   +-- discovery/
|   +-- intake/
|   +-- jobs/
|   +-- notifications/
|   +-- sources/
|
+-- tests/
|   +-- test_daily_digest.py
|   +-- test_job_filters.py
|   +-- test_job_notifications.py
|   +-- test_job_repository.py
|   +-- test_job_discovery_service.py
|   +-- test_adzuna_source.py
|   +-- test_job_ranker.py
|   +-- test_search_query_builder.py
|   +-- test_run_discovery.py
|
+-- Dockerfile
+-- docker-compose.yml
+-- main.py
+-- run_discovery.py
+-- requirements.txt
+-- README.md
```

---

## 6. Technology Stack

### Programming

- Python 3.14

### Libraries

- requests
- python-dotenv
- PyYAML
- pytest

### APIs and Services

- Adzuna API
- Telegram Bot API
- GitHub Actions

### Development and DevOps Technologies

- Git
- GitHub
- Docker
- Docker Compose
- Linux
- Windows Subsystem for Linux (WSL)
- GitHub Actions CI

---

## 7. Configuration

### Candidate Profile

Configuration file:

```text
config/profile.yaml
```

Controls:

- Candidate details
- Professional focus
- Target roles and role priorities
- Skills and evidence categories
- Experience preferences
- Exclusion rules
- Job locations
- Search keywords
- Discovery settings
- Posting-age filtering
- Pagination
- Telegram notification configuration

### Scoring

Configuration file:

```text
config/scoring.yaml
```

Controls:

- Role matching
- Skill matching
- Evidence multipliers
- Experience scoring
- Certification scoring
- Responsibility scoring
- Title aliases
- Responsibility aliases
- Recommendation thresholds

Separating profile data from scoring rules makes it possible to adjust candidate matching without modifying the core ranking implementation.

---

## 8. Local Setup

### Prerequisites

Recommended:

- Python 3.14
- Git
- VS Code
- WSL/Linux environment

Optional:

- Docker
- Docker Compose

### Clone the Repository

```bash
git clone https://github.com/Hussiang/job-application-agent.git
cd job-application-agent
```

### Create a Virtual Environment

```bash
python3 -m venv .venv
```

### Activate the Virtual Environment

Linux / WSL:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Verify Python

Linux / WSL:

```bash
which python3
python3 --version
```

Windows PowerShell:

```powershell
python --version
```

### Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install pytest
```

---

## 9. Environment Variables

Create a local `.env` file in the project root.

Example:

```text
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_APP_KEY=your_adzuna_app_key
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
```

Never commit `.env`.

The `.env` file should remain excluded through `.gitignore`.

---

## 10. Telegram Setup

1. Open Telegram.
2. Open BotFather.
3. Create a bot.
4. Copy the generated bot token.
5. Add the token to `.env`.
6. Send a message to the bot.
7. Retrieve the chat ID.
8. Add the chat ID to `.env`.

Example:

```text
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
```

---

## 11. Adzuna Setup

Create an Adzuna developer account and obtain:

```text
ADZUNA_APP_ID
ADZUNA_APP_KEY
```

Place both values in `.env`.

The application reads these credentials when initializing the Adzuna source.

---

## 12. Run the Interactive Application

```bash
python main.py
```

Main menu:

```text
1. Add and analyze a new job
2. Rank all jobs
3. Manage applications
4. Update application status
5. View application dashboard
6. Search and filter jobs
7. Discover live jobs
8. Exit
```

---

## 13. Run Automated Discovery

The non-interactive discovery runner is:

```bash
python run_discovery.py
```

It is intended for automated execution.

The runner:

1. Loads the candidate profile and scoring configuration.
2. Loads existing job records.
3. Builds prioritized search queries.
4. Initializes the Adzuna source.
5. Executes discovery.
6. Applies relevance and freshness checks.
7. Handles duplicates and meaningful changes.
8. Persists successful discovery results.
9. Ranks discovered opportunities.
10. Sends qualifying notifications when enabled.
11. Generates the daily digest.

### Dry Run

Use:

```bash
python run_discovery.py --dry-run
```

Dry-run mode:

- Performs discovery without persisting job changes.
- Works on an isolated copy of stored job records.
- Suppresses Telegram notifications.
- Allows discovery behavior to be tested without changing the stored database.

### Optional Discovery Arguments

```bash
# Limit discovery to the first five generated queries
python run_discovery.py --limit 5

# Run discovery without Telegram notifications or the daily digest
python run_discovery.py --no-telegram

# Combine both options
python run_discovery.py --limit 5 --no-telegram

---

## 14. Run Tests

Run the complete test suite:

```bash
python -m pytest -q
```

For detailed test output:

```bash
python -m pytest tests -v
```

The automated test suite covers:

- Job filtering
- Search query generation
- Query prioritization and limits
- Duplicate detection
- Job freshness validation
- Malformed posting-date handling
- Existing job protection
- Job discovery persistence behavior
- Adzuna pagination
- Adzuna retry handling
- Partial-page failure handling
- Skill evidence classification
- Ranking and eligibility
- Responsibility aliases
- Telegram configuration
- Notification behavior
- Duplicate notification prevention
- Dry-run behavior

---

## 15. Continuous Integration

The repository contains a Python test workflow:

```text
.github/workflows/test.yml
```

The workflow:

1. Checks out the repository.
2. Installs the configured Python version.
3. Installs dependencies.
4. Runs pytest.
5. Builds the Docker image.
6. Validates Docker Compose configuration.

The workflow is configured to run on:

- Pushes to `main`
- Pull requests targeting `main`

---

## 16. Automated Job Discovery

The repository also contains:

```text
.github/workflows/job-discovery.yml
```

The scheduled discovery workflow is designed to:

1. Check out the repository.
2. Configure Python.
3. Install dependencies.
4. Load API credentials from GitHub repository secrets.
5. Run `run_discovery.py`.
6. Update the persistent job database.
7. Commit database changes when configured and required.

The workflow supports:

- Manual execution
- Scheduled execution

---

## 17. Required GitHub Secrets

Create these repository secrets:

```text
ADZUNA_APP_ID
ADZUNA_APP_KEY
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
```

GitHub navigation:

```text
Repository
    -> Settings
    -> Secrets and variables
    -> Actions
    -> New repository secret
```

Never hardcode credentials in source code or workflow files.

---

## 18. Local Development vs GitHub Actions

**Local WSL / Windows environment**

Used for:

- Coding
- Unit tests
- Syntax checks
- Git operations
- Local application testing
- Dry-run discovery

**GitHub Actions**

Used for:

- Scheduled discovery
- External API access
- Secret injection
- Telegram delivery
- Automated testing
- Persistent job database updates when configured

This separation is useful when corporate network restrictions prevent direct outbound API connections from the development machine.

---

## 19. Docker

The repository includes:

```text
Dockerfile
docker-compose.yml
.dockerignore
```

The Docker image is based on:

```dockerfile
FROM python:3.14-slim
```

Docker is validated through GitHub Actions.

Local Docker execution is optional for development.

Docker packages the application and its Python dependencies into a
container image. Runtime credentials must be supplied separately
through the environment.

---

## 20. Error Handling

The Adzuna source includes retry behavior for temporary API failures.

Examples include:

- HTTP 429 rate limiting
- HTTP 500-series server errors
- Request exceptions
- Invalid JSON responses
- Unexpected API response structures

If pagination fails after an earlier page succeeds, the affected query
is reported as failed rather than being treated as a complete result.

A failure for one query should not terminate the entire discovery process.

The discovery service also protects existing job data from incomplete discovery and unsuccessful persistence operations.

---

## 21. Troubleshooting

### Adzuna HTTP 503

Example:

```text
503 Service Temporarily Unavailable
```

This is treated as a temporary upstream error.

The source retries the request and reports a failed query if the retry attempts are exhausted.

### Local Network Timeout

Test connectivity:

```bash
curl -I --max-time 10 https://api.adzuna.com
```

Test Telegram:

```bash
curl -I --max-time 10 https://api.telegram.org
```

If these requests fail from WSL because of corporate network restrictions, use the GitHub Actions workflow for external API execution.

### Telegram 404

Verify:

```text
TELEGRAM_BOT_TOKEN
```

A malformed Telegram bot token can result in a `404 Not Found` response.

### Telegram Updates Empty

If Telegram `getUpdates` returns:

```json
{"ok": true, "result": []}
```

Send a message to the bot first and then call `getUpdates` again.

### No Jobs Returned

Check:

- Adzuna credentials
- Search keywords
- Target role configuration
- Configured locations
- Maximum posting age
- Query limits
- API rate limits
- Search failure messages

A posting-age filter can legitimately reject older opportunities.

A completed search with zero eligible results is different from a failed
search. Check discovery completion and query failure messages before
concluding that the API returned no opportunities.

---

## 22. Data Files

Job database:

```text
data/jobs.json
```

Application database:

```text
data/applications.json
```

The project currently uses JSON persistence to keep the application simple and portable.

Job discovery records and application records are maintained separately.

---

## 23. Engineering Decisions

### Why JSON?

JSON provides:

- Simple persistence
- Human-readable data
- No database server dependency
- Easy local development
- Straightforward integration with Python

A relational database could be introduced later by adapting the persistence
layer while retaining the higher-level discovery and ranking responsibilities.

### Why Separate Job and Application State?

A discovered job and an application are different concepts.

A job can be:

```text
active = true
```

while its associated application is:

```text
INTERVIEW
```

Keeping these states separate prevents lifecycle conflicts.

### Why Track Posting Dates?

Posting dates allow the discovery service to reject known-old opportunities.

Stored posting dates also protect existing records when an API response contains missing or malformed date information.

### Why Track first_seen and last_seen?

These timestamps help distinguish:

- Newly discovered jobs
- Previously discovered jobs
- Recurring opportunities
- Jobs that have appeared again after being inactive

### Why Use Evidence Multipliers?

A candidate may have experience with a technology in different contexts.

Professional experience, personal projects and collaborative exposure should not automatically receive identical ranking credit.

Evidence multipliers make the scoring model more transparent and reduce unsupported professional-experience claims.

### Why Use a Notification Hash?

External job sources can change redirect URLs or other non-critical fields.

A meaningful-content fingerprint reduces duplicate Telegram notifications.

### Why GitHub Actions?

Scheduled discovery requires:

- External network access
- API credentials
- Telegram credentials
- A repeatable execution environment

GitHub Actions provides a controlled execution environment with repository secrets and scheduled workflows.

---

## 24. Security Considerations

Never commit:

```text
.env
API keys
Telegram bot tokens
Private credentials
```

Credentials should be provided through:

- Local `.env` for development
- GitHub repository secrets for automated execution

The repository should never contain real API credentials or Telegram tokens.

Never print credentials or expose them in logs, screenshots, issue reports,
or diagnostic output.

---

## 25. Future Improvements

Potential enhancements include:

- Additional job sources
- LinkedIn integration where permitted
- Additional job-board integrations
- Relational database persistence
- Semantic resume-to-job matching
- AI-assisted job-description analysis
- Automated follow-up reminders
- Email notifications
- Web-based application dashboard
- Richer application analytics
- Improved API rate-limit management
- More detailed monitoring and observability
- Containerized deployment improvements

These are potential future enhancements, not claims about completed functionality.

---

## 26. Project Status

Current implementation includes:

- Live Adzuna job discovery
- Configurable role and location searches
- Prioritized search query generation
- Query deduplication and query limits
- Configurable Adzuna pagination
- Posting-date sorting and freshness filtering
- API retry handling
- Relevance filtering
- Duplicate detection
- Existing job data protection
- Job discovery lifecycle tracking
- Job reactivation support
- Evidence-based job ranking
- Configurable title and responsibility aliases
- Certification-aware ranking with expired certification handling
- Configurable Telegram notifications
- Notification deduplication
- Daily Telegram digest
- Application tracking
- CLI-based application dashboard
- Search and filtering
- Dry-run execution
- Automated tests
- GitHub Actions CI
- Scheduled discovery workflow
- Docker configuration

The project is an evolving personal automation and engineering learning project.

---

## License

This project is intended as a personal automation and learning project.

\ No newline at end of file
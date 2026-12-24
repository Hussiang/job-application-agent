import re
from src.jobs.job import Job


def extract_skills(description, known_skills):
    if not isinstance(description, str):
        return []

    description = description.lower()
    matched_skills = []

    for skill in known_skills or []:
        if not isinstance(skill, str) or not skill.strip():
            continue

        skill = skill.strip()

        pattern = (
            r"(?<![a-zA-Z0-9_])"
            + re.escape(skill.lower())
            + r"(?![a-zA-Z0-9_])"
        )

        if re.search(pattern, description):
            matched_skills.append(skill)

    return matched_skills


def extract_experience_range(description):
    if not isinstance(description, str):
        return None, None

    description = description.lower()

    range_match = re.search(
        r"(?<!\d)(\d+(?:\.\d+)?)\s*"
        r"(?:-|[\u2013\u2014]|to)\s*"
        r"(\d+(?:\.\d+)?)\s+years?\b",
        description,
    )

    if range_match:
        minimum = float(range_match.group(1))
        maximum = float(range_match.group(2))

        if maximum < minimum:
            return None, None

        return minimum, maximum

    single_patterns = [
        r"\btotal\s+experience\s*:\s*(\d+(?:\.\d+)?)\+?\s*years?\b",
        r"\bexperience\s*:\s*(\d+(?:\.\d+)?)\+?\s*years?\b",
        r"(\d+(?:\.\d+)?)\+?\s+years?\s+of\s+experience",
        r"minimum\s+of\s+(\d+(?:\.\d+)?)\s+years?",
        r"at\s+least\s+(\d+(?:\.\d+)?)\s+years?",
        r"(\d+(?:\.\d+)?)\+?\s+years?\s+experience",
    ]

    for pattern in single_patterns:
        match = re.search(pattern, description)

        if match:
            return float(match.group(1)), None

    return None, None


def extract_experience(description):
    minimum, _ = extract_experience_range(description)
    return minimum


def extract_certification_requirement(description):
    if not isinstance(description, str):
        return None

    description = description.lower()

    negative_patterns = [
        r"\bno\s+(?:aws\s+)?certifications?\b",
        r"\bcertifications?\b[^.!?\n]{0,50}"
        r"\b(?:not required|not mandatory|isn't required|"
        r"aren't required|is not required|are not required)\b",
        r"\b(?:not required|not mandatory)\b"
        r"[^.!?\n]{0,50}\bcertifications?\b",
    ]

    if any(re.search(pattern, description) for pattern in negative_patterns):
        preferred = re.search(
            r"\bcertifications?\b[^.!?\n]{0,50}"
            r"\b(?:preferred|nice to have|plus)\b",
            description,
        )

        return "preferred" if preferred else None

    required_patterns = [
        r"\bcertifications?\b[^.!?\n]{0,80}\brequired\b",
        r"\bcertifications?\b[^.!?\n]{0,80}\bmandatory\b",
        r"\baws certified\b[^.!?\n]{0,80}\brequired\b",
    ]

    preferred_patterns = [
        r"\bcertifications?\b[^.!?\n]{0,80}\bpreferred\b",
        r"\bcertifications?\b[^.!?\n]{0,80}\bplus\b",
        r"\bcertifications?\b[^.!?\n]{0,80}\bnice to have\b",
        r"\baws certified\b[^.!?\n]{0,80}\bpreferred\b",
    ]

    if any(re.search(pattern, description) for pattern in required_patterns):
        return "required"

    if any(re.search(pattern, description) for pattern in preferred_patterns):
        return "preferred"

    return None

def extract_responsibilities(description):
    if not isinstance(description, str):
        return []

    description = description.lower()

    known_responsibilities = [
        "ci/cd",
        "deployment",
        "deployments",
        "monitoring",
        "incident management",
        "production support",
        "root cause analysis",
        "troubleshooting",
        "infrastructure as code",
        "automation",
        "cloud infrastructure",
        "kubernetes",
    ]

    matched_responsibilities = []

    for responsibility in known_responsibilities:
        if responsibility in description:
            matched_responsibilities.append(responsibility)

    return matched_responsibilities


def parse_job_description(
    title,
    company,
    description,
    known_skills,
):
    skills = extract_skills(
        description,
        known_skills,
    )

    experience_min_years, experience_max_years = (
        extract_experience_range(description)
    )

    experience_required = experience_min_years

    certification_requirement = (
        extract_certification_requirement(description)
    )

    responsibilities = extract_responsibilities(description)

    return Job(
        job_id=0,
        title=title,
        company=company,
        location="Not specified",
        description=description,
        skills=skills,
        responsibilities=responsibilities,
        experience_required=experience_required,
        experience_min_years=experience_min_years,
        experience_max_years=experience_max_years,
        certification_requirement=certification_requirement,
    )

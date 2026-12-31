
import re
import html
import requests
from job_type_utils import normalize_job_type
from job_skill_extractor import extract_job_skills
BASE_URL = "https://boards-api.greenhouse.io/v1/boards"


def clean_html(text):
    """Convert HTML job descriptions into readable text."""

    if not text:
        return ""

    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def fetch_greenhouse_jobs(
    board_token,
    query=None,
    max_results=100
):
    """
    Fetch published jobs from one Greenhouse company board.

    No API key is required for public GET requests.
    """

    if not board_token:
        raise ValueError("A Greenhouse board token is required.")

    session = requests.Session()

    # 1. Fetch company information

    board_url = f"{BASE_URL}/{board_token}"

    board_response = session.get(
        board_url,
        timeout=20
    )

    board_response.raise_for_status()

    board_data = board_response.json()

    company_name = board_data.get(
        "name",
        board_token
    )

    # 2. Fetch published jobs

    jobs_url = f"{BASE_URL}/{board_token}/jobs"

    response = session.get(
        jobs_url,
        params={"content": "true"},
        timeout=30
    )

    response.raise_for_status()

    raw_jobs = response.json().get("jobs", [])

    normalized_jobs = []

    # 3. Normalize jobs

    for job in raw_jobs:

        title = job.get("title", "")

        description = clean_html(
            job.get("content", "")
        )

        location = (
            job.get("location") or {}
        ).get("name", "Not specified")
        extracted_skills = extract_job_skills(
            title=title,
            description=description
        )
        # Optional keyword filtering

        if query:
            searchable_text = (
                title + " " + description
            ).lower()

            if query.lower() not in searchable_text:
                continue

        normalized_job = {
            "source": "Greenhouse",

            "external_id": str(job["id"]),

            "title": title,

            "company": company_name,

            "location": location,

            "job_type": normalize_job_type(title=title),
            "skills": extracted_skills,
            "description": description,
            "keywords": extracted_skills,

            "application_url": job.get(
                "absolute_url", ""
            ),

            "posted_date": ""
        }

        normalized_jobs.append(normalized_job)

        if len(normalized_jobs) >= max_results:
            break

    print("\nGreenhouse fetching completed.")
    print("Company:", company_name)
    print("Jobs available:", len(raw_jobs))
    print("Jobs matching query:", len(normalized_jobs))

    return normalized_jobs

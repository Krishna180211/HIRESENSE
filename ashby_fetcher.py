
import re
import requests
from job_type_utils import normalize_job_type
from job_skill_extractor import extract_job_skills
from datetime import datetime


API_URL = "https://api.ashbyhq.com/posting-api/job-board"


def clean_html(value):
    if not value:
        return ""

    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def fetch_ashby_jobs(board="openai", query=None, max_results=100):

    url = f"{API_URL}/{board}"

    response = requests.get(
        url,
        params={"includeCompensation": "false"},
        headers={"Accept": "application/json"},
        timeout=30
    )

    response.raise_for_status()

    data = response.json()
    raw_jobs = data.get("jobs", [])

    if not isinstance(raw_jobs, list):
        raise ValueError("Unexpected Ashby API response format.")

    jobs = []

    for item in raw_jobs:

        if not item.get("isListed", True):
            continue

        title = (item.get("title") or "").strip()
        description = (
            item.get("descriptionPlain")
            or item.get("descriptionHtml")
            or ""
        )
        cleaned_description = clean_html(description)

        extracted_skills = extract_job_skills(
            title=title,
            description=cleaned_description
        )
        location = item.get("location") or ""
        department = item.get("department") or ""
        team = item.get("team") or ""

        searchable_text = (
            f"{title} {description} {location} {department} {team}"
        )

        if query and query.lower() not in searchable_text.lower():
            continue

        published_at = item.get("publishedAt")
        posted_date = None

        if published_at:
            try:
                posted_date = datetime.fromisoformat(
                    published_at.replace("Z", "+00:00")
                ).strftime("%Y-%m-%d")
            except (ValueError, TypeError):
                posted_date = None

        job_url = item.get("jobUrl") or ""
        apply_url = item.get("applyUrl") or job_url

        job = {
            "source": "Ashby",
            "external_id": job_url or apply_url,
            "title": title,
            "company": board,
            "location": location,
            "job_type": normalize_job_type(
                title=title,
                employment_type=item.get("employmentType", "")
            ),
            "skills": extracted_skills,
            "description": cleaned_description,
            "keywords": " ".join(
                value for value in [department, team] if value
            ),
            "application_url": apply_url,
            "posted_date": posted_date
        }

        if job["external_id"] and job["title"]:
            jobs.append(job)

        if len(jobs) >= max_results:
            break

    print("Ashby fetching completed.")
    print(f"Company board: {board}")
    print(f"Jobs matching query: {len(jobs)}")

    return jobs

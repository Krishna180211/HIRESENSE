
import re
import requests
from job_type_utils import normalize_job_type
from datetime import datetime, timezone
from job_skill_extractor import extract_job_skills
from html import unescape


API_URL = "https://api.lever.co/v0/postings"


def clean_html(value):
    if not value:
        return ""

    value = re.sub(r"<[^>]+>", " ", value)
    value = unescape(value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def fetch_lever_jobs(site="palantir", query=None, max_results=100):
    if max_results <= 0:
        return []

    url = f"{API_URL}/{site}"

    jobs = []
    skip = 0
    limit = min(100, max_results)

    session = requests.Session()

    while len(jobs) < max_results:

        response = session.get(
            url,
            params={
                "mode": "json",
                "skip": skip,
                "limit": limit
            },
            headers={"Accept": "application/json"},
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        if not isinstance(data, list):
            raise ValueError("Unexpected Lever API response format.")

        if not data:
            break

        for item in data:
            title = (item.get("text") or "").strip()
            categories = item.get("categories") or {}

            description = (
                item.get("descriptionPlain")
                or item.get("openingPlain")
                or item.get("description")
                or ""
            )

            location = categories.get("location") or ""
            cleaned_description = clean_html(description)

            extracted_skills = extract_job_skills(
                title=title,
                description=cleaned_description
            )
            searchable_text = (
                f"{title} {description} {location} "
                f"{categories.get('team', '')} "
                f"{categories.get('department', '')}"
            )

            if query and query.lower() not in searchable_text.lower():
                continue

            created_at = item.get("createdAt")
            posted_date = None

            if created_at:
                try:
                    posted_date = datetime.fromtimestamp(
                        created_at / 1000,
                        tz=timezone.utc
                    ).strftime("%Y-%m-%d")
                except (ValueError, TypeError, OSError):
                    posted_date = None

            job = {
                "source": "Lever",
                "external_id": item.get("id"),
                "title": title,
                "company": site,
                "location": location,
                "job_type": normalize_job_type(
                    title=title,
                    employment_type=categories.get("commitment", "")
                ),
                "skills": extracted_skills,
                "description": cleaned_description,
                "keywords": " ".join(
                    str(value)
                    for value in [
                        categories.get("team", ""),
                        categories.get("department", ""),
                        categories.get("commitment", "")
                    ]
                    if value
                ),
                "application_url": (
                    item.get("applyUrl")
                    or item.get("hostedUrl")
                    or ""
                ),
                "posted_date": posted_date
            }

            if job["external_id"] and job["title"]:
                jobs.append(job)

                if len(jobs) >= max_results:
                    break

        skip += len(data)

        if len(data) < limit:
            break

    print("Lever fetching completed.")
    print(f"Company board: {site}")
    print(f"Jobs matching query: {len(jobs)}")

    return jobs

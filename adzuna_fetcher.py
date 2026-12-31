from job_skill_extractor import extract_job_skills
import os
import re
import requests
from job_type_utils import normalize_job_type
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

APP_ID = os.getenv("ADZUNA_APP_ID")
APP_KEY = os.getenv("ADZUNA_APP_KEY")

API_URL = "https://api.adzuna.com/v1/api/jobs/in/search"


def clean_description(text):
    """Remove HTML tags and normalize whitespace."""

    if not text:
        return ""

    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def extract_job_type(title, description, category, query):
    """Identify internships and other employment types."""

    text = " ".join([
        title or "",
        description or "",
        category or "",
        query or ""
    ]).lower()

    if "intern" in text:
        return "Internship"

    return "Job"


def normalize_job(item, query):
    """Convert Adzuna response into HireSense format."""

    title = item.get("title") or ""
    company = (
        item.get("company", {}).get("display_name", "")
    )

    location = (
        item.get("location", {}).get("display_name", "")
    )

    description = clean_description(
        item.get("description", "")
    )

    category = (
        item.get("category", {}).get("label", "")
    )

    job_type = normalize_job_type(title=title)

    created = item.get("created", "")

    posted_date = ""

    if created:
        try:
            posted_date = (
                datetime.fromisoformat(
                    created.replace("Z", "+00:00")
                ).date().isoformat()
            )
        except (ValueError, TypeError):
            posted_date = ""

    return {
        "source": "Adzuna",
        "external_id": str(item.get("id", "")),
        "title": title,
        "company": company,
        "location": location,
        "job_type": job_type,
        "skills": extract_job_skills(
            title=title,
            description=description
        ),
        "description": description,
        "keywords": ", ".join(
            value for value in [query, category]
            if value
        ),
        "application_url": item.get("redirect_url", ""),
        "posted_date": posted_date
    }


def fetch_adzuna_jobs(
    query,
    location="India",
    max_pages=1,
    results_per_page=20
):
    """
    Fetch jobs from Adzuna India API.

    query: Job title or skill.
    location: India, Chennai, Bengaluru, etc.
    max_pages: Number of API pages.
    results_per_page: Results requested per page.
    """

    if not APP_ID or not APP_KEY:
        raise ValueError(
            "ADZUNA_APP_ID or ADZUNA_APP_KEY missing in .env"
        )

    if not query:
        raise ValueError("A search query is required.")

    all_jobs = []

    for page in range(1, max_pages + 1):

        params = {
            "app_id": APP_ID,
            "app_key": APP_KEY,
            "results_per_page": results_per_page,
            "what": query,
            "where": location
        }

        try:
            response = requests.get(
                f"{API_URL}/{page}",
                params=params,
                timeout=30
            )

            response.raise_for_status()

            result = response.json()

        except requests.RequestException as error:
            raise RuntimeError("Adzuna API request failed.") from error

        except ValueError as error:
            raise RuntimeError("Invalid JSON response from Adzuna.") from error

        jobs = result.get("results", [])

        if not jobs:
            break

        for item in jobs:

            job = normalize_job(item, query)

            if job["external_id"] and job["title"]:
                all_jobs.append(job)

    print("\nAdzuna fetching completed.")
    print("Search query:", query)
    print("Location:", location)
    print("Jobs fetched:", len(all_jobs))

    return all_jobs

from job_skill_extractor import extract_job_skills
import os
import requests
from job_type_utils import normalize_job_type
from dotenv import load_dotenv
load_dotenv()
API_KEY = os.getenv("JOOBLE_API_KEY")
API_URL = "https://in.jooble.org/api/"
import re

def extract_job_type(title, employment_type):
    title = (title or "").lower()
    employment_type = (employment_type or "").lower()

    if "intern" in title or "intern" in employment_type:
        return "Internship"

    if "part-time" in employment_type:
        return "Part-time"

    if "full-time" in employment_type:
        return "Full-time"

    if "contract" in employment_type:
        return "Contract"

    return "Job"


def extract_experience(title, description):
    text = f"{title} {description}".lower()

    if re.search(
        r"\bfresher\b|\bfreshers\b|\bentry[- ]level\b",
        text
    ):
        return "Fresher"

    match = re.search(
        r"\b(\d+)\s*[-–to]+\s*(\d+)\s*(?:years?|yrs?)\s+(?:of\s+)?experience\b",
        text
    )

    if match:
        years = int(match.group(1))
    else:
        match = re.search(
            r"\b(\d+)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience\b",
            text
        )

        if not match:
            return "Unknown"

        years = int(match.group(1))

    if years <= 1:
        return "Entry-level"
    elif years <= 3:
        return "Junior"
    else:
        return "Experienced"


def normalize_job(item, query):
    """
    Convert a Jooble job into HireSense's common format.
    """

    title = item.get("title") or ""
    company = item.get("company") or ""
    location = item.get("location") or "India"
    description = item.get("snippet") or ""

    employment_type = item.get("type") or ""

    job_type = normalize_job_type(
        title=title,
        employment_type=employment_type
    )
    experience_level = extract_experience(
        title,
        description
    )

    return {
        "source": "Jooble",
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
        "experience_level": experience_level,
        "keywords": extract_job_skills(
            title=title,
            description=description
        ),
        "application_url": item.get("link", ""),
        "posted_date": item.get("updated", "")
    }

def fetch_jooble_jobs(
    query,
    location="India",
    max_pages=1,
    results_per_page=20
):
    """
    Fetch jobs from Jooble India API.

    query: Job title or skill.
    location: India, Chennai, Bengaluru, etc.
    max_pages: Number of result pages.
    """

    if not API_KEY:
        raise ValueError(
            "JOOBLE_API_KEY is missing. "
            "Add it to your .env file."
        )

    all_jobs = []
    seen_ids = set()
    endpoint = API_URL + API_KEY

    for page in range(1, max_pages + 1):

        payload = {
            "keywords": query,
            "location": location,
            "page": page,
            "ResultOnPage": results_per_page
        }

        try:
            response = requests.post(
                endpoint,
                json=payload,
                headers={
                    "Content-Type": "application/json"
                },
                timeout=30
            )

            response.raise_for_status()

            result = response.json()

        except requests.RequestException as error:
            raise RuntimeError("Jooble API request failed.") from error

        except ValueError as error:
            raise RuntimeError("Invalid JSON response from Jooble.") from error

        if not isinstance(result, dict):
            print("Unexpected Jooble API response.")
            break

        jobs = result.get("jobs", [])

        if not isinstance(jobs, list):
            print("Invalid jobs format in Jooble response.")
            break

        if not jobs:
            break

        for item in jobs:
            job = normalize_job(item, query)

            external_id = job["external_id"]

            if (
                external_id
                and job["title"]
                and external_id not in seen_ids
            ):
                all_jobs.append(job)
                seen_ids.add(external_id)

    print("\nJooble fetching completed.")
    print("Search query:", query)
    print("Location:", location)
    print("Jobs fetched:", len(all_jobs))

    return all_jobs

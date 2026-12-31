
import requests
import re
from datetime import datetime, timezone
from job_skill_extractor import extract_job_skills
from job_type_utils import normalize_job_type
API_URL = "https://www.arbeitnow.com/api/job-board-api"
def clean_html(text):
    """Remove HTML tags from job descriptions."""
    if not text:
        return ""

    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()
def fetch_arbeitnow_jobs(
    query=None,
    max_pages=1
):
    """
    Fetch jobs from the public Arbeitnow API.
    query:
        Optional keyword used to filter fetched listings locally.
    max_pages:
        Maximum number of API pages to fetch.
    """
    all_jobs = []
    next_url = API_URL
    for page in range(max_pages):
        if not next_url:
            break
        try:
            response = requests.get(
                next_url,
                timeout=20
            )
            response.raise_for_status()
            result = response.json()
        except requests.RequestException as error:
            raise RuntimeError("Arbeitnow API request failed.") from error
        except ValueError as error:
            raise RuntimeError("Invalid JSON response from Arbeitnow.") from error
        jobs = result.get("data", [])
        for item in jobs:
            title = item.get("title", "")
            company = item.get("company_name", "")
            description = clean_html(
                item.get("description", "")
            )
            tags = item.get("tags") or []
            job_types = item.get("job_types") or []
            extracted_skills = extract_job_skills(
                title=title,
                description=description,
                keywords=", ".join(tags)
            )
            searchable_text = " ".join([
                title,
                company,
                description,
                " ".join(tags),
                " ".join(job_types)
            ]).lower()
            # Apply keyword filtering locally.
            if query and query.lower() not in searchable_text:
                continue
            created_at = item.get("created_at")
            if created_at:
                posted_date = datetime.fromtimestamp(
                    int(created_at),
                    tz=timezone.utc
                ).date().isoformat()
            else:
                posted_date = ""
            job_type = normalize_job_type(
                title=title,
                employment_type=" ".join(job_types)
            )
            if item.get("remote"):
                location = (
                    item.get("location") or "Remote"
                )
            else:
                location = item.get("location", "")
            all_jobs.append({
                "source": "Arbeitnow",
                "external_id": item.get("slug", ""),
                "title": title,
                "company": company,
                "location": location,
                "job_type": job_type,
                "skills": extracted_skills,
                "description": description,
                "keywords": ", ".join(tags),
                "application_url": item.get("url", ""),
                "posted_date": posted_date
            })
        next_url = (
            result.get("links", {}).get("next")
        )
    print("Arbeitnow fetching completed.")
    print("Jobs matching query:", len(all_jobs))
    return all_jobs

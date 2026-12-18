
import requests
import re
from datetime import datetime, timezone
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
            print("Arbeitnow API request failed:", error)
            break
        except ValueError:
            print("Invalid JSON response from Arbeitnow.")
            break
        jobs = result.get("data", [])
        for item in jobs:
            title = item.get("title", "")
            company = item.get("company_name", "")
            description = clean_html(
                item.get("description", "")
            )
            tags = item.get("tags") or []
            job_types = item.get("job_types") or []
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
            type_text = " ".join(
                job_types + tags
            ).lower()
            if "intern" in type_text:
                job_type = "Internship"
            else:
                job_type = "Job"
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
                "skills": ", ".join(tags),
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

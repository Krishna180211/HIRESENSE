
from jooble_fetcher import fetch_jooble_jobs
from job_storage import save_jobs

jobs = fetch_jooble_jobs(
    query="Python Internship",
    location="Chennai",
    max_pages=1
)

print("\nINTERNSHIP SEARCH RESULTS")

for job in jobs:
    print("\nTitle:", job["title"])
    print("Company:", job["company"])
    print("Location:", job["location"])
    print("Job Type:", job["job_type"])
    print("Experience:", job["experience_level"])
    print("URL:", job["application_url"])

if jobs:
    save_jobs(
        jobs,
        database_path="archive/jobs_database_step6_test.db"
    )

print("\nTotal internships fetched:", len(jobs))


import sqlite3

from adzuna_fetcher import fetch_adzuna_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"


# 1. Fetch Adzuna jobs (one API request)
jobs = fetch_adzuna_jobs(
    query="Python developer",
    location="Chennai",
    max_pages=1,
    results_per_page=5
)

print("\nFetched jobs:", len(jobs))

if not jobs:
    print("No jobs returned. Check the API response.")
    raise SystemExit


# 2. Display sample job
print("\nSample Adzuna job:")
print(jobs[0])


# 3. Store jobs in the test database
storage_result = save_jobs(
    jobs,
    database_path=TEST_DB
)

print("\nStorage result:", storage_result)


# 4. Synchronize ChromaDB and FTS5
sync_job_indexes(
    database_path=TEST_DB,
    vector_db_path=TEST_VECTOR_DB
)


# 5. Verify Adzuna records
conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Adzuna'
""")

print("\nAdzuna records stored:", cursor.fetchone()[0])

cursor.execute("""
    SELECT
        JobID,
        Title,
        Company,
        Location,
        JobType,
        ApplicationURL
    FROM job_descriptions
    WHERE Source = 'Adzuna'
    LIMIT 5
""")

print("\nStored Adzuna jobs:")

for row in cursor.fetchall():
    print(row)

conn.close()

print("\nADZUNA DATABASE INTEGRATION TEST COMPLETED!")

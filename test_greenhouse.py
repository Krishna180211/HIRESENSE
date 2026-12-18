
import sqlite3

from greenhouse_fetcher import fetch_greenhouse_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"

# 1. Fetch jobs from Stripe's Greenhouse board

jobs = fetch_greenhouse_jobs(
    board_token="stripe",
    query=None,
    max_results=100
)

print("\nFetched Greenhouse jobs:", len(jobs))

if not jobs:
    print("No jobs returned.")
    raise SystemExit


# 2. Display sample job

print("\nSample Greenhouse job:")
print(jobs[0])


# 3. Store jobs in test database

storage_result = save_jobs(
    jobs,
    database_path=TEST_DB
)

print("\nStorage result:", storage_result)


# 4. Synchronize indexes

sync_job_indexes(
    database_path=TEST_DB,
    vector_db_path=TEST_VECTOR_DB
)


# 5. Verify stored records

conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Greenhouse'
    AND IsActive = 1
""")

print("\nGreenhouse records stored:", cursor.fetchone()[0])

cursor.execute("""
    SELECT JobID, Title, Company, Location, ApplicationURL
    FROM job_descriptions
    WHERE Source = 'Greenhouse'
    AND IsActive = 1
    LIMIT 5
""")

print("\nStored Greenhouse jobs:")

for row in cursor.fetchall():
    print(row)

conn.close()

print("\nGREENHOUSE INTEGRATION TEST COMPLETED!")


import sqlite3

from arbeitnow_fetcher import fetch_arbeitnow_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"


# 1. Fetch Python-related jobs
jobs = fetch_arbeitnow_jobs(
    query="Python",
    max_pages=1
)

print("\nFetched jobs:", len(jobs))

if jobs:
    print("\nSample Arbeitnow job:")
    print(jobs[0])

    # 2. Store jobs in the shared test database
    result = save_jobs(
        jobs,
        database_path=TEST_DB
    )

    print("\nStorage result:", result)
else:
    print("\nNo Arbeitnow jobs returned.")


# 3. Synchronize ChromaDB and FTS5
sync_job_indexes(
    database_path=TEST_DB,
    vector_db_path=TEST_VECTOR_DB
)


# 4. Verify Arbeitnow records
conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Arbeitnow'
""")

print("\nArbeitnow records stored:", cursor.fetchone()[0])

cursor.execute("""
    SELECT JobID, Title, Company, Location, JobType
    FROM job_descriptions
    WHERE Source = 'Arbeitnow'
    LIMIT 5
""")

print("\nStored Arbeitnow jobs:")

for row in cursor.fetchall():
    print(row)

conn.close()

print("\nARBEITNOW DATABASE INTEGRATION TEST COMPLETED!")


import sqlite3

from jooble_fetcher import fetch_jooble_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"


# 1. Fetch Indian jobs
jobs = fetch_jooble_jobs(
    query="Python Developer",
    location="Chennai",
    max_pages=1
)

print("\nFetched jobs:", len(jobs))

if not jobs:
    print("No jobs returned. Check your API key or try another search.")
    raise SystemExit


# 2. Display sample listing
print("\nSample Jooble job:")
print(jobs[0])


# 3. Store jobs in the existing temporary database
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


# 5. Verify Jooble records
conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Jooble'
""")

print("\nJooble records stored:", cursor.fetchone()[0])

cursor.execute("""
    SELECT
        Title,
        Company,
        Location,
        JobType,
        ApplicationURL
    FROM job_descriptions
    WHERE Source = 'Jooble'
    LIMIT 5
""")

print("\nStored Jooble jobs:")

for row in cursor.fetchall():
    print(row)

conn.close()

print("\nJOOBLE TEST COMPLETED!")

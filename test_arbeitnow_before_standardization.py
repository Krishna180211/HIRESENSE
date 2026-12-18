
import shutil
import sqlite3

from arbeitnow_fetcher import fetch_arbeitnow_jobs
from job_storage import save_jobs


TEST_DB = "archive/jobs_database_test.db"

# Create a fresh test copy from the real database.
shutil.copy2(
    "archive/jobs_database.db",
    TEST_DB
)

# Fetch Python-related listings.
jobs = fetch_arbeitnow_jobs(
    query="Python",
    max_pages=1
)

print("\nFetched jobs:", len(jobs))

if jobs:
    print("\nSample job:")
    print(jobs[0])

    # Save fetched jobs to the test database.
    result = save_jobs(
        jobs,
        database_path=TEST_DB
    )

    print("\nStorage result:", result)

# Verify stored external jobs.
conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Arbeitnow'
""")

print(
    "\nArbeitnow records stored:",
    cursor.fetchone()[0]
)

cursor.execute("""
    SELECT JobID, Title, Company, Location, JobType
    FROM job_descriptions
    WHERE Source = 'Arbeitnow'
    LIMIT 5
""")

print("\nStored sample records:")

for row in cursor.fetchall():
    print(row)

conn.close()

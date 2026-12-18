
import shutil
import sqlite3

from job_storage import save_jobs


TEST_DB = "archive/jobs_database_test.db"

# Copy your actual database for testing.
shutil.copy2(
    "archive/jobs_database.db",
    TEST_DB
)

sample_job = {
    "source": "TestSource",
    "external_id": "test-001",
    "title": "Python Developer Intern",
    "company": "Test Technologies",
    "location": "Chennai",
    "job_type": "Internship",
    "skills": "Python, SQL, Flask",
    "description": "Build backend applications.",
    "keywords": "Python, backend, internship",
    "application_url": "https://example.com/apply",
    "posted_date": "2026-12-10"
}

# First run: insert the job.
print("\nFIRST RUN")
save_jobs([sample_job], TEST_DB)

# Second run: same job should be updated, not duplicated.
print("\nSECOND RUN")
save_jobs([sample_job], TEST_DB)

conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'TestSource'
      AND ExternalID = 'test-001'
""")

count = cursor.fetchone()[0]

print("\nMatching test records:", count)

assert count == 1, "Duplicate job detected!"

cursor.execute("""
    SELECT Title, Company, JobType
    FROM job_descriptions
    WHERE Source = 'TestSource'
      AND ExternalID = 'test-001'
""")

print("Stored job:", cursor.fetchone())

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
""")

print("Total test database jobs:", cursor.fetchone()[0])

conn.close()

print("\nJob storage verification successful!")

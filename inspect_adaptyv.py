
import sqlite3

DB_PATH = "archive/jobs_database_step6_test.db"

connection = sqlite3.connect(DB_PATH)
connection.row_factory = sqlite3.Row

cursor = connection.cursor()

cursor.execute("""
    SELECT
        JobID,
        Title,
        Skills,
        Responsibilities,
        Keywords,
        Company,
        Location
    FROM job_descriptions
    WHERE IsActive = 1
      AND LOWER(Company) LIKE '%adaptyv%'
    ORDER BY Title
""")

jobs = cursor.fetchall()

print("Adaptyv jobs found:", len(jobs))

for job in jobs:

    print("\n" + "=" * 70)
    print("JobID:", job["JobID"])
    print("Title:", job["Title"])
    print("Company:", job["Company"])
    print("Location:", job["Location"])

    print("\nSkills:")
    print((job["Skills"] or "")[:1500])

    print("\nResponsibilities:")
    print((job["Responsibilities"] or "")[:2500])

    print("\nKeywords:")
    print((job["Keywords"] or "")[:1000])

connection.close()

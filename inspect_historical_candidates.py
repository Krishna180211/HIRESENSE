
import sqlite3

DB_PATH = "archive/jobs_database_step6_test.db"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.execute("""
    SELECT LastRunAt
    FROM detection_runs
    WHERE RunID = 1
""")

latest_run = cursor.fetchone()[0]

cursor.execute("""
    SELECT
        d.JobID1,
        j1.Title,
        j1.IsActive,
        d.JobID2,
        j2.Title,
        j2.IsActive,
        d.TitleScore,
        d.DescriptionScore,
        d.Classification,
        d.ReviewStatus
    FROM duplicate_pairs d
    JOIN job_descriptions j1
        ON d.JobID1 = j1.JobID
    JOIN job_descriptions j2
        ON d.JobID2 = j2.JobID
    WHERE d.LastSeenAt IS NULL
       OR d.LastSeenAt != ?
    ORDER BY d.DescriptionScore DESC,
             d.TitleScore DESC
""", (latest_run,))

rows = cursor.fetchall()

print("Historical pairs with high description similarity:")

count = 0

for row in rows:

    if row[7] is not None and row[7] >= 0.65:

        print("\n------------------------------")
        print("Job 1:", row[1], "| Active:", row[2])
        print("Job 2:", row[4], "| Active:", row[5])
        print("Title similarity:", row[6])
        print("Description similarity:", row[7])
        print("Classification:", row[8])
        print("Review status:", row[9])

        count += 1

print("\nTotal historical pairs inspected:", count)

conn.close()

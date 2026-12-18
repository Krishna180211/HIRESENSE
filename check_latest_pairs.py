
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

print("Latest detection run:", latest_run)

cursor.execute("""
    SELECT COUNT(*)
    FROM duplicate_pairs
    WHERE LastSeenAt = ?
""", (latest_run,))

print("Pairs detected in latest run:", cursor.fetchone()[0])

print("\n========== CURRENT CANDIDATES ==========")

cursor.execute("""
    SELECT
        JobID1,
        JobID2,
        TotalScore,
        Classification,
        ReviewStatus
    FROM duplicate_pairs
    WHERE LastSeenAt = ?
    ORDER BY TotalScore DESC
""", (latest_run,))

for row in cursor.fetchall():
    print(row)

print("\n========== HISTORICAL PAIRS ==========")

cursor.execute("""
    SELECT COUNT(*)
    FROM duplicate_pairs
    WHERE LastSeenAt IS NULL
       OR LastSeenAt != ?
""", (latest_run,))

print("Historical or stale pairs:", cursor.fetchone()[0])

conn.close()

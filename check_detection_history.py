
import sqlite3

DB_PATH = "archive/jobs_database_step6_test.db"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("========== DETECTION TIMESTAMP HISTORY ==========")

cursor.execute("""
    SELECT DetectedAt, COUNT(*)
    FROM duplicate_pairs
    GROUP BY DetectedAt
    ORDER BY DetectedAt DESC
""")

for row in cursor.fetchall():
    print(f"Timestamp: {row[0]} | Records: {row[1]}")

print("\n========== ALL PAIR IDS AND CLASSIFICATIONS ==========")

cursor.execute("""
    SELECT
        JobID1,
        JobID2,
        Classification,
        ReviewStatus,
        DetectedAt
    FROM duplicate_pairs
    ORDER BY DetectedAt DESC
""")

for row in cursor.fetchall():
    print(row)

conn.close()

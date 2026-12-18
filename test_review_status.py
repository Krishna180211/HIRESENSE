
import sqlite3
import subprocess

DB_PATH = "archive/jobs_database_step6_test.db"

# Find one candidate from the latest detection run.
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.execute("""
    SELECT JobID1, JobID2, ReviewStatus
    FROM duplicate_pairs
    WHERE LastSeenAt = (
        SELECT LastRunAt
        FROM detection_runs
        WHERE RunID = 1
    )
    LIMIT 1
""")

row = cursor.fetchone()

if row is None:
    print("No current candidate found.")
    conn.close()
    raise SystemExit

job1, job2, original_status = row

# Temporarily mark it as Reviewed.
cursor.execute("""
    UPDATE duplicate_pairs
    SET ReviewStatus = 'Reviewed'
    WHERE JobID1 = ? AND JobID2 = ?
""", (job1, job2))

conn.commit()
conn.close()

print("Temporarily marked candidate as Reviewed.")

try:
    # Run the duplicate detector again.
    subprocess.run(
        ["python3", "duplicate_detector.py"],
        check=True
    )

    # Check whether the status was preserved.
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT ReviewStatus
        FROM duplicate_pairs
        WHERE JobID1 = ? AND JobID2 = ?
    """, (job1, job2))

    current_status = cursor.fetchone()[0]
    conn.close()

    print("ReviewStatus after detection:", current_status)

    if current_status == "Reviewed":
        print("PASS: ReviewStatus was preserved.")
    else:
        print("FAIL: ReviewStatus was changed.")

finally:
    # Restore the original status after testing.
    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        UPDATE duplicate_pairs
        SET ReviewStatus = ?
        WHERE JobID1 = ? AND JobID2 = ?
    """, (original_status, job1, job2))

    conn.commit()
    conn.close()

    print("Original ReviewStatus restored.")

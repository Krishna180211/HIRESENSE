import sqlite3
import subprocess

DB_PATH = "archive/jobs_database_review_test.db"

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

try:
    cursor.execute("""
        UPDATE duplicate_pairs
        SET ReviewStatus = 'Reviewed'
        WHERE JobID1 = ? AND JobID2 = ?
    """, (job1, job2))

    conn.commit()
    conn.close()

    print("Temporarily marked candidate as Reviewed.")

    subprocess.run(
        ["python3", "duplicate_detector_review_test.py"],
        check=True
    )

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT ReviewStatus
        FROM duplicate_pairs
        WHERE JobID1 = ? AND JobID2 = ?
    """, (job1, job2))

    result = cursor.fetchone()
    current_status = result[0] if result else None

    print("ReviewStatus after detection:", current_status)

    if current_status == "Reviewed":
        print("PASS: ReviewStatus was preserved.")
    else:
        print("FAIL: ReviewStatus was changed.")

finally:
    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        UPDATE duplicate_pairs
        SET ReviewStatus = ?
        WHERE JobID1 = ? AND JobID2 = ?
    """, (original_status, job1, job2))

    conn.commit()
    conn.close()

    print("Original ReviewStatus restored.")


import sqlite3
import shutil
import os
from datetime import datetime, timezone

import duplicate_detector


# Original database
ORIGINAL_DB = "archive/jobs_database_step6_test.db"

# Separate regression-test database
TEST_DB = "archive/jobs_database_reappearance_test_v2.db"

# Selected candidate pair
JOB_ID_1 = "LIVE-37c83936cf1ae678"
JOB_ID_2 = "LIVE-ad8af3b71bd9a9fa"


def main():

    print("\n========== HISTORICAL REAPPEARANCE TEST ==========\n")

    # 1. Create a separate database copy safely
    if os.path.exists(TEST_DB):
        raise FileExistsError(
            f"Test database already exists: {TEST_DB}. "
            "Refusing to overwrite it."
        )

    shutil.copy2(ORIGINAL_DB, TEST_DB)

    print("Created separate database copy:", TEST_DB)

    # 2. Point the actual detector to the copied database
    duplicate_detector.DB_PATH = TEST_DB

    connection = sqlite3.connect(TEST_DB)

    try:

        # Find the selected pair
        pair = connection.execute("""
            SELECT PairID, ReviewStatus, LastSeenAt
            FROM duplicate_pairs
            WHERE JobID1 = ? AND JobID2 = ?
        """, tuple(sorted([JOB_ID_1, JOB_ID_2]))).fetchone()

        if pair is None:
            raise Exception("Selected pair does not exist.")

        pair_id, original_status, original_last_seen = pair

        print("Pair ID:", pair_id)
        print("Original review status:", original_status)
        print("Original LastSeenAt:", original_last_seen)

        # 3. Simulate historical status
        connection.execute("""
            UPDATE duplicate_pairs
            SET LastSeenAt = '2020-01-01 00:00:00',
                ReviewStatus = 'Reviewed'
            WHERE PairID = ?
        """, (pair_id,))

        connection.commit()

        print("\nPair converted into historical state.")
        print("ReviewStatus set to Reviewed.")

        # 4. Verify historical state
        historical = connection.execute("""
            SELECT LastSeenAt, ReviewStatus
            FROM duplicate_pairs
            WHERE PairID = ?
        """, (pair_id,)).fetchone()

        assert historical[0] == "2020-01-01 00:00:00"
        assert historical[1] == "Reviewed"

    finally:
        connection.close()

    # 5. Run the actual duplicate detector
    print("\nRunning actual duplicate detector...\n")

    duplicate_detector.detect_duplicates()

    # 6. Verify final database state
    connection = sqlite3.connect(TEST_DB)

    try:

        latest_run = connection.execute("""
            SELECT LastRunAt
            FROM detection_runs
            WHERE RunID = 1
        """).fetchone()[0]

        result = connection.execute("""
            SELECT PairID, ReviewStatus, LastSeenAt
            FROM duplicate_pairs
            WHERE JobID1 = ? AND JobID2 = ?
        """, tuple(sorted([JOB_ID_1, JOB_ID_2]))).fetchall()

        count = len(result)

        print("\n========== VERIFICATION ==========")

        assert count == 1, (
            f"Expected exactly 1 pair record, found {count}"
        )

        pair_id, review_status, last_seen = result[0]

        print("Latest detection run:", latest_run)
        print("Pair records found:", count)
        print("ReviewStatus:", review_status)
        print("LastSeenAt:", last_seen)

        assert last_seen == latest_run, (
            "Pair was not detected in the latest run."
        )

        assert review_status == "Reviewed", (
            "ReviewStatus was not preserved."
        )

        print("\nPASS: Historical pair reappeared.")
        print("PASS: LastSeenAt updated.")
        print("PASS: ReviewStatus preserved.")
        print("PASS: No duplicate records created.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()

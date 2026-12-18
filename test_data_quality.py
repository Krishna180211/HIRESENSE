
import sqlite3

from project_paths import TEST_DB_PATH


def validate_database():

    conn = sqlite3.connect(TEST_DB_PATH)
    cursor = conn.cursor()

    print("\n========== DATA QUALITY REPORT ==========")

    cursor.execute("""
        SELECT COUNT(*)
        FROM job_descriptions
    """)

    total = cursor.fetchone()[0]

    print("Total jobs:", total)

    # 1. Global JobID duplicates

    cursor.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT JobID
            FROM job_descriptions
            GROUP BY JobID
            HAVING COUNT(*) > 1
        )
    """)

    duplicate_ids = cursor.fetchone()[0]

    print("Duplicate JobID groups:", duplicate_ids)

    # 2. External source duplicates

    cursor.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT Source, ExternalID
            FROM job_descriptions
            WHERE Source != 'Kaggle'
            GROUP BY Source, ExternalID
            HAVING COUNT(*) > 1
        )
    """)

    duplicate_external_ids = cursor.fetchone()[0]

    print("Duplicate external IDs:", duplicate_external_ids)

    # 3. Missing external fields

    fields = [
        "Title",
        "Company",
        "Location",
        "JobType",
        "ApplicationURL"
    ]

    missing_counts = {}

    for field in fields:

        cursor.execute(f"""
            SELECT COUNT(*)
            FROM job_descriptions
            WHERE Source != 'Kaggle'
            AND (
                {field} IS NULL
                OR TRIM({field}) = ''
            )
        """)

        missing = cursor.fetchone()[0]
        missing_counts[field] = missing

        print(f"Missing {field}: {missing}")

    # 4. FTS5 count

    cursor.execute("""
        SELECT COUNT(*)
        FROM job_descriptions_fts
    """)

    fts_count = cursor.fetchone()[0]

    print("FTS5 records:", fts_count)

    # 5. Final status

    print("\n========== VALIDATION RESULT ==========")

    if duplicate_ids == 0 and duplicate_external_ids == 0:
        print("ID validation: PASSED")
    else:
        print("ID validation: FAILED")

    if total == fts_count:
        print("FTS5 validation: PASSED")
    else:
        print("FTS5 validation: FAILED")

    if missing_counts["Location"] > 0:
        print(
            "\nSOURCE DATA WARNING:",
            missing_counts["Location"],
            "external jobs have missing locations."
        )
    else:
        print("\nLocation validation: PASSED")

    conn.close()


if __name__ == "__main__":
    validate_database()

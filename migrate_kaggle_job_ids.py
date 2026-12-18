
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DB_PATH = (
    BASE_DIR
    / "archive"
    / "jobs_database_step6_test.db"
)


def migrate_kaggle_ids():
    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT rowid
            FROM job_descriptions
            WHERE Source = 'Kaggle'
            ORDER BY rowid
        """)

        rows = cursor.fetchall()

        for (row_id,) in rows:
            new_job_id = f"KAGGLE-{row_id:06d}"

            cursor.execute("""
                UPDATE job_descriptions
                SET JobID = ?
                WHERE rowid = ?
            """, (new_job_id, row_id))

        # Verify global JobID uniqueness.
        cursor.execute("""
            SELECT JobID, COUNT(*)
            FROM job_descriptions
            GROUP BY JobID
            HAVING COUNT(*) > 1
        """)

        duplicates = cursor.fetchall()

        if duplicates:
            raise RuntimeError(
                f"Duplicate JobIDs remain: {duplicates[:10]}"
            )

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_unique_job_id
            ON job_descriptions(JobID)
        """)

        conn.commit()

        print("Kaggle ID migration completed.")
        print("Kaggle records updated:", len(rows))
        print("Remaining duplicate JobIDs:", 0)

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    migrate_kaggle_ids()


import sqlite3

DB_PATH = "archive/jobs_database.db"

NEW_COLUMNS = {
    "Source": "TEXT DEFAULT 'Kaggle'",
    "ExternalID": "TEXT",
    "Company": "TEXT",
    "Location": "TEXT",
    "JobType": "TEXT",
    "ApplicationURL": "TEXT",
    "PostedDate": "TEXT",
    "LastVerified": "TEXT",
    "IsActive": "INTEGER DEFAULT 1"
}


def migrate_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(job_descriptions)")
    existing_columns = {
        row[1] for row in cursor.fetchall()
    }

    for column, data_type in NEW_COLUMNS.items():
        if column not in existing_columns:
            cursor.execute(
                f"ALTER TABLE job_descriptions "
                f"ADD COLUMN {column} {data_type}"
            )
            print(f"Added column: {column}")
        else:
            print(f"Already exists: {column}")

    # External job IDs must be unique within each source.
    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_source_external_id
        ON job_descriptions(Source, ExternalID)
        WHERE ExternalID IS NOT NULL
    """)

    conn.commit()

    cursor.execute("PRAGMA table_info(job_descriptions)")
    print("\nUpdated database schema:")

    for row in cursor.fetchall():
        print(row[1], row[2])

    cursor.execute("SELECT COUNT(*) FROM job_descriptions")
    print("\nTotal job records:", cursor.fetchone()[0])

    conn.close()


if __name__ == "__main__":
    migrate_database()

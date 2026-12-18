
import os
import shutil
import sqlite3

from datasetrag import build_fts5_index


SOURCE_DB = "archive/jobs_database_step6_test.db"
TEST_DB = "archive/jobs_database_fts_test.db"


# ---------------------------------
# 1. Prepare isolated database
# ---------------------------------

if os.path.exists(TEST_DB):
    raise FileExistsError(
        f"{TEST_DB} already exists. "
        "Rename or remove it before running."
    )

shutil.copy2(SOURCE_DB, TEST_DB)

print("Isolated test database created.")


# ---------------------------------
# 2. First FTS synchronization
# ---------------------------------

build_fts5_index(database_path=TEST_DB)


def verify_counts():

    conn = sqlite3.connect(TEST_DB)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT COUNT(*) FROM job_descriptions"
    )
    sqlite_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM job_descriptions_fts"
    )
    fts_count = cursor.fetchone()[0]

    conn.close()

    print("SQLite count:", sqlite_count)
    print("FTS5 count:", fts_count)

    assert sqlite_count == fts_count

    return fts_count


first_count = verify_counts()


# ---------------------------------
# 3. Second synchronization
# ---------------------------------

print("\nRunning FTS synchronization again...")

build_fts5_index(database_path=TEST_DB)

second_count = verify_counts()


# ---------------------------------
# 4. Idempotency verification
# ---------------------------------

assert first_count == second_count, (
    "FTS synchronization created duplicate records!"
)

print("\nFTS SYNCHRONIZATION TEST PASSED")
print("Count preservation verified.")
print("Idempotency verified.")

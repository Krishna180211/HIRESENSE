
import os
import shutil
import sqlite3

from arbeitnow_fetcher import fetch_arbeitnow_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


SOURCE_DB = "archive/jobs_database.db"
SOURCE_VECTOR_DB = "./vector_db"

TEST_DB = "archive/jobs_database_full_sync_test.db"
TEST_VECTOR_DB = "./vector_db_full_sync_test"


# ---------------------------------
# 1. Prepare isolated test copies
# ---------------------------------

if os.path.exists(TEST_DB):
    raise FileExistsError(
        f"{TEST_DB} already exists. "
        "Rename or remove this test file before running again."
    )

if os.path.exists(TEST_VECTOR_DB):
    raise FileExistsError(
        f"{TEST_VECTOR_DB} already exists. "
        "Rename or remove this test folder before running again."
    )

shutil.copy2(SOURCE_DB, TEST_DB)

shutil.copytree(
    SOURCE_VECTOR_DB,
    TEST_VECTOR_DB
)

print("Temporary database and ChromaDB copied.")


# ---------------------------------
# 2. Fetch live jobs
# ---------------------------------

jobs = fetch_arbeitnow_jobs(
    query="Python",
    max_pages=1
)

print("\nFetched jobs:", len(jobs))

if not jobs:
    raise RuntimeError(
        "No jobs fetched. Check the API before continuing."
    )


# ---------------------------------
# 3. Store jobs in temporary SQLite
# ---------------------------------

storage_result = save_jobs(
    jobs,
    database_path=TEST_DB
)

print("\nStorage result:", storage_result)


# ---------------------------------
# 4. Synchronize ChromaDB and FTS5
# ---------------------------------

sync_job_indexes(
    database_path=TEST_DB,
    vector_db_path=TEST_VECTOR_DB
)


# ---------------------------------
# 5. Final verification
# ---------------------------------

conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Arbeitnow'
""")

arbeitnow_count = cursor.fetchone()[0]

print("\nArbeitnow jobs in SQLite:", arbeitnow_count)

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
""")

sqlite_count = cursor.fetchone()[0]

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions_fts
""")

fts_count = cursor.fetchone()[0]

conn.close()

import chromadb

client = chromadb.PersistentClient(
    path=TEST_VECTOR_DB
)

collection = client.get_collection(
    name="job_embeddings"
)

chroma_count = collection.count()

print("\nFINAL VERIFICATION")
print("------------------")
print("SQLite:", sqlite_count)
print("FTS5:", fts_count)
print("ChromaDB:", chroma_count)

assert sqlite_count == fts_count == chroma_count

print("\nSTEP 6 COMPLETED SUCCESSFULLY!")

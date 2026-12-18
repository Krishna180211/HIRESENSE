import sqlite3
import chromadb

from lever_fetcher import fetch_lever_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"


# 1. Fetch jobs from Lever
jobs = fetch_lever_jobs(
    site="palantir",
    query=None,
    max_results=100
)

print(f"\nFetched jobs: {len(jobs)}")

if not jobs:
    raise Exception("No jobs fetched from Lever. Check the company board slug.")


# 2. Save jobs into test database
save_jobs(jobs, TEST_DB)


# 3. Synchronize SQLite, ChromaDB and FTS5
sync_job_indexes(TEST_DB, TEST_VECTOR_DB)


# 4. Verify stored jobs
conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Lever' AND IsActive = 1
""")

lever_count = cursor.fetchone()[0]

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE IsActive = 1
""")

sqlite_count = cursor.fetchone()[0]

conn.close()


# 5. Verify ChromaDB
client = chromadb.PersistentClient(path=TEST_VECTOR_DB)
collection = client.get_collection("job_embeddings")

chroma_count = collection.count()


print("\n========== LEVER TEST RESULTS ==========")
print("Lever jobs stored:", lever_count)
print("Total SQLite jobs:", sqlite_count)
print("Total ChromaDB vectors:", chroma_count)

if lever_count > 0 and sqlite_count == chroma_count:
    print("\nLEVER INTEGRATION TEST PASSED!")
else:
    print("\nLEVER INTEGRATION NEEDS INVESTIGATION.")
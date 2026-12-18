
import sqlite3
import chromadb

from ashby_fetcher import fetch_ashby_jobs
from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"


# 1. Fetch jobs from Ashby
jobs = fetch_ashby_jobs(
    board="openai",
    query=None,
    max_results=100
)

print(f"\nFetched jobs: {len(jobs)}")

if not jobs:
    raise Exception(
        "No jobs fetched. The company board may not exist "
        "or may have no published jobs."
    )


# 2. Save jobs into test database
save_jobs(jobs, TEST_DB)


# 3. Synchronize indexes
sync_job_indexes(TEST_DB, TEST_VECTOR_DB)


# 4. Verify SQLite
conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE Source = 'Ashby' AND IsActive = 1
""")
ashby_count = cursor.fetchone()[0]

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


print("\n========== ASHBY TEST RESULTS ==========")
print("Ashby jobs stored:", ashby_count)
print("Total SQLite jobs:", sqlite_count)
print("Total ChromaDB vectors:", chroma_count)

if ashby_count > 0 and sqlite_count == chroma_count:
    print("\nASHBY INTEGRATION TEST PASSED!")
else:
    print("\nASHBY INTEGRATION NEEDS INVESTIGATION.")

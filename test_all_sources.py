
import sqlite3
import chromadb

from adzuna_fetcher import fetch_adzuna_jobs
from jooble_fetcher import fetch_jooble_jobs
from arbeitnow_fetcher import fetch_arbeitnow_jobs

from job_storage import save_jobs
from sync_job_indexes import sync_job_indexes


TEST_DB = "archive/jobs_database_step6_test.db"
TEST_VECTOR_DB = "./vector_db_step6_test"

print("\n" + "=" * 55)
print("HIRESENSE - COMBINED JOB SOURCE INTEGRATION TEST")
print("=" * 55)


# ---------------------------------
# 1. Fetch jobs from all sources
# ---------------------------------

print("\nFETCHING ADZUNA JOBS")

adzuna_jobs = fetch_adzuna_jobs(
    query="Python developer",
    location="Chennai",
    max_pages=1,
    results_per_page=5
)

print("Adzuna fetched:", len(adzuna_jobs))


print("\nFETCHING JOOBLE JOBS")

jooble_jobs = fetch_jooble_jobs(
    query="Python Developer",
    location="Chennai",
    max_pages=1
)

print("Jooble fetched:", len(jooble_jobs))


print("\nFETCHING ARBEITNOW JOBS")

arbeitnow_jobs = fetch_arbeitnow_jobs(
    query="Python",
    max_pages=1
)

print("Arbeitnow fetched:", len(arbeitnow_jobs))


# ---------------------------------
# 2. Combine fetched jobs
# ---------------------------------

all_jobs = (
    adzuna_jobs
    + jooble_jobs
    + arbeitnow_jobs
)

print("\nTOTAL JOBS FETCHED:", len(all_jobs))

if not all_jobs:
    raise RuntimeError("No jobs fetched from any source.")


# ---------------------------------
# 3. Store all jobs
# ---------------------------------

print("\nSTORING JOBS IN TEST DATABASE")

storage_result = save_jobs(
    all_jobs,
    database_path=TEST_DB
)

print("\nStorage result:", storage_result)


# ---------------------------------
# 4. Synchronize all indexes once
# ---------------------------------

print("\nSYNCHRONIZING SQLITE, CHROMADB AND FTS5")

sync_job_indexes(
    database_path=TEST_DB,
    vector_db_path=TEST_VECTOR_DB
)


# ---------------------------------
# 5. Verify SQLite records
# ---------------------------------

conn = sqlite3.connect(TEST_DB)
cursor = conn.cursor()

print("\nSOURCE-WISE DATABASE COUNTS")
print("-" * 45)

for source in ["Adzuna", "Jooble", "Arbeitnow"]:

    cursor.execute("""
        SELECT COUNT(*)
        FROM job_descriptions
        WHERE Source = ?
        AND IsActive = 1
    """, (source,))

    count = cursor.fetchone()[0]

    print(f"{source}: {count}")


# ---------------------------------
# 6. Check duplicate JobIDs
# ---------------------------------

cursor.execute("""
    SELECT JobID, COUNT(*)
    FROM job_descriptions
    WHERE IsActive = 1
    GROUP BY JobID
    HAVING COUNT(*) > 1
""")

duplicate_ids = cursor.fetchall()

print("\nDUPLICATE JOB ID CHECK")

if duplicate_ids:
    print("Duplicate JobIDs found:", len(duplicate_ids))
    for item in duplicate_ids[:10]:
        print(item)
else:
    print("No duplicate active JobIDs found.")


# ---------------------------------
# 7. Verify SQLite and FTS5 counts
# ---------------------------------

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions
    WHERE IsActive = 1
""")

sqlite_count = cursor.fetchone()[0]

cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions_fts
""")

fts_count = cursor.fetchone()[0]

conn.close()


# ---------------------------------
# 8. Verify ChromaDB count
# ---------------------------------

client = chromadb.PersistentClient(
    path=TEST_VECTOR_DB
)

collection = client.get_collection(
    name="job_embeddings"
)

chroma_count = collection.count()


# ---------------------------------
# 9. Final integration report
# ---------------------------------

print("\n" + "=" * 55)
print("FINAL INTEGRATION REPORT")
print("=" * 55)

print("SQLite active jobs:", sqlite_count)
print("ChromaDB vectors:", chroma_count)
print("FTS5 records:", fts_count)
print("Duplicate JobIDs:", len(duplicate_ids))

if duplicate_ids:
    raise RuntimeError("Duplicate active JobIDs detected.")

if not (sqlite_count == chroma_count == fts_count):
    raise RuntimeError(
        "Index counts do not match. "
        "Investigate ChromaDB legacy vectors or FTS5."
    )

print("\nALL SOURCE INTEGRATION CHECKS PASSED!")

print("\nAdzuna + Jooble + Arbeitnow")
print("Fetch + Store + Synchronize + Verify")

print("\nHIRESENSE COMBINED INTEGRATION TEST COMPLETED!")


import sqlite3
import chromadb

DB_PATH = "archive/jobs_database_step6_test.db"
VECTOR_PATH = "./vector_db_step6_test"

# Check SQLite
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.execute("""
    SELECT Source, COUNT(*)
    FROM job_descriptions
    GROUP BY Source
""")

print("\nSQLITE SOURCE COUNTS")

for row in cursor.fetchall():
    print(row)

# Check FTS5
cursor.execute("""
    SELECT COUNT(*)
    FROM job_descriptions_fts
    WHERE JobID LIKE 'LIVE-%'
""")

print("\nLive jobs in FTS5:", cursor.fetchone()[0])

conn.close()


# Check ChromaDB
client = chromadb.PersistentClient(
    path=VECTOR_PATH
)

collection = client.get_collection(
    name="job_embeddings"
)

all_records = collection.get(
    include=["metadatas"]
)

live_records = [
    metadata
    for metadata in all_records["metadatas"]
    if metadata
    and str(metadata.get("db_job_id", "")).startswith("LIVE-")
]

print("\nCHROMADB VERIFICATION")
print("Total vectors:", collection.count())
print("Live jobs in ChromaDB:", len(live_records))

print("\nSample live metadata:")

for metadata in live_records[:5]:
    print(metadata)

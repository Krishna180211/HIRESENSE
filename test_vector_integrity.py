import sqlite3
import chromadb
from collections import Counter

DB_PATH = "archive/jobs_database_full_sync_test.db"
VECTOR_PATH = "./vector_db_full_sync_test"

# Connect to SQLite
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.execute("SELECT JobID FROM job_descriptions")
sqlite_ids = [str(row[0]) for row in cursor.fetchall()]
conn.close()

# Connect to ChromaDB
client = chromadb.PersistentClient(path=VECTOR_PATH)
collection = client.get_collection("job_embeddings")

data = collection.get(include=["metadatas"])

vector_ids = [
    str(metadata["db_job_id"])
    for metadata in data["metadatas"]
    if metadata and metadata.get("db_job_id") is not None
]

# Check integrity
sqlite_counts = Counter(sqlite_ids)
vector_counts = Counter(vector_ids)

missing_metadata = sum(
    1 for metadata in data["metadatas"]
    if not metadata or metadata.get("db_job_id") is None
)

missing_vectors = set(sqlite_ids) - set(vector_ids)
extra_vectors = set(vector_ids) - set(sqlite_ids)
duplicate_vector_ids = [
    job_id for job_id, count in vector_counts.items()
    if count > 1
]

print("========== VECTOR INTEGRITY ==========")
print("SQLite records:", len(sqlite_ids))
print("ChromaDB records:", collection.count())
print("Missing metadata:", missing_metadata)
print("Missing vectors:", len(missing_vectors))
print("Extra vectors:", len(extra_vectors))
print("Duplicate db_job_ids:", len(duplicate_vector_ids))

if not missing_metadata and not missing_vectors and not extra_vectors and not duplicate_vector_ids:
    print("\nPASS: Vector integrity verified.")
else:
    print("\nFAIL: Vector integrity issues detected.")
    print("Missing:", list(missing_vectors)[:10])
    print("Extra:", list(extra_vectors)[:10])
    print("Duplicates:", duplicate_vector_ids[:10])

import sqlite3
from collections import Counter
import chromadb

DB_PATH = "archive/jobs_database_step6_test.db"
VECTOR_PATH = "./vector_db_step6_test"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("SELECT JobID, Title FROM job_descriptions")
db_rows = {str(job_id): title for job_id, title in cur.fetchall()}

client = chromadb.PersistentClient(path=VECTOR_PATH)
collection = client.get_collection("job_embeddings")
data = collection.get(include=["metadatas"])

ids = data["ids"]
metadatas = data["metadatas"]

job_ids = [str(m.get("db_job_id", "")) for m in metadatas]
counts = Counter(job_ids)

duplicates = [k for k, v in counts.items() if v > 1]
missing = [k for k in db_rows if counts[k] == 0]
unknown = [k for k in counts if k not in db_rows]

mismatches = []

for vector_id, metadata in zip(ids, metadatas):
    job_id = str(metadata.get("db_job_id", ""))

    if job_id not in db_rows:
        continue

    db_title = db_rows[job_id]
    vector_title = metadata.get("title")

    db_title = str(db_title or "").strip()
    vector_title = str(vector_title or "").strip()

    if db_title != vector_title:
        mismatches.append((vector_id, job_id, db_title, vector_title))

print("\n========== FINAL VECTOR MAPPING AUDIT ==========")
print("SQLite records:", len(db_rows))
print("ChromaDB vectors:", len(ids))
print("Matched references:", sum(counts.values()) - len(unknown))
print("Duplicate references:", len(duplicates))
print("Missing references:", len(missing))
print("Unknown references:", len(unknown))
print("Title mismatches:", len(mismatches))

print("\nDuplicate samples:", duplicates[:5])
print("Missing samples:", missing[:5])
print("Unknown samples:", unknown[:5])
print("Mismatch samples:", mismatches[:5])

conn.close()

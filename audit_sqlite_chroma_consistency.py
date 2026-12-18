
import sqlite3
import csv
import chromadb

DB_PATH = "archive/jobs_database_step6_test.db"
CHROMA_PATH = "vector_db_step6_test"
MAPPING_PATH = "job_id_mapping_audit.csv"
COLLECTION_NAME = "job_embeddings"

# Read-only SQLite connection
conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# Load migration mapping
with open(MAPPING_PATH, newline="", encoding="utf-8") as f:
    mappings = list(csv.DictReader(f))

client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_collection(COLLECTION_NAME)

matched = 0
mismatched = []
missing_sqlite = []
missing_chroma = []

for mapping in mappings:
    vector_id = mapping["VectorID"]
    rowid = int(mapping["SQLiteRowID"])

    cur.execute(
        "SELECT rowid, JobID, Title, Skills, Responsibilities, "
        "Keywords, ExperienceLevel, YearsOfExperience "
        "FROM job_descriptions WHERE rowid = ?",
        (rowid,)
    )
    row = cur.fetchone()

    if row is None:
        missing_sqlite.append((vector_id, rowid))
        continue

    result = collection.get(
        ids=[vector_id],
        include=["documents", "metadatas"]
    )

    if not result["ids"]:
        missing_chroma.append((vector_id, row["JobID"]))
        continue

    document = result["documents"][0]
    metadata = result["metadatas"][0]

    # Check that ChromaDB's migrated ID points to the correct SQLite record
    if metadata.get("db_job_id") != row["JobID"]:
        mismatched.append((
            vector_id,
            "JobID mismatch",
            metadata.get("db_job_id"),
            row["JobID"]
        ))
        continue

    matched += 1

print("\n========== SQLITE–CHROMA AUDIT ==========")
print("Mappings checked:", len(mappings))
print("Correct ID mappings:", matched)
print("Missing SQLite rows:", len(missing_sqlite))
print("Missing Chroma vectors:", len(missing_chroma))
print("ID mismatches:", len(mismatched))

print("\nMissing SQLite examples:", missing_sqlite[:5])
print("Missing Chroma examples:", missing_chroma[:5])
print("Mismatch examples:", mismatched[:5])

# Check total live vectors
all_ids = collection.get(include=[])["ids"]
live_ids = [x for x in all_ids if x.startswith("job_LIVE-")]

print("\n========== LIVE VECTOR CHECK ==========")
print("Total Chroma vectors:", len(all_ids))
print("Live vectors:", len(live_ids))

conn.close()

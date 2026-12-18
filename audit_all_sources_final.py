
import sqlite3
from collections import Counter, defaultdict
import chromadb


DB_PATH = "archive/jobs_database_step6_test.db"
CHROMA_PATH = "./vector_db_step6_test"
COLLECTION_NAME = "job_embeddings"


def normalize(value):
    return "" if value is None else str(value)


def create_document(row):
    return (
        f"Title: {row['Title'] or ''}. "
        f"Skills: {row['Skills'] or ''}. "
        f"Keywords: {row['Keywords'] or ''}. "
        f"Responsibilities: {row['Responsibilities'] or ''}"
    )


# 1. Read SQLite without modifying it
conn = sqlite3.connect(
    f"file:{DB_PATH}?mode=ro",
    uri=True
)
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

cursor.execute("""
    SELECT rowid, JobID, Title, Skills, Keywords,
           Responsibilities, Source, ExternalID
    FROM job_descriptions
    WHERE IsActive = 1
""")

rows = cursor.fetchall()

active_ids = [normalize(row["JobID"]) for row in rows]
id_counts = Counter(active_ids)

duplicate_job_ids = [
    job_id for job_id, count in id_counts.items()
    if count > 1
]

sqlite_by_id = {}
for row in rows:
    job_id = normalize(row["JobID"])
    if job_id not in sqlite_by_id:
        sqlite_by_id[job_id] = row


# 2. Check duplicate source/external ID combinations
external_keys = Counter()

for row in rows:
    source = normalize(row["Source"])
    external_id = normalize(row["ExternalID"])

    if source and external_id:
        external_keys[(source, external_id)] += 1

duplicate_external_ids = [
    key for key, count in external_keys.items()
    if count > 1
]


# 3. Connect to test ChromaDB
client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_collection(COLLECTION_NAME)

chroma_data = collection.get(
    include=["metadatas", "documents"]
)

chroma_map = {}

vectors_by_job = defaultdict(list)

for vector_id, metadata, document in zip(
    chroma_data["ids"],
    chroma_data["metadatas"],
    chroma_data["documents"]
):
    metadata = metadata or {}
    chroma_map[vector_id] = (metadata, document)

    db_job_id = normalize(metadata.get("db_job_id"))

    if db_job_id:
        vectors_by_job[db_job_id].append(vector_id)


# 4. Check SQLite -> ChromaDB mapping
missing_vectors = []
metadata_errors = []
document_errors = []

for job_id, row in sqlite_by_id.items():

    expected_vector_id = f"job_{job_id}"

    if expected_vector_id not in chroma_map:
        missing_vectors.append(job_id)
        continue

    metadata, document = chroma_map[expected_vector_id]

    if normalize(metadata.get("db_job_id")) != job_id:
        metadata_errors.append(
            (expected_vector_id, "db_job_id")
        )

    if normalize(metadata.get("title")) != normalize(row["Title"]):
        metadata_errors.append(
            (expected_vector_id, "title")
        )

    expected_document = create_document(row)

    if normalize(document) != expected_document:
        document_errors.append(expected_vector_id)


# 5. Check duplicate mappings and orphan vectors
duplicate_vector_mappings = {
    job_id: vector_ids
    for job_id, vector_ids in vectors_by_job.items()
    if len(vector_ids) > 1
}

orphan_vectors = []

for vector_id, (metadata, document) in chroma_map.items():

    job_id = normalize(metadata.get("db_job_id"))

    if not job_id or job_id not in sqlite_by_id:
        orphan_vectors.append(vector_id)
        continue

    if vector_id != f"job_{job_id}":
        orphan_vectors.append(vector_id)


# 6. Verify FTS5 contents
cursor.execute("""
    SELECT JobID, Title, Skills, Keywords, Responsibilities
    FROM job_descriptions_fts
""")

fts_rows = cursor.fetchall()

expected_fts = Counter(
    (
        normalize(row["JobID"]),
        normalize(row["Title"]),
        normalize(row["Skills"]),
        normalize(row["Keywords"]),
        normalize(row["Responsibilities"])
    )
    for row in rows
)

actual_fts = Counter(
    tuple(normalize(value) for value in row)
    for row in fts_rows
)

fts_mismatches = expected_fts != actual_fts


# 7. Source distribution
source_counts = Counter(
    normalize(row["Source"]) or "Unknown"
    for row in rows
)


# 8. Print audit report
sqlite_count = len(rows)
chroma_count = len(chroma_data["ids"])
fts_count = len(fts_rows)

print("\n========== SIX-SOURCE FINAL AUDIT ==========")

print("\nDATABASE COUNTS")
print("Active SQLite jobs:", sqlite_count)
print("ChromaDB vectors:", chroma_count)
print("FTS5 records:", fts_count)

print("\nSOURCE DISTRIBUTION")
for source, count in sorted(source_counts.items()):
    print(f"{source}: {count}")

print("\nSQLITE VALIDATION")
print("Unique active JobIDs:", len(sqlite_by_id))
print("Duplicate JobIDs:", len(duplicate_job_ids))
print("Duplicate source/external IDs:", len(duplicate_external_ids))

print("\nCHROMADB VALIDATION")
print("Missing vectors:", len(missing_vectors))
print("Metadata errors:", len(metadata_errors))
print("Document errors:", len(document_errors))
print("Duplicate vector mappings:", len(duplicate_vector_mappings))
print("Orphan/incorrect vectors:", len(orphan_vectors))

print("\nFTS5 VALIDATION")
print("FTS5 content mismatches:", fts_mismatches)

print("\nEXAMPLES")
print("Duplicate JobIDs:", duplicate_job_ids[:5])
print("Duplicate external IDs:", duplicate_external_ids[:5])
print("Missing vectors:", missing_vectors[:5])
print("Metadata errors:", metadata_errors[:5])
print("Document errors:", document_errors[:5])
print("Duplicate mappings:", list(duplicate_vector_mappings.items())[:5])
print("Orphan vectors:", orphan_vectors[:5])


# 9. Overall result
passed = (
    sqlite_count == chroma_count == fts_count
    and len(sqlite_by_id) == sqlite_count
    and not duplicate_job_ids
    and not missing_vectors
    and not metadata_errors
    and not document_errors
    and not duplicate_vector_mappings
    and not orphan_vectors
    and not fts_mismatches
)

print("\n========== FINAL AUDIT RESULT ==========")
print("PASS" if passed else "CHECK REQUIRED")

conn.close()

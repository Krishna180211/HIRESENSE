import sqlite3
import csv
from collections import Counter
import chromadb

DB_PATH = "archive/jobs_database_step6_test.db"
CHROMA_PATH = "vector_db_step6_test"
ORIGINAL_CHROMA_PATH = "vector_db"
MAPPING_PATH = "job_id_mapping_audit.csv"
COLLECTION_NAME = "job_embeddings"

# Read-only SQLite connection
conn = sqlite3.connect(
    f"file:{DB_PATH}?mode=ro",
    uri=True
)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# Load all SQLite records
cur.execute("""
    SELECT rowid, JobID, Title, Source, IsActive
    FROM job_descriptions
""")
rows = cur.fetchall()

sqlite_by_id = {}
duplicate_job_ids = []

for row in rows:
    job_id = row["JobID"]
    if job_id in sqlite_by_id:
        duplicate_job_ids.append(job_id)
    else:
        sqlite_by_id[job_id] = row

# Load migration mapping
with open(MAPPING_PATH, newline="", encoding="utf-8-sig") as f:
    mappings = list(csv.DictReader(f))

# Open both Chroma collections
test_client = chromadb.PersistentClient(path=CHROMA_PATH)
original_client = chromadb.PersistentClient(path=ORIGINAL_CHROMA_PATH)

test_collection = test_client.get_collection(COLLECTION_NAME)
original_collection = original_client.get_collection(COLLECTION_NAME)

test_data = test_collection.get(include=["metadatas"])
original_ids = set(original_collection.get(include=[])["ids"])

test_map = {
    vector_id: metadata
    for vector_id, metadata in zip(
        test_data["ids"], test_data["metadatas"]
    )
}

test_ids = set(test_map)

# 1. Check every SQLite record against Chroma
missing_chroma = []
metadata_mismatches = []
missing_metadata = []

title_normalizations = []

def normalize_title(value):
    if value is None:
        return None

    value = str(value).strip()

    if value in ("", "None"):
        return None

    return value

for row in rows:
    job_id = row["JobID"]
    expected_vector_id = f"job_{job_id}"

    if expected_vector_id not in test_ids:
        missing_chroma.append((job_id, expected_vector_id))
        continue

    metadata = test_map[expected_vector_id]

    if metadata.get("db_job_id") != job_id:
        metadata_mismatches.append((
            expected_vector_id,
            "db_job_id",
            metadata.get("db_job_id"),
            job_id
        ))

    chroma_title = metadata.get("title")
    sqlite_title = row["Title"]

    if normalize_title(chroma_title) != normalize_title(sqlite_title):
        metadata_mismatches.append((
            expected_vector_id,
            "title",
            chroma_title,
            sqlite_title
        ))
    elif chroma_title != sqlite_title:
        title_normalizations.append((
            expected_vector_id,
            chroma_title,
            sqlite_title
        ))

    if not metadata.get("db_job_id"):
        missing_metadata.append(expected_vector_id)

# 2. Check every Chroma vector points to a SQLite record
orphan_vectors = []
for vector_id, metadata in test_map.items():
    job_id = metadata.get("db_job_id")

    if not job_id or job_id not in sqlite_by_id:
        orphan_vectors.append((vector_id, job_id))
        continue

    expected_vector_id = f"job_{job_id}"
    if vector_id != expected_vector_id:
        orphan_vectors.append((vector_id, job_id))

# 3. Verify all 1,068 migration mapping entries
mapping_errors = []
mapping_rowids = set()
mapping_job_ids = set()

for mapping in mappings:
    original_id = mapping["VectorID"]
    rowid = int(mapping["SQLiteRowID"])

    if rowid in mapping_rowids:
        mapping_errors.append(("Duplicate SQLite RowID", rowid))
    mapping_rowids.add(rowid)

    cur.execute(
        "SELECT rowid, JobID, Source FROM job_descriptions WHERE rowid = ?",
        (rowid,)
    )
    row = cur.fetchone()

    if row is None:
        mapping_errors.append(("Missing SQLite row", rowid))
        continue

    job_id = row["JobID"]
    mapping_job_ids.add(job_id)

    if row["Source"] != "Kaggle":
        mapping_errors.append((
            "Unexpected source",
            rowid,
            row["Source"]
        ))

    if original_id not in original_ids:
        mapping_errors.append(("Missing original vector", original_id))

    expected_test_id = f"job_{job_id}"
    if expected_test_id not in test_ids:
        mapping_errors.append((
            "Missing restored vector",
            original_id,
            expected_test_id
        ))

# 4. Count categories
kaggle_count = sum(
    1 for row in rows if str(row["JobID"]).startswith("KAGGLE-")
)
live_count = sum(
    1 for row in rows if str(row["JobID"]).startswith("LIVE-")
)

test_kaggle = sum(
    1 for vector_id in test_ids if vector_id.startswith("job_KAGGLE-")
)
test_live = sum(
    1 for vector_id in test_ids if vector_id.startswith("job_LIVE-")
)

# 5. Print audit results
print("\n========== FINAL SQLITE–CHROMA AUDIT ==========")
print("SQLite records:", len(rows))
print("Unique SQLite JobIDs:", len(sqlite_by_id))
print("Duplicate SQLite JobIDs:", len(duplicate_job_ids))

print("\n========== CATEGORY COUNTS ==========")
print("SQLite Kaggle records:", kaggle_count)
print("SQLite Live records:", live_count)
print("Chroma Kaggle vectors:", test_kaggle)
print("Chroma Live vectors:", test_live)
print("Total Chroma vectors:", len(test_ids))

print("\n========== SQLITE TO CHROMA ==========")
print("Missing Chroma vectors:", len(missing_chroma))
print("Metadata mismatches:", len(metadata_mismatches))
print("Missing metadata:", len(missing_metadata))
print("Orphan / incorrectly mapped vectors:", len(orphan_vectors))

print("\n========== KAGGLE MIGRATION MAPPING ==========")
print("Mapping entries:", len(mappings))
print("Unique mapped SQLite rows:", len(mapping_rowids))
print("Unique mapped JobIDs:", len(mapping_job_ids))
print("Mapping errors:", len(mapping_errors))

print("\n========== EXAMPLES ==========")
print("Duplicate JobIDs:", duplicate_job_ids[:5])
print("Missing Chroma:", missing_chroma[:5])
print("Metadata mismatches:", metadata_mismatches[:5])
print("Missing metadata:", missing_metadata[:5])
print("Orphan vectors:", orphan_vectors[:5])
print("Mapping errors:", mapping_errors[:5])
print("Expected title normalizations:", len(title_normalizations))
print("Normalization examples:", title_normalizations[:5])

# Overall result
passed = (
    len(rows) == 1169
    and len(sqlite_by_id) == 1169
    and kaggle_count == 1068
    and live_count == 101
    and len(test_ids) == 1169
    and test_kaggle == 1068
    and test_live == 101
    and not duplicate_job_ids
    and not missing_chroma
    and not metadata_mismatches
    and not missing_metadata
    and not orphan_vectors
    and len(mappings) == 1068
    and len(mapping_rowids) == 1068
    and len(mapping_errors) == 0
)

print("\n========== FINAL RESULT ==========")
print("PASS" if passed else "CHECK REQUIRED")

conn.close()

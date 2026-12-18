
import csv
import sqlite3
import chromadb
from pathlib import Path
from collections import Counter

base = Path.cwd()

csv_path = base / "job_id_mapping_audit.csv"
db_path = base / "archive/jobs_database_step6_test.db"

# Open SQLite in read-only mode
conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
conn.row_factory = sqlite3.Row

# Open original ChromaDB
client = chromadb.PersistentClient(path="vector_db")
collection = client.get_collection("job_embeddings")

original = collection.get(include=["metadatas"])

# Read mapping CSV
with open(csv_path, newline="", encoding="utf-8-sig") as f:
    mappings = list(csv.DictReader(f))

print("CSV mappings:", len(mappings))
print("Original vectors:", len(original["ids"]))

# Check duplicate mapping keys
vector_counts = Counter(r["VectorID"] for r in mappings)
rowid_counts = Counter(r["SQLiteRowID"] for r in mappings)
oldid_counts = Counter(r["OldJobID"] for r in mappings)

print("\n========== DUPLICATE CHECK ==========")
print("Duplicate VectorIDs:", sum(v > 1 for v in vector_counts.values()))
print("Duplicate SQLiteRowIDs:", sum(v > 1 for v in rowid_counts.values()))
print("Duplicate OldJobIDs:", sum(v > 1 for v in oldid_counts.values()))

# Original Chroma lookup
original_map = {
    vector_id: metadata
    for vector_id, metadata in zip(
        original["ids"], original["metadatas"]
    )
}

missing_original = []
original_id_mismatches = []
missing_sqlite = []
sqlite_id_mismatches = []
title_mismatches = []

for row in mappings:
    vector_id = row["VectorID"]
    rowid = int(row["SQLiteRowID"])
    old_id = row["OldJobID"]

    # Check original ChromaDB
    metadata = original_map.get(vector_id)

    if metadata is None:
        missing_original.append(vector_id)
    elif metadata.get("db_job_id") != old_id:
        original_id_mismatches.append(
            (vector_id, old_id, metadata.get("db_job_id"))
        )

    # Check test SQLite
    record = conn.execute(
        """
        SELECT rowid, JobID, Title
        FROM job_descriptions
        WHERE rowid = ?
        """,
        (rowid,)
    ).fetchone()

    if record is None:
        missing_sqlite.append((vector_id, rowid))
        continue

    if record["JobID"] != f"KAGGLE-{rowid:06d}":
        sqlite_id_mismatches.append(
            (vector_id, rowid, record["JobID"])
        )

    csv_title = row["Title"]
    db_title = record["Title"] or ""

    if csv_title != db_title:
        title_mismatches.append(
            (vector_id, rowid, csv_title, db_title)
        )

conn.close()

print("\n========== FULL MAPPING AUDIT ==========")
print("Missing original vectors:", len(missing_original))
print("Original ID mismatches:", len(original_id_mismatches))
print("Missing SQLite records:", len(missing_sqlite))
print("SQLite ID mismatches:", len(sqlite_id_mismatches))
print("Title mismatches:", len(title_mismatches))

print("\nExamples:")
print("Missing SQLite:", missing_sqlite[:5])
print("SQLite ID mismatches:", sqlite_id_mismatches[:5])
print("Title mismatches:", title_mismatches[:5])

print("\n========== AUDIT COMPLETE ==========")
